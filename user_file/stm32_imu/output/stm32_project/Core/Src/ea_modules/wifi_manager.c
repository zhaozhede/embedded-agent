#include "wifi_manager.h"
#include "bsp_esp8266.h"
#include "board_config.h"
#include "debug_log.h"
#include <string.h>
#include <stdio.h>

static WiFi_Step_t wifi_step = WIFI_STEP_RESET;
static char wifi_ip[32]   = "0.0.0.0";
static bool  wifi_connected = false;

/* 重试计数 */
static uint8_t retry_count = 0;

/* 子步骤 */
typedef enum {
    SUB_INIT,
    SUB_WAIT,
    SUB_DONE,
} SubStep_t;

static SubStep_t sub_step = SUB_INIT;
static uint32_t  step_start_tick = 0;
static bool      reconnect_requested = false;

/* CIPSEND 子步骤 */
static bool cipsend_first = true;

void WiFi_Init(void)
{
    wifi_step = WIFI_STEP_RESET;
    wifi_connected = false;
    retry_count = 0;
    sub_step = SUB_INIT;
    cipsend_first = true;
    memset(wifi_ip, 0, sizeof(wifi_ip));
    strcpy(wifi_ip, "0.0.0.0");
    reconnect_requested = false;
}

void WiFi_Reset(void)
{
    wifi_step = WIFI_STEP_RESET;
    wifi_connected = false;
    retry_count = 0;
    sub_step = SUB_INIT;
    cipsend_first = true;
    reconnect_requested = false;
}

void WiFi_RequestReconnect(void)
{
    reconnect_requested = true;
}

const char *WiFi_GetIP(void)
{
    return wifi_ip;
}

const char *WiFi_GetSSID(void)
{
    return WIFI_SSID;
}

WiFi_Step_t WiFi_GetStep(void)
{
    return wifi_step;
}

bool WiFi_IsConnected(void)
{
    return wifi_connected && (wifi_step == WIFI_STEP_RUNNING);
}

static void retry_or_error(void)
{
    retry_count++;
    if (retry_count >= AT_CMD_RETRY_MAX) {
        wifi_step = WIFI_STEP_ERROR;
        retry_count = 0;
    } else {
        sub_step = SUB_INIT;
    }
}

void WiFi_Tick(void)
{
    uint32_t now = HAL_GetTick();

    if (reconnect_requested) {
        reconnect_requested = false;
        WiFi_Reset();
        return;
    }

    switch (wifi_step) {
    case WIFI_STEP_RESET:
        if (sub_step == SUB_INIT) {
            ESP8266_HardReset();
            step_start_tick = now;
            sub_step = SUB_WAIT;
        } else if (sub_step == SUB_WAIT) {
            if (ESP8266_GetState() == ESP_STATE_IDLE) {
                sub_step = SUB_DONE;
            } else if (now - step_start_tick > 5000) {
                retry_or_error();
            }
        } else if (sub_step == SUB_DONE) {
            retry_count = 0;
            wifi_step = WIFI_STEP_SET_MODE;
            sub_step = SUB_INIT;
        }
        break;

    case WIFI_STEP_SET_MODE:
        if (sub_step == SUB_INIT) {
            if (ESP8266_SendCmd("AT+CWMODE=1") == ESP_RESULT_OK) {
                step_start_tick = now;
                sub_step = SUB_WAIT;
            }
        } else if (sub_step == SUB_WAIT) {
            ESP_Result_t r = ESP8266_GetCmdResult();
            if (r == ESP_RESULT_OK) {
                retry_count = 0;
                wifi_step = WIFI_STEP_CONNECT_AP;
                sub_step = SUB_INIT;
            } else if (r == ESP_RESULT_TIMEOUT || r == ESP_RESULT_ERROR) {
                retry_or_error();
            }
        }
        break;

    case WIFI_STEP_CONNECT_AP:
        if (sub_step == SUB_INIT) {
            char cmd[128];
            snprintf(cmd, sizeof(cmd), "AT+CWJAP=\"%s\",\"%s\"",
                     WIFI_SSID, WIFI_PASSWORD);
            /* CWJAP 使用更长超时（15s），WiFi 连接 + DHCP 获取IP 可能耗时 */
            if (ESP8266_SendCmdTimeout(cmd, AT_CWJAP_TIMEOUT_MS) == ESP_RESULT_OK) {
                step_start_tick = now;
                sub_step = SUB_WAIT;
            }
        } else if (sub_step == SUB_WAIT) {
            ESP_Result_t r = ESP8266_GetCmdResult();
            if (r == ESP_RESULT_OK) {
                retry_count = 0;
                wifi_step = WIFI_STEP_GET_IP;
                sub_step = SUB_INIT;
            } else if (r == ESP_RESULT_TIMEOUT) {
                /* 超时时检查响应是否包含 WIFI CONNECTED（部分成功） */
                const char *resp = ESP8266_GetResponse();
                if (strstr(resp, "WIFI CONNECTED") != NULL) {
                    LOG_INFO("[WiFi] CWJAP 已连接(超时), 等待ESP空闲后获取IP");
                    /* 等待 ESP8266 完成 DHCP 等内务，避免残留响应干扰下一条命令 */
                    ESP8266_WaitIdle();
                    retry_count = 0;
                    wifi_step = WIFI_STEP_GET_IP;
                    sub_step = SUB_INIT;
                } else if (strstr(resp, "ALREADY") != NULL) {
                    LOG_INFO("[WiFi] CWJAP 已连接, 继续获取IP");
                    ESP8266_WaitIdle();
                    retry_count = 0;
                    wifi_step = WIFI_STEP_GET_IP;
                    sub_step = SUB_INIT;
                } else {
                    retry_or_error();
                }
            } else if (r == ESP_RESULT_ERROR) {
                retry_or_error();
            }
        }
        break;

    case WIFI_STEP_GET_IP:
        if (sub_step == SUB_INIT) {
            if (ESP8266_SendCmd("AT+CIFSR") == ESP_RESULT_OK) {
                step_start_tick = now;
                sub_step = SUB_WAIT;
            }
        } else if (sub_step == SUB_WAIT) {
            ESP_Result_t r = ESP8266_GetCmdResult();
            if (r == ESP_RESULT_OK) {
                const char *resp = ESP8266_GetResponse();
                /* 尝试解析 STAIP */
                const char *ip_ptr = strstr(resp, "STAIP");
                if (ip_ptr != NULL) {
                    ip_ptr = strchr(ip_ptr, '"');
                    if (ip_ptr != NULL) {
                        ip_ptr++;
                        const char *end = strchr(ip_ptr, '"');
                        if (end != NULL) {
                            size_t len = end - ip_ptr;
                            if (len < sizeof(wifi_ip)) {
                                memcpy(wifi_ip, ip_ptr, len);
                                wifi_ip[len] = '\0';
                            }
                        }
                    }
                }
                retry_count = 0;
                wifi_step = WIFI_STEP_TCP_CONNECT;
                sub_step = SUB_INIT;
            } else if (r == ESP_RESULT_TIMEOUT || r == ESP_RESULT_ERROR) {
                retry_or_error();
            }
        }
        break;

    case WIFI_STEP_TCP_CONNECT:
        if (sub_step == SUB_INIT) {
            char cmd[128];
            snprintf(cmd, sizeof(cmd), "AT+CIPSTART=\"TCP\",\"%s\",%d",
                     TCP_SERVER_IP, TCP_SERVER_PORT);
            if (ESP8266_SendCmd(cmd) == ESP_RESULT_OK) {
                step_start_tick = now;
                sub_step = SUB_WAIT;
            }
        } else if (sub_step == SUB_WAIT) {
            ESP_Result_t r = ESP8266_GetCmdResult();
            if (r == ESP_RESULT_OK || r == ESP_RESULT_CONNECT) {
                retry_count = 0;
                wifi_step = WIFI_STEP_ENTER_TRANSPARENT;
                sub_step = SUB_INIT;
            } else if (r == ESP_RESULT_TIMEOUT || r == ESP_RESULT_ERROR) {
                retry_or_error();
            }
        }
        break;

    case WIFI_STEP_ENTER_TRANSPARENT:
        if (sub_step == SUB_INIT) {
            if (ESP8266_SendCmd("AT+CIPMODE=1") == ESP_RESULT_OK) {
                step_start_tick = now;
                sub_step = SUB_WAIT;
            }
        } else if (sub_step == SUB_WAIT) {
            ESP_Result_t r = ESP8266_GetCmdResult();
            if (r == ESP_RESULT_OK) {
                if (ESP8266_SendCmd("AT+CIPSEND") == ESP_RESULT_OK) {
                    step_start_tick = now;
                    sub_step = SUB_DONE;
                } else {
                    retry_or_error();
                }
            } else if (r == ESP_RESULT_TIMEOUT || r == ESP_RESULT_ERROR) {
                retry_or_error();
            }
        } else if (sub_step == SUB_DONE) {
            ESP_Result_t r = ESP8266_GetCmdResult();
            if (r == ESP_RESULT_OK) {
                /* CIPSEND 返回 ">"，进入透传模式 */
                ESP8266_SetTransparentMode();
                wifi_connected = true;
                retry_count = 0;
                wifi_step = WIFI_STEP_RUNNING;
                sub_step = SUB_INIT;
                LOG_INFO("[WiFi] 透传模式已建立，运行中");
            } else if (r == ESP_RESULT_TIMEOUT || r == ESP_RESULT_ERROR) {
                retry_or_error();
            }
        }
        break;

    case WIFI_STEP_RUNNING:
        if (!ESP8266_IsTransparent()) {
            wifi_connected = false;
            WiFi_RequestReconnect();
        }
        break;

    case WIFI_STEP_ERROR:
        if (now - step_start_tick > 3000) {
            WiFi_Reset();
        }
        break;
    }
}
