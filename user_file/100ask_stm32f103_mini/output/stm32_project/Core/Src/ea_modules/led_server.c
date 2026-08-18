#include "ea_modules/led_server.h"
#include "ea_modules/esp8266_at.h"
#include "ea_bsp/led_bsp.h"
#include "ea_bsp/button_bsp.h"
#include "debug_log.h"
#include <string.h>

/* 当前 TCP 客户端 link_id */
static uint8_t  client_link_id = 0;
static uint8_t  client_connected = 0;

/* 按键扫描周期分频 (避免每次 Tick 都检测) */
static uint8_t  tick_counter = 0;

/* ==================== ESP8266 数据接收回调 ==================== */
static void LedServer_OnData(uint8_t link_id, const uint8_t *data, uint16_t len)
{
    DEBUG_PRINTF("LED Server 收到数据 [link=%d, len=%d]: ", link_id, len);
    for (uint16_t i = 0; i < len; i++) {
        DEBUG_PRINTF("%c", data[i]);
    }
    DEBUG_PRINTF("\r\n");

    if (len == 0) return;

    /* 判断消息内容: '0' (0x30) → 灭灯; 其他 → 亮灯 */
    if (len == 1 && data[0] == '0') {
        Led_Off();
        DEBUG_PRINTF("LED 灭 (TCP命令)\r\n");
        /* 回复 LED:OFF */
        const char *reply = "LED:OFF";
        Esp8266_Send(link_id, (const uint8_t *)reply, strlen(reply));
    } else {
        Led_On();
        DEBUG_PRINTF("LED 亮 (TCP命令)\r\n");
        /* 回复 LED:ON */
        const char *reply = "LED:ON";
        Esp8266_Send(link_id, (const uint8_t *)reply, strlen(reply));
    }
}

/* ==================== ESP8266 连接状态回调 ==================== */
static void LedServer_OnConn(uint8_t link_id, Esp8266_ConnState_t state)
{
    if (state == ESP8266_CONN_CONNECT) {
        DEBUG_PRINTF("LED Server: 客户端连接 link=%d\r\n", link_id);
        if (!client_connected) {
            client_link_id = link_id;
            client_connected = 1;
        }
    } else if (state == ESP8266_CONN_CLOSED) {
        DEBUG_PRINTF("LED Server: 客户端断开 link=%d\r\n", link_id);
        if (link_id == client_link_id) {
            client_connected = 0;
            client_link_id = 0;
        }
    }
}

/* ==================== 公开接口 ==================== */
void LedServer_Init(void)
{
    DEBUG_PRINTF("LED Server 初始化\r\n");
    client_link_id = 0;
    client_connected = 0;
    tick_counter = 0;

    /* 注册 ESP8266 回调 */
    Esp8266_RegisterDataCallback(LedServer_OnData);
    Esp8266_RegisterConnCallback(LedServer_OnConn);
}

void LedServer_Tick(void)
{
    /* 按键扫描 (下降沿检测) */
    if (Button_DetectPress()) {
        DEBUG_PRINTF("按键按下\r\n");
        Led_Toggle();
        if (Led_GetState()) {
            DEBUG_PRINTF("LED 亮 (按键翻转)\r\n");
        } else {
            DEBUG_PRINTF("LED 灭 (按键翻转)\r\n");
        }

        /* 通知已连接的客户端 */
        if (client_connected) {
            const char *msg;
            if (Led_GetState()) {
                msg = "LED:ON";
            } else {
                msg = "LED:OFF";
            }
            DEBUG_PRINTF("通知客户端: %s\r\n", msg);
            Esp8266_Send(client_link_id, (const uint8_t *)msg, strlen(msg));
        } else {
            DEBUG_PRINTF("无客户端连接, 不发送通知\r\n");
        }
    }
}
