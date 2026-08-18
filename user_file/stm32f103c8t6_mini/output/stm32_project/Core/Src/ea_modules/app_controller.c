#include "app_controller.h"
#include "esp8266_at.h"
#include "led.h"
#include "key.h"
#include "board_config.h"
#include "debug_log.h"
#include <string.h>
#include <stdio.h>

/* ========== 业务状态 ========== */
typedef enum {
    APP_STATE_INIT = 0,
    APP_STATE_WAIT_CLIENT,
    APP_STATE_RUNNING
} app_state_t;

static app_state_t app_state = APP_STATE_INIT;
static uint32_t    last_key_scan_ms = 0;

/* ========== +IPD 数据回调 ========== */

static void on_ipd_received(uint8_t link_id, const uint8_t *payload, uint16_t len)
{
    (void)link_id; /* 本设计不区分多客户端 */

    debug_log_printf("[STATE] 收到指令: \"%.*s\" (len=%d)\r\n",
                     (int)len, (const char *)payload, (int)len);

    /* 精确匹配单字节 ASCII '0' (0x30) → LED 灭 */
    if (len == 1 && payload[0] == '0') {
        led_off();
        debug_log_puts("[STATE] LED → 灭\r\n");
    } else {
        /* 收到任何其他内容 → LED 亮 */
        led_on();
        debug_log_puts("[STATE] LED → 亮\r\n");
    }
}

/* ========== 按键事件处理 ========== */

static void handle_key_press(void)
{
    led_toggle();

    esp_state_t esp_st = esp_get_state();
    uint8_t client = esp_get_client_link();

    debug_log_printf("[BUTTON] name=K2 event=toggle\r\n");

    if (led_is_on()) {
        debug_log_puts("[STATE] LED → 亮 (按键翻转)\r\n");
    } else {
        debug_log_puts("[STATE] LED → 灭 (按键翻转)\r\n");
    }

    /* 仅在客户端已连接时发送通知 */
    if (esp_st == ESP_STATE_RUNNING && client != 0xFF) {
        if (led_is_on()) {
            esp_send_data(client, (const uint8_t *)"LED:ON", 7);
            debug_log_puts("[STATE] 发送 LED:ON 通知客户端\r\n");
        } else {
            esp_send_data(client, (const uint8_t *)"LED:OFF", 8);
            debug_log_puts("[STATE] 发送 LED:OFF 通知客户端\r\n");
        }
    } else {
        debug_log_puts("[STATE] 无客户端连接，跳过通知\r\n");
    }
}

/* ========== 公共接口 ========== */

void app_init(void)
{
    app_state = APP_STATE_INIT;
    last_key_scan_ms = 0;

    led_init();
    key_init();
    esp_init(on_ipd_received);

    debug_log_puts("[BOOT] app_init 完成\r\n");
}

void app_tick(void)
{
    uint32_t now = HAL_GetTick();

    /* 驱动 ESP8266 状态机 */
    esp_poll();

    /* 更新业务状态 */
    esp_state_t esp_st = esp_get_state();
    switch (app_state) {
    case APP_STATE_INIT:
        if (esp_st >= ESP_STATE_WAIT_CLIENT) {
            app_state = APP_STATE_WAIT_CLIENT;
        }
        break;

    case APP_STATE_WAIT_CLIENT:
        if (esp_st == ESP_STATE_RUNNING) {
            app_state = APP_STATE_RUNNING;
            /* 亮灯表示已连接 */
            led_on();
            debug_log_puts("[STATE] 进入运行模式，LED 点亮\r\n");
        }
        break;

    case APP_STATE_RUNNING:
        if (esp_st < ESP_STATE_WAIT_CLIENT) {
            /* ESP 异常，回到等待态 */
            app_state = APP_STATE_WAIT_CLIENT;
            debug_log_puts("[STATE] 连接异常，回到等待模式\r\n");
        }
        break;
    }

    /* 按键扫描: 每 10ms 执行一次，独立于网络状态 */
    if ((now - last_key_scan_ms) >= KEY_SCAN_PERIOD_MS) {
        last_key_scan_ms = now;
        if (key_scan()) {
            handle_key_press();
        }
    }
}
