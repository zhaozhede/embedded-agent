#include "ea_modules/esp8266_at.h"
#include "debug_log.h"
#include <string.h>
#include <stdio.h>

/* ==================== 中断接收字节缓冲 ==================== */
static volatile uint8_t rx_byte = 0;   /* HAL_UART_Receive_IT 使用的单字节缓冲 */

/* ==================== 环形缓冲区 ==================== */
static uint8_t rx_ring_buf[ESP8266_RX_BUF_SIZE];
static volatile uint16_t rx_head = 0;  /* 写入位置 */
static volatile uint16_t rx_tail = 0;  /* 读取位置 */

/* ==================== 接收行缓冲区 (用于组装完整AT响应行) ==================== */
static uint8_t rx_line_buf[512];
static uint16_t rx_line_len = 0;

/* ==================== ESP8266 状态机 ==================== */
typedef enum {
    STATE_IDLE = 0,
    STATE_POWERON_DELAY,     /* 上电稳定延时 */
    STATE_INIT_WAIT_AT,
    STATE_INIT_WAIT_CWMODE,
    STATE_INIT_WAIT_CWSAP,
    STATE_INIT_WAIT_CIPMUX,
    STATE_INIT_WAIT_CIPSERVER,
    STATE_READY,
    STATE_ERROR,
    /* CIPSEND 流程状态 */
    STATE_CIPSEND_WAIT_PROMPT,
    STATE_CIPSEND_WAIT_SEND_OK
} Esp8266_State_t;

static Esp8266_State_t esp_state = STATE_IDLE;
static uint32_t cmd_start_tick = 0;       /* 命令发送时刻tick */
static uint32_t cmd_timeout_ms = 0;       /* 当前命令超时时间 */
static uint8_t  init_retry_count = 0;     /* 初始化重试计数 */
#define INIT_MAX_RETRY  3

/* CIPSEND 流程上下文 */
static uint8_t  cipsend_link_id = 0;
static const uint8_t *cipsend_data = NULL;
static uint16_t cipsend_len = 0;
static uint16_t cipsend_sent = 0;
static uint8_t  cipsend_pending = 0;

/* ==================== 回调注册 ==================== */
static Esp8266_DataCallback_t data_callback = NULL;
static Esp8266_ConnCallback_t conn_callback = NULL;

/* ==================== 前向声明 ==================== */
static void Esp8266_SendCmd(const char *cmd);
static void Esp8266_ProcessLine(const uint8_t *line, uint16_t len);
static void Esp8266_RunInitSequence(void);
static void Esp8266_HandleResponse(const uint8_t *line, uint16_t len);
static uint8_t Esp8266_CheckTimeout(void);

/* ==================== 环形缓冲区操作 ==================== */
static void RingBuf_Put(uint8_t byte)
{
    uint16_t next = (rx_head + 1) % ESP8266_RX_BUF_SIZE;
    if (next != rx_tail) {
        rx_ring_buf[rx_head] = byte;
        rx_head = next;
    }
}

static uint8_t RingBuf_Get(uint8_t *byte)
{
    if (rx_head == rx_tail) {
        return 0;
    }
    *byte = rx_ring_buf[rx_tail];
    rx_tail = (rx_tail + 1) % ESP8266_RX_BUF_SIZE;
    return 1;
}

/* ==================== USART2 中断回调 ==================== */
void Esp8266_UartRxCallback(uint8_t byte)
{
    RingBuf_Put(byte);
}

/* ==================== AT 命令发送 ==================== */
static void Esp8266_SendCmd(const char *cmd)
{
    DEBUG_PRINTF("AT发送: %s\r\n", cmd);
    HAL_UART_Transmit(&ESP8266_UART, (uint8_t *)cmd, strlen(cmd), 1000);
    /* 发送 \r\n 终止符 */
    uint8_t crlf[] = "\r\n";
    HAL_UART_Transmit(&ESP8266_UART, crlf, 2, 100);
}

/* ==================== ESP8266 初始化序列 ==================== */
static void Esp8266_RunInitSequence(void)
{
    esp_state = STATE_INIT_WAIT_AT;
    cmd_start_tick = HAL_GetTick();
    cmd_timeout_ms = ESP8266_AT_TIMEOUT_MS;
    Esp8266_SendCmd("AT");
    DEBUG_PRINTF("ESP8266 初始化开始...\r\n");
}

/* ==================== 超时检查 ==================== */
static uint8_t Esp8266_CheckTimeout(void)
{
    if (cmd_timeout_ms == 0) return 0;
    if ((HAL_GetTick() - cmd_start_tick) >= cmd_timeout_ms) {
        return 1;
    }
    return 0;
}

/* ==================== 响应解析 ==================== */
static uint8_t Esp8266_IsResponseOK(const uint8_t *line, uint16_t len)
{
    /* 检查行中是否包含 "OK" */
    if (len >= 2) {
        for (uint16_t i = 0; i <= len - 2; i++) {
            if (line[i] == 'O' && line[i+1] == 'K') {
                return 1;
            }
        }
    }
    /* 也检查 "ok" */
    if (len >= 2) {
        for (uint16_t i = 0; i <= len - 2; i++) {
            if (line[i] == 'o' && line[i+1] == 'k') {
                return 1;
            }
        }
    }
    return 0;
}

static uint8_t Esp8266_IsResponseError(const uint8_t *line, uint16_t len)
{
    if (len >= 5) {
        for (uint16_t i = 0; i <= len - 5; i++) {
            if (line[i] == 'E' && line[i+1] == 'R' && line[i+2] == 'R' &&
                line[i+3] == 'O' && line[i+4] == 'R') {
                return 1;
            }
        }
    }
    return 0;
}

static uint8_t Esp8266_ParseIPD(const uint8_t *line, uint16_t len,
                                uint8_t *link_id, uint8_t **data, uint16_t *data_len)
{
    /* 格式: +IPD,<link_id>,<len>:<data> */
    if (len < 9) return 0;
    uint16_t pos = 0;

    /* 检查前缀 "+IPD," */
    if (line[0] != '+' || line[1] != 'I' || line[2] != 'P' ||
        line[3] != 'D' || line[4] != ',') {
        return 0;
    }
    pos = 5;

    /* 解析 link_id */
    uint8_t id = 0;
    while (pos < len && line[pos] >= '0' && line[pos] <= '9') {
        id = id * 10 + (line[pos] - '0');
        pos++;
    }
    if (pos >= len || line[pos] != ',') return 0;
    pos++;  /* 跳过逗号 */

    /* 解析数据长度 */
    uint16_t dlen = 0;
    while (pos < len && line[pos] >= '0' && line[pos] <= '9') {
        dlen = dlen * 10 + (line[pos] - '0');
        pos++;
    }
    if (pos >= len || line[pos] != ':') return 0;
    pos++;  /* 跳过冒号 */

    *link_id = id;
    *data = (uint8_t *)(line + pos);
    *data_len = (uint16_t)(len - pos);

    /* 数据长度可能小于声明的长度 (分包到达), 以实际接收为准 */
    if (*data_len > dlen) {
        *data_len = dlen;
    }
    return 1;
}

static uint8_t Esp8266_ParseConnect(const uint8_t *line, uint16_t len, uint8_t *link_id)
{
    /* 格式: <link_id>,CONNECT */
    uint8_t id = 0;
    uint16_t pos = 0;

    while (pos < len && line[pos] >= '0' && line[pos] <= '9') {
        id = id * 10 + (line[pos] - '0');
        pos++;
    }
    if (pos >= len || line[pos] != ',') return 0;
    pos++;

    if (pos + 6 <= len) {
        if (line[pos] == 'C' && line[pos+1] == 'O' && line[pos+2] == 'N' &&
            line[pos+3] == 'N' && line[pos+4] == 'E' && line[pos+5] == 'C' &&
            line[pos+6] == 'T') {
            *link_id = id;
            return 1;
        }
    }
    return 0;
}

static uint8_t Esp8266_ParseClosed(const uint8_t *line, uint16_t len, uint8_t *link_id)
{
    /* 格式: <link_id>,CLOSED */
    uint8_t id = 0;
    uint16_t pos = 0;

    while (pos < len && line[pos] >= '0' && line[pos] <= '9') {
        id = id * 10 + (line[pos] - '0');
        pos++;
    }
    if (pos >= len || line[pos] != ',') return 0;
    pos++;

    if (pos + 5 <= len) {
        if (line[pos] == 'C' && line[pos+1] == 'L' && line[pos+2] == 'O' &&
            line[pos+3] == 'S' && line[pos+4] == 'E' && line[pos+5] == 'D') {
            *link_id = id;
            return 1;
        }
    }
    return 0;
}

/* ==================== 处理完整 AT 响应行 ==================== */
static void Esp8266_ProcessLine(const uint8_t *line, uint16_t len)
{
    if (len == 0) return;

    DEBUG_PRINTF("AT响应: %.*s\r\n", len, line);

    /* 跳过 echo 行 (与发送的命令相同) */
    /* 跳过空行 */

    /* 解析 +IPD 数据 */
    uint8_t link_id;
    uint8_t *ipd_data;
    uint16_t ipd_data_len;
    if (Esp8266_ParseIPD(line, len, &link_id, &ipd_data, &ipd_data_len)) {
        DEBUG_PRINTF("收到TCP数据 [link=%d, len=%d]\r\n", link_id, ipd_data_len);
        if (data_callback) {
            data_callback(link_id, ipd_data, ipd_data_len);
        }
        return;
    }

    /* 解析 CONNECT */
    if (Esp8266_ParseConnect(line, len, &link_id)) {
        DEBUG_PRINTF("客户端连接 [link=%d]\r\n", link_id);
        if (conn_callback) {
            conn_callback(link_id, ESP8266_CONN_CONNECT);
        }
        return;
    }

    /* 解析 CLOSED */
    if (Esp8266_ParseClosed(line, len, &link_id)) {
        DEBUG_PRINTF("客户端断开 [link=%d]\r\n", link_id);
        if (conn_callback) {
            conn_callback(link_id, ESP8266_CONN_CLOSED);
        }
        return;
    }

    /* 处理状态机响应 */
    Esp8266_HandleResponse(line, len);
}

/* ==================== 状态机响应处理 ==================== */
static void Esp8266_HandleResponse(const uint8_t *line, uint16_t len)
{
    switch (esp_state) {
    case STATE_INIT_WAIT_AT:
        if (Esp8266_IsResponseOK(line, len)) {
            DEBUG_PRINTF("  AT OK\r\n");
            esp_state = STATE_INIT_WAIT_CWMODE;
            cmd_start_tick = HAL_GetTick();
            cmd_timeout_ms = ESP8266_AT_TIMEOUT_MS;
            Esp8266_SendCmd("AT+CWMODE_CUR=2");
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  AT 初始化失败, 重试...\r\n");
            esp_state = STATE_ERROR;
        }
        break;

    case STATE_INIT_WAIT_CWMODE:
        if (Esp8266_IsResponseOK(line, len)) {
            DEBUG_PRINTF("  CWMODE OK\r\n");
            esp_state = STATE_INIT_WAIT_CWSAP;
            cmd_start_tick = HAL_GetTick();
            cmd_timeout_ms = ESP8266_AT_TIMEOUT_MS;
            Esp8266_SendCmd("AT+CWSAP_CUR=\"ESP8266_test_5.19\",\"11111111\",5,3");
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  CWMODE 失败\r\n");
            esp_state = STATE_ERROR;
        }
        break;

    case STATE_INIT_WAIT_CWSAP:
        if (Esp8266_IsResponseOK(line, len)) {
            DEBUG_PRINTF("  CWSAP OK\r\n");
            esp_state = STATE_INIT_WAIT_CIPMUX;
            cmd_start_tick = HAL_GetTick();
            cmd_timeout_ms = ESP8266_AT_TIMEOUT_MS;
            Esp8266_SendCmd("AT+CIPMUX=1");
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  CWSAP 失败\r\n");
            esp_state = STATE_ERROR;
        }
        break;

    case STATE_INIT_WAIT_CIPMUX:
        if (Esp8266_IsResponseOK(line, len)) {
            DEBUG_PRINTF("  CIPMUX OK\r\n");
            esp_state = STATE_INIT_WAIT_CIPSERVER;
            cmd_start_tick = HAL_GetTick();
            cmd_timeout_ms = ESP8266_AT_TIMEOUT_MS;
            Esp8266_SendCmd("AT+CIPSERVER=1,8080");
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  CIPMUX 失败\r\n");
            esp_state = STATE_ERROR;
        }
        break;

    case STATE_INIT_WAIT_CIPSERVER:
        if (Esp8266_IsResponseOK(line, len)) {
            DEBUG_PRINTF("  CIPSERVER OK, ESP8266 就绪\r\n");
            esp_state = STATE_READY;
            cmd_timeout_ms = 0;
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  CIPSERVER 失败\r\n");
            esp_state = STATE_ERROR;
        }
        break;

    case STATE_CIPSEND_WAIT_PROMPT:
        /* 等待 ">" 提示符 */
        if (len >= 1 && line[0] == '>') {
            DEBUG_PRINTF("  收到发送提示符 '>'\r\n");
            /* 发送数据体 */
            if (cipsend_data && cipsend_len > 0) {
                HAL_UART_Transmit(&ESP8266_UART, (uint8_t *)cipsend_data, cipsend_len, 5000);
                cipsend_sent = cipsend_len;
            }
            esp_state = STATE_CIPSEND_WAIT_SEND_OK;
            cmd_start_tick = HAL_GetTick();
            cmd_timeout_ms = ESP8266_CIPSEND_TIMEOUT_MS;
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  CIPSEND 失败 (无'>')\r\n");
            cipsend_pending = 0;
            esp_state = STATE_READY;
        }
        break;

    case STATE_CIPSEND_WAIT_SEND_OK:
        if (Esp8266_IsResponseOK(line, len)) {
            DEBUG_PRINTF("  SEND OK\r\n");
            cipsend_pending = 0;
            esp_state = STATE_READY;
        } else if (Esp8266_IsResponseError(line, len)) {
            DEBUG_PRINTF("  SEND 失败\r\n");
            cipsend_pending = 0;
            esp_state = STATE_READY;
        }
        break;

    default:
        break;
    }
}

/* ==================== 从环形缓冲区解析完整行 ==================== */
static void Esp8266_ParseRingBuffer(void)
{
    uint8_t byte;
    while (RingBuf_Get(&byte)) {
        if (byte == '\n') {
            /* 行结束符, 处理行 */
            if (rx_line_len > 0) {
                /* 去除末尾 \r */
                if (rx_line_buf[rx_line_len - 1] == '\r') {
                    rx_line_len--;
                }
                Esp8266_ProcessLine(rx_line_buf, rx_line_len);
                rx_line_len = 0;
            }
        } else {
            /* 累积行数据 */
            if (rx_line_len < sizeof(rx_line_buf) - 1) {
                rx_line_buf[rx_line_len++] = byte;
            }
        }
    }
}

/* ==================== 公开接口 ==================== */
void Esp8266_Init(void)
{
    DEBUG_PRINTF("ESP8266 驱动初始化\r\n");
    rx_head = 0;
    rx_tail = 0;
    rx_line_len = 0;
    esp_state = STATE_IDLE;
    init_retry_count = 0;
    cipsend_pending = 0;
    data_callback = NULL;
    conn_callback = NULL;

    /* 上电稳定延时 500ms (状态机实现, 不阻塞主循环) */
    esp_state = STATE_POWERON_DELAY;
    cmd_start_tick = HAL_GetTick();

    /* 启动 USART2 中断接收 (提前启动以接收模块启动信息) */
    HAL_UART_Receive_IT(&ESP8266_UART, (uint8_t *)&rx_byte, 1);

    DEBUG_PRINTF("ESP8266 上电延时 500ms...\r\n");
}

void Esp8266_Tick(void)
{
    /* 处理环形缓冲区中的接收数据 */
    Esp8266_ParseRingBuffer();

    /* 上电延时处理 */
    if (esp_state == STATE_POWERON_DELAY) {
        if ((HAL_GetTick() - cmd_start_tick) >= 500) {
            DEBUG_PRINTF("上电延时完成, 开始 AT 初始化\r\n");
            Esp8266_RunInitSequence();
        }
        return;  /* 延时期间不做其他处理 */
    }

    /* 检查超时 */
    if (esp_state != STATE_READY && esp_state != STATE_IDLE && esp_state != STATE_ERROR) {
        if (Esp8266_CheckTimeout()) {
            DEBUG_PRINTF("ESP8266 命令超时 [state=%d], 重试...\r\n", esp_state);
            if (init_retry_count < INIT_MAX_RETRY) {
                init_retry_count++;
                Esp8266_RunInitSequence();
            } else {
                DEBUG_PRINTF("ESP8266 初始化失败, 已达最大重试次数\r\n");
                esp_state = STATE_ERROR;
            }
        }
    }

    /* CIPSEND 流程超时 */
    if (cipsend_pending && esp_state == STATE_CIPSEND_WAIT_PROMPT) {
        if (Esp8266_CheckTimeout()) {
            DEBUG_PRINTF("CIPSEND 等待 '>' 超时\r\n");
            cipsend_pending = 0;
            esp_state = STATE_READY;
        }
    }
    if (cipsend_pending && esp_state == STATE_CIPSEND_WAIT_SEND_OK) {
        if (Esp8266_CheckTimeout()) {
            DEBUG_PRINTF("CIPSEND 等待 SEND OK 超时\r\n");
            cipsend_pending = 0;
            esp_state = STATE_READY;
        }
    }
}

uint8_t Esp8266_Send(uint8_t link_id, const uint8_t *data, uint16_t len)
{
    if (esp_state != STATE_READY) {
        DEBUG_PRINTF("ESP8266 未就绪, 无法发送\r\n");
        return 0;
    }
    if (cipsend_pending) {
        DEBUG_PRINTF("上次发送未完成\r\n");
        return 0;
    }
    if (data == NULL || len == 0) {
        return 0;
    }

    /* 构造 AT+CIPSEND 命令 */
    char cmd[32];
    snprintf(cmd, sizeof(cmd), "AT+CIPSEND=%d,%d", link_id, len);
    Esp8266_SendCmd(cmd);

    /* 保存发送上下文 */
    cipsend_link_id = link_id;
    cipsend_data = data;
    cipsend_len = len;
    cipsend_sent = 0;
    cipsend_pending = 1;

    esp_state = STATE_CIPSEND_WAIT_PROMPT;
    cmd_start_tick = HAL_GetTick();
    cmd_timeout_ms = ESP8266_CIPSEND_TIMEOUT_MS;

    return 1;
}

void Esp8266_RegisterDataCallback(Esp8266_DataCallback_t cb)
{
    data_callback = cb;
}

void Esp8266_RegisterConnCallback(Esp8266_ConnCallback_t cb)
{
    conn_callback = cb;
}

uint8_t Esp8266_IsReady(void)
{
    return (esp_state == STATE_READY) ? 1 : 0;
}

/* ==================== HAL 回调: UART 接收完成 ==================== */
void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) {
        Esp8266_UartRxCallback(rx_byte);
        /* 重新启动中断接收 */
        HAL_UART_Receive_IT(&ESP8266_UART, (uint8_t *)&rx_byte, 1);
    }
}
