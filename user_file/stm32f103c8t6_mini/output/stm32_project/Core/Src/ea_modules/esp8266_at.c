#include "esp8266_at.h"
#include "board_config.h"
#include "debug_log.h"
#include "usart.h"
#include <string.h>
#include <stdio.h>

/* ========== 环形缓冲区 ========== */
static volatile uint8_t  rx_ring[ESP_RX_BUF_SIZE];
static volatile uint32_t rx_head = 0; /* ISR 写入位置 */
static volatile uint32_t rx_tail = 0; /* 主循环读取位置 */

static bool ring_is_empty(void)
{
    return rx_head == rx_tail;
}

static uint32_t ring_available(void)
{
    return (rx_head + ESP_RX_BUF_SIZE - rx_tail) % ESP_RX_BUF_SIZE;
}

static uint8_t ring_peek(uint32_t offset)
{
    return rx_ring[(rx_tail + offset) % ESP_RX_BUF_SIZE];
}

static void ring_consume(uint32_t n)
{
    rx_tail = (rx_tail + n) % ESP_RX_BUF_SIZE;
}

static void ring_push(uint8_t byte)
{
    uint32_t next = (rx_head + 1) % ESP_RX_BUF_SIZE;
    if (next != rx_tail) {
        rx_ring[rx_head] = byte;
        rx_head = next;
    }
    /* 缓冲区满则丢弃旧数据 */
}

/* 搜索 \r\n 并返回其后的位置偏移，未找到返回 0 */
static uint32_t ring_find_crlf(void)
{
    uint32_t avail = ring_available();
    if (avail < 2) return 0;
    for (uint32_t i = 0; i < avail - 1; i++) {
        if (ring_peek(i) == '\r' && ring_peek(i + 1) == '\n') {
            return i + 2; /* 跳过 \r\n */
        }
    }
    return 0;
}

/* 搜索字节序列 */
static int32_t ring_search(const uint8_t *needle, uint32_t needle_len)
{
    uint32_t avail = ring_available();
    if (avail < needle_len) return -1;
    for (uint32_t i = 0; i <= avail - needle_len; i++) {
        bool match = true;
        for (uint32_t j = 0; j < needle_len; j++) {
            if (ring_peek(i + j) != needle[j]) {
                match = false;
                break;
            }
        }
        if (match) return (int32_t)i;
    }
    return -1;
}

/* ========== +IPD 解析状态机 ========== */
#define IPD_MAX_PAYLOAD 256

static esp_ipd_callback_t user_ipd_callback = NULL;

typedef enum {
    IPD_PARSE_IDLE = 0,
    IPD_PARSE_HEADER,  /* 正在解析 +IPD,<link>,<len>: */
    IPD_PARSE_PAYLOAD  /* 正在收满 payload */
} ipd_parse_state_t;

static uint8_t  ipd_link_id = 0;
static uint16_t ipd_length = 0;
static uint8_t  ipd_payload[IPD_MAX_PAYLOAD];

/* UART RX 单字节接收缓冲区 */
static uint8_t esp_rx_byte;

/* 从环形缓冲区指定偏移解析十进制整数，遇到非数字停止，返回偏移增量 */
static uint32_t parse_uint32_from_ring(uint32_t offset, uint32_t *value)
{
    uint32_t v = 0;
    uint32_t avail = ring_available();
    while (offset < avail) {
        uint8_t c = ring_peek(offset);
        if (c >= '0' && c <= '9') {
            v = v * 10 + (c - '0');
            offset++;
        } else {
            break;
        }
    }
    *value = v;
    return offset;
}

/*
 * 从环形缓冲区提取一个 +IPD 帧
 * 格式: +IPD,<link_id>,<len>:<payload>
 * 这是字节流状态机，不依赖 \r\n 行分隔
 */
static bool parse_ipd_frame(void)
{
    uint32_t avail = ring_available();
    if (avail < 7) return false; /* 至少需要 "+IPD,0," */

    /* 搜索 "+IPD," 头部 */
    const uint8_t ipd_header[] = {'+', 'I', 'P', 'D', ','};
    int32_t pos = ring_search(ipd_header, sizeof(ipd_header));
    if (pos < 0) return false;

    /* 跳过已处理的前导字节（如命令回显等） */
    if ((uint32_t)pos > 0) {
        ring_consume((uint32_t)pos);
        avail = ring_available();
        pos = 0;
    }

    /* 确认有足够数据解析 link_id,len: */
    uint32_t offset = sizeof(ipd_header); /* 跳过 "+IPD," */
    uint32_t link_val = 0;
    offset = parse_uint32_from_ring(offset, &link_val);
    if (offset >= avail || ring_peek(offset) != ',') return false;
    offset++; /* 跳过 ',' */

    uint32_t len_val = 0;
    offset = parse_uint32_from_ring(offset, &len_val);
    if (offset >= avail || ring_peek(offset) != ':') return false;
    offset++; /* 跳过 ':' */

    if (len_val > IPD_MAX_PAYLOAD) {
        /* payload 过长，跳过整个帧 */
        ring_consume(offset + len_val);
        return false;
    }

    /* 检查 payload 是否完整 */
    if (offset + len_val > avail) return false; /* 尚未收满 */

    ipd_link_id = (uint8_t)link_val;
    ipd_length = (uint16_t)len_val;

    /* 提取 payload */
    for (uint16_t i = 0; i < ipd_length; i++) {
        ipd_payload[i] = ring_peek(offset + i);
    }

    /* 消费整个帧 */
    ring_consume(offset + ipd_length);

    return true;
}

/* ========== AT 命令引擎 ========== */

#define AT_RESULT_OK      1
#define AT_RESULT_ERROR   2
#define AT_RESULT_TIMEOUT 0

/* 发送 AT 命令并等待响应 */
static int esp_at_send_cmd(const char *cmd, uint32_t timeout_ms)
{
    if (cmd == NULL) return AT_RESULT_ERROR;

    size_t cmd_len = strlen(cmd);
    debug_log_printf("[ESP] TX: %s\r\n", cmd);

    /* 发送命令 */
    HAL_UART_Transmit(&ESP_UART, (uint8_t *)cmd, cmd_len, 1000);

    /* 等待响应 */
    uint32_t start = HAL_GetTick();
    while ((HAL_GetTick() - start) < timeout_ms) {
        uint32_t avail = ring_available();
        if (avail > 0) {
            /* 搜索 "OK\r\n" */
            const uint8_t ok[] = {'O', 'K', '\r', '\n'};
            if (ring_search(ok, sizeof(ok)) >= 0) {
                /* 消费到 OK\r\n 后 */
                uint32_t crlf_pos = ring_find_crlf();
                while (crlf_pos > 0) {
                    ring_consume(crlf_pos);
                    crlf_pos = ring_find_crlf();
                }
                /* 把 OK 前的内容也消费掉 */
                while (!ring_is_empty()) {
                    ring_consume(1);
                }
                return AT_RESULT_OK;
            }

            /* 搜索 "ERROR\r\n" */
            const uint8_t err[] = {'E', 'R', 'R', 'O', 'R', '\r', '\n'};
            if (ring_search(err, sizeof(err)) >= 0) {
                while (!ring_is_empty()) ring_consume(1);
                return AT_RESULT_ERROR;
            }
        }
    }
    /* 超时 */
    debug_log_puts("[ESP] 超时\r\n");
    while (!ring_is_empty()) ring_consume(1);
    return AT_RESULT_TIMEOUT;
}

/* 发送纯数据（不含 AT 命令前缀），然后等待 ">" 提示符 */
static bool esp_send_raw_data(const uint8_t *data, uint16_t len, uint32_t timeout_ms)
{
    if (data == NULL || len == 0) return false;

    HAL_UART_Transmit(&ESP_UART, (uint8_t *)data, len, 1000);

    uint32_t start = HAL_GetTick();
    while ((HAL_GetTick() - start) < timeout_ms) {
        const uint8_t send_ok[] = {'S', 'E', 'N', 'D', ' ', 'O', 'K', '\r', '\n'};
        const uint8_t err[] = {'E', 'R', 'R', 'O', 'R', '\r', '\n'};

        if (ring_search(send_ok, sizeof(send_ok)) >= 0) {
            while (!ring_is_empty()) ring_consume(1);
            return true;
        }
        if (ring_search(err, sizeof(err)) >= 0) {
            while (!ring_is_empty()) ring_consume(1);
            return false;
        }
    }
    debug_log_puts("[ESP] SEND 超时\r\n");
    while (!ring_is_empty()) ring_consume(1);
    return false;
}

/* ========== 初始化状态机 ========== */

static esp_state_t esp_state = ESP_STATE_INIT;
static uint32_t    esp_state_entry_ms = 0;
static uint8_t     esp_client_link = 0xFF;

static void esp_state_enter(esp_state_t new_state)
{
    esp_state = new_state;
    esp_state_entry_ms = HAL_GetTick();
    debug_log_printf("[ESP] 状态 → %d\r\n", (int)new_state);
}

void esp_init(esp_ipd_callback_t ipd_cb)
{
    user_ipd_callback = ipd_cb;
    rx_head = 0;
    rx_tail = 0;
    esp_client_link = 0xFF;

    /* 启动 UART2 中断单字节接收 */
    HAL_UART_Receive_IT(&ESP_UART, &esp_rx_byte, 1);

    esp_state_enter(ESP_STATE_INIT);
    debug_log_puts("[INIT] esp_init: USART2 中断接收已启动\r\n");
}

void esp_poll(void)
{
    /* 首先检查 +IPD 帧（可能在任意状态收到） */
    if (parse_ipd_frame()) {
        debug_log_printf("[ESP] +IPD link=%d len=%d\r\n", (int)ipd_link_id, (int)ipd_length);

        /* 记录客户端 link_id（第一个收到的 +IPD） */
        if (esp_client_link == 0xFF) {
            esp_client_link = ipd_link_id;
            if (esp_state == ESP_STATE_WAIT_CLIENT) {
                esp_state_enter(ESP_STATE_RUNNING);
                debug_log_printf("[STATE] 客户端已连接 link_id=%d\r\n", (int)esp_client_link);
            }
        }

        /* 调用用户回调处理 payload */
        if (user_ipd_callback) {
            user_ipd_callback(ipd_link_id, ipd_payload, ipd_length);
        }
    }

    /* 初始化状态机 */
    switch (esp_state) {
    case ESP_STATE_INIT: {
        if ((HAL_GetTick() - esp_state_entry_ms) < ESP_AT_TIMEOUT_MS) break;
        char buf[64];
        snprintf(buf, sizeof(buf), "AT\r\n");
        int result = esp_at_send_cmd(buf, ESP_AT_TIMEOUT_MS);
        if (result == AT_RESULT_OK) {
            esp_state_enter(ESP_STATE_AT_CWMODE);
        }
        break;
    }

    case ESP_STATE_AT_CWMODE: {
        if ((HAL_GetTick() - esp_state_entry_ms) < ESP_AT_TIMEOUT_MS) break;
        char buf[64];
        snprintf(buf, sizeof(buf), "AT+CWMODE_CUR=2\r\n");
        int result = esp_at_send_cmd(buf, ESP_AT_TIMEOUT_MS);
        if (result == AT_RESULT_OK) {
            esp_state_enter(ESP_STATE_AT_CWSAP);
        }
        break;
    }

    case ESP_STATE_AT_CWSAP: {
        if ((HAL_GetTick() - esp_state_entry_ms) < ESP_AT_TIMEOUT_MS) break;
        char buf[128];
        snprintf(buf, sizeof(buf),
                 "AT+CWSAP_CUR=\"%s\",\"%s\",%d,%d\r\n",
                 ESP_SSID, ESP_PASSWORD, ESP_CHANNEL, ESP_ECN);
        int result = esp_at_send_cmd(buf, ESP_AT_TIMEOUT_MS);
        if (result == AT_RESULT_OK) {
            esp_state_enter(ESP_STATE_AT_CIPMUX);
        }
        break;
    }

    case ESP_STATE_AT_CIPMUX: {
        if ((HAL_GetTick() - esp_state_entry_ms) < ESP_AT_TIMEOUT_MS) break;
        char buf[64];
        snprintf(buf, sizeof(buf), "AT+CIPMUX=1\r\n");
        int result = esp_at_send_cmd(buf, ESP_AT_TIMEOUT_MS);
        if (result == AT_RESULT_OK) {
            esp_state_enter(ESP_STATE_AT_CIPSERVER);
        }
        break;
    }

    case ESP_STATE_AT_CIPSERVER: {
        if ((HAL_GetTick() - esp_state_entry_ms) < ESP_AT_TIMEOUT_MS) break;
        char buf[64];
        snprintf(buf, sizeof(buf), "AT+CIPSERVER=1,%d\r\n", ESP_TCP_PORT);
        int result = esp_at_send_cmd(buf, ESP_AT_TIMEOUT_MS);
        if (result == AT_RESULT_OK) {
            esp_state_enter(ESP_STATE_WAIT_CLIENT);
            debug_log_puts("[STATE] TCP Server 已启动，等待客户端连接...\r\n");
        }
        break;
    }

    case ESP_STATE_WAIT_CLIENT:
        /* +IPD 到达时自动切换到 RUNNING */
        break;

    case ESP_STATE_RUNNING:
        /* 持续由 +IPD 回调驱动 */
        break;

    case ESP_STATE_ERROR:
        break;

    default:
        break;
    }
}

/* ========== 数据发送 ========== */

bool esp_send_data(uint8_t link_id, const uint8_t *data, uint16_t len)
{
    if (link_id == 0xFF || data == NULL || len == 0) return false;
    if (esp_state != ESP_STATE_RUNNING) return false;

    /* 步骤1: 发送 AT+CIPSEND 命令 */
    char cmd[64];
    snprintf(cmd, sizeof(cmd), "AT+CIPSEND=%d,%d\r\n", (int)link_id, (int)len);

    debug_log_printf("[ESP] TX: %s", cmd);

    size_t cmd_len = strlen(cmd);
    HAL_UART_Transmit(&ESP_UART, (uint8_t *)cmd, cmd_len, 1000);

    /* 步骤2: 等待 ">" 提示符 */
    uint32_t start = HAL_GetTick();
    bool got_prompt = false;
    while ((HAL_GetTick() - start) < ESP_AT_TIMEOUT_MS) {
        uint32_t avail = ring_available();
        for (uint32_t i = 0; i < avail; i++) {
            if (ring_peek(i) == '>') {
                ring_consume(i + 1);
                got_prompt = true;
                break;
            }
        }
        if (got_prompt) break;
    }

    if (!got_prompt) {
        debug_log_puts("[ESP] CIPSEND 等待 > 超时\r\n");
        while (!ring_is_empty()) ring_consume(1);
        return false;
    }

    /* 步骤3: 发送 payload */
    debug_log_printf("[ESP] TX DATA: %.*s\r\n", (int)len, (const char *)data);

    if (!esp_send_raw_data(data, len, ESP_AT_TIMEOUT_MS)) {
        return false;
    }

    return true;
}

esp_state_t esp_get_state(void)
{
    return esp_state;
}

uint8_t esp_get_client_link(void)
{
    return esp_client_link;
}

/* ========== UART RX 中断处理 ========== */

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == ESP_UART.Instance) {
        ring_push(esp_rx_byte);
        HAL_UART_Receive_IT(&ESP_UART, &esp_rx_byte, 1);
    }
}

void esp_uart_rx_push(uint8_t byte)
{
    ring_push(byte);
}
