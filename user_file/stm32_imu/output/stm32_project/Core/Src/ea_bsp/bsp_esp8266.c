#include "bsp_esp8266.h"
#include "board_config.h"
#include "debug_log.h"
#include <string.h>
#include <stdio.h>

/* ---- 接收缓冲 ---- */
#define ESP_RX_RING_SIZE  1024

static uint8_t  esp_rx_ring[ESP_RX_RING_SIZE];
static volatile uint16_t esp_rx_ring_wr = 0;
static volatile uint16_t esp_rx_ring_rd = 0;

/* 透传模式接收数据区 */
#define ESP_TP_SIZE 512
static uint8_t  esp_tp_data[ESP_TP_SIZE];
static volatile uint16_t esp_tp_wr = 0;
static volatile uint16_t esp_tp_rd = 0;

/* AT 响应累积 */
static char  esp_resp[512];
static uint16_t esp_resp_len = 0;

/* 工作状态 */
static ESP_State_t  esp_state       = ESP_STATE_RESETTING;
static ESP_Result_t esp_last_result = ESP_RESULT_OK;
static bool         esp_cmd_busy    = false;
static uint32_t     esp_cmd_tick    = 0;
static uint32_t     esp_rst_tick    = 0;
static bool         esp_rst_released = false;
static bool         esp_idle_flag    = false;
static uint32_t     esp_last_rx_tick = 0;
static uint32_t     esp_cmd_timeout  = 5000; /* 当前命令超时 */

/* ---- 环形缓冲辅助 ---- */
static inline uint16_t ring_inc(uint16_t val, uint16_t max)
{
    return (val + 1) >= max ? 0 : (val + 1);
}

static inline uint16_t ring_count(uint16_t wr, uint16_t rd, uint16_t max)
{
    return (wr >= rd) ? (wr - rd) : (max - rd + wr);
}

/* ---- UART2 中断单字节接收 ---- */
static volatile uint8_t esp_rx_byte;

void ESP8266_FeedByte(uint8_t b)
{
    uint16_t nxt = ring_inc(esp_rx_ring_wr, ESP_RX_RING_SIZE);
    if (nxt != esp_rx_ring_rd) {
        esp_rx_ring[esp_rx_ring_wr] = b;
        esp_rx_ring_wr = nxt;
    }
}

/* ---- 公开 API ---- */

void ESP8266_Init(void)
{
    esp_rx_ring_wr = 0;
    esp_rx_ring_rd = 0;
    esp_tp_wr      = 0;
    esp_tp_rd      = 0;
    esp_state      = ESP_STATE_RESETTING;
    esp_last_result = ESP_RESULT_OK;
    esp_cmd_busy   = false;
    esp_cmd_tick   = 0;
    esp_rst_tick   = 0;
    esp_rst_released = false;
    esp_idle_flag  = false;
    esp_last_rx_tick = 0;
    memset(esp_resp, 0, sizeof(esp_resp));
    esp_resp_len   = 0;

    /* 启动单字节中断接收 */
    HAL_UART_Receive_IT(ESP8266_UART, (uint8_t *)&esp_rx_byte, 1);

    /* 使能 USART2 空闲中断 */
    __HAL_UART_ENABLE_IT(ESP8266_UART, UART_IT_IDLE);

    /* 先将 PB1 拉高（不 reset 状态） */
    HAL_GPIO_WritePin(ESP8266_RST_PORT, ESP8266_RST_PIN, GPIO_PIN_SET);

    LOG_INFO("[ESP8266] 初始化完成");
}

void ESP8266_HardReset(void)
{
    LOG_INFO("[ESP8266] 硬件复位");
    HAL_GPIO_WritePin(ESP8266_RST_PORT, ESP8266_RST_PIN, GPIO_PIN_RESET);
    esp_rst_tick     = HAL_GetTick();
    esp_rst_released = false;
    esp_state        = ESP_STATE_RESETTING;
    esp_cmd_busy     = false;
    /* 清空接收缓冲 */
    esp_rx_ring_rd   = esp_rx_ring_wr;
}

void ESP8266_Tick(void)
{
    uint32_t now = HAL_GetTick();

    /* === 处理复位时序 === */
    if (esp_state == ESP_STATE_RESETTING) {
        if (!esp_rst_released && (now - esp_rst_tick >= ESP8266_RESET_MS)) {
            HAL_GPIO_WritePin(ESP8266_RST_PORT, ESP8266_RST_PIN, GPIO_PIN_SET);
            esp_rst_released = true;
            esp_state = ESP_STATE_WAIT_READY;
            /* 重启单字节接收 */
            HAL_UART_Receive_IT(ESP8266_UART, (uint8_t *)&esp_rx_byte, 1);
            __HAL_UART_ENABLE_IT(ESP8266_UART, UART_IT_IDLE);
            LOG_INFO("[ESP8266] 复位释放，等待 Ready");
        }
        return;
    }

    /* === 处理 UART2 IDLE 标记 === */
    if (esp_idle_flag) {
        esp_idle_flag = false;
        esp_last_rx_tick = now;
    }

    /* === 检查 AT 命令超时 === */
    if (esp_cmd_busy && (now - esp_cmd_tick > esp_cmd_timeout)) {
        esp_cmd_busy     = false;
        esp_last_result   = ESP_RESULT_TIMEOUT;
        esp_state         = ESP_STATE_IDLE;
        LOG_INFO("[ESP8266] AT 命令超时 (resp: %s)", esp_resp[0] ? esp_resp : "(空)");
        return;
    }

    /* === 解析环形缓冲中的 AT 响应 === */
    uint16_t avail = ring_count(esp_rx_ring_wr, esp_rx_ring_rd, ESP_RX_RING_SIZE);
    while (avail > 0 && esp_cmd_busy) {
        uint8_t c = esp_rx_ring[esp_rx_ring_rd];
        esp_rx_ring_rd = ring_inc(esp_rx_ring_rd, ESP_RX_RING_SIZE);
        avail--;

                if (c == '\n') {
            /* 行结束 */
            if (esp_resp_len > 0) {
                esp_resp[esp_resp_len] = '\0';

                /* 检查关键响应 */
                if (strncmp(esp_resp, "OK", 2) == 0 && esp_resp_len <= 4) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_OK;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "ERROR", 5) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_ERROR;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "FAIL", 4) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_ERROR;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "SEND OK", 7) == 0) {
                    esp_last_result = ESP_RESULT_OK;
                } else if (strncmp(esp_resp, "ALREADY CONNECTED", 17) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_OK;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "WIFI DISCONNECT", 15) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_ERROR;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "busy", 4) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_ERROR;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "CONNECT FAIL", 12) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_ERROR;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, "CONNECT", 7) == 0 && esp_resp_len < 15) {
                    /* CONNECT (TCP 连接成功，多连接模式下为 CONNECT <link_id>) */
                    esp_last_result = ESP_RESULT_CONNECT;
                } else if (strncmp(esp_resp, "WIFI CONNECTED", 14) == 0 ||
                           strncmp(esp_resp, "WIFI GOT IP", 11) == 0) {
                    /* WiFi 中间过程，重置超时计时器，继续等待 OK */
                    esp_cmd_tick = HAL_GetTick();
                } else if (strncmp(esp_resp, "CLOSED", 6) == 0) {
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_ERROR;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                } else if (strncmp(esp_resp, ">", 1) == 0 && esp_resp_len <= 2) {
                    /* CIPSEND 返回 ">" 提示符，标记为 OK（进入透传） */
                    esp_cmd_busy   = false;
                    esp_last_result = ESP_RESULT_OK;
                    esp_state       = ESP_STATE_IDLE;
                    esp_resp_len    = 0;
                }
                esp_resp_len = 0;
            }
        } else if (c == '\r') {
            /* 忽略 */
        } else {
            if (esp_resp_len < sizeof(esp_resp) - 1) {
                esp_resp[esp_resp_len++] = (char)c;
            }
        }
    }

    /* === 处理 Ready 检测 === */
    if (esp_state == ESP_STATE_WAIT_READY) {
        /* 在 ESP8266_Tick 的接收循环中，"ready\r\n" 会被解析为 resp="ready" */
        /* 通过搜索 esp_rx_ring 原始数据来检测 */
        /* 方法：检查 resp 中是否有 "ready" */
        /* 更简单：直接搜索环形缓冲 */
        uint16_t rd  = esp_rx_ring_rd;
        uint16_t cnt = ring_count(esp_rx_ring_wr, rd, ESP_RX_RING_SIZE);
        uint8_t match_idx = 0;
        const char *ready_str = "ready\r\n";
        uint8_t ready_len = 7;

        while (cnt > 0 && match_idx < ready_len) {
            uint8_t c = esp_rx_ring[rd];
            rd = ring_inc(rd, ESP_RX_RING_SIZE);
            cnt--;
            if (c == ready_str[match_idx]) {
                match_idx++;
            } else {
                match_idx = (c == ready_str[0]) ? 1 : 0;
            }
        }

        if (match_idx == ready_len) {
            esp_state         = ESP_STATE_IDLE;
            esp_last_result   = ESP_RESULT_READY;
            esp_rx_ring_rd    = rd; /* 消费已处理的字节 */
            LOG_INFO("[ESP8266] Ready 检测到");
        }
    }
}

ESP_Result_t ESP8266_SendCmd(const char *cmd)
{
    return ESP8266_SendCmdTimeout(cmd, AT_CMD_TIMEOUT_MS);
}

ESP_Result_t ESP8266_SendCmdTimeout(const char *cmd, uint32_t timeout_ms)
{
    if (esp_state != ESP_STATE_IDLE || esp_cmd_busy) {
        return ESP_RESULT_BUSY;
    }

    /* 清空接收缓冲和响应 */
    esp_rx_ring_rd = esp_rx_ring_wr;
    esp_resp_len   = 0;
    memset(esp_resp, 0, sizeof(esp_resp));

    /* 发送命令（\r\n 结尾） */
    char send_buf[256];
    snprintf(send_buf, sizeof(send_buf), "%s\r\n", cmd);

    esp_cmd_busy    = true;
    esp_cmd_tick    = HAL_GetTick();
    esp_cmd_timeout = timeout_ms;
    esp_last_result = ESP_RESULT_BUSY;
    esp_state       = ESP_STATE_CMD_WAITING;

    /* 使用阻塞方式发送（短命令可靠） */
    HAL_UART_Transmit(ESP8266_UART, (uint8_t *)send_buf, strlen(send_buf), 1000);

    LOG_INFO("[ESP] TX: %s", cmd);

    return ESP_RESULT_OK;
}

/* 在发送新命令前等待 ESP8266 空闲（清理残留响应并重置状态） */
void ESP8266_WaitIdle(void)
{
    uint32_t start = HAL_GetTick();
    /* 等待最多 5 秒让 ESP 完成当前响应 */
    while (HAL_GetTick() - start < 5000) {
        ESP8266_Tick();
        if (esp_state == ESP_STATE_IDLE && !esp_cmd_busy) {
            break;
        }
        HAL_Delay(10);
    }
    /* 清理残留 */
    esp_rx_ring_rd = esp_rx_ring_wr;
    esp_cmd_busy   = false;
    esp_state      = ESP_STATE_IDLE;
    esp_resp_len   = 0;
}

ESP_Result_t ESP8266_GetCmdResult(void)
{
    return esp_last_result;
}

const char *ESP8266_GetResponse(void)
{
    return esp_resp;
}

void ESP8266_SetTransparentMode(void)
{
    esp_state = ESP_STATE_TRANSPARENT;
    LOG_INFO("[ESP8266] 进入透传模式");
}

void ESP8266_ExitTransparentMode(void)
{
    esp_state = ESP_STATE_IDLE;
    LOG_INFO("[ESP8266] 退出透传模式");
}

bool ESP8266_IsTransparent(void)
{
    return (esp_state == ESP_STATE_TRANSPARENT);
}

int ESP8266_SendTransparent(const uint8_t *data, uint16_t len)
{
    if (esp_state != ESP_STATE_TRANSPARENT || data == NULL || len == 0) {
        return -1;
    }
    HAL_UART_Transmit_DMA(ESP8266_UART, (uint8_t *)data, len);
    return 0;
}

uint16_t ESP8266_ReadTransparent(uint8_t *buf, uint16_t max_len)
{
    uint16_t cnt = 0;
    uint16_t avail = ring_count(esp_rx_ring_wr, esp_rx_ring_rd, ESP_RX_RING_SIZE);
    while (cnt < max_len && avail > 0) {
        buf[cnt++] = esp_rx_ring[esp_rx_ring_rd];
        esp_rx_ring_rd = ring_inc(esp_rx_ring_rd, ESP_RX_RING_SIZE);
        avail--;
    }
    return cnt;
}

ESP_State_t ESP8266_GetState(void)
{
    return esp_state;
}

/* ---- HAL 回调（被 stm32f1xx_it.c 中的 IRQ handler 间接调用） ---- */

void HAL_UART_RxCpltCallback(UART_HandleTypeDef *huart)
{
    if (huart->Instance == USART2) {
        /* ESP8266 单字节接收完成，存入环形缓冲 */
        ESP8266_FeedByte(esp_rx_byte);
        /* 重新 arm 接收 */
        HAL_UART_Receive_IT(ESP8266_UART, (uint8_t *)&esp_rx_byte, 1);
    }
    /* USART3 DMA 完成由 IDLE 中断处理，这里不处理 */
}

/* UART IDLE 回调 */
void ESP8266_UART2_IdleDetected(void)
{
    esp_idle_flag = true;
    esp_last_rx_tick = HAL_GetTick();
}
