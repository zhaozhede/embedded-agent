#ifndef __EA_MODULES_ESP8266_AT_H
#define __EA_MODULES_ESP8266_AT_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>
#include <stdbool.h>

/* +IPD 数据回调: link_id, payload, 长度 */
typedef void (*esp_ipd_callback_t)(uint8_t link_id, const uint8_t *payload, uint16_t len);

/* ESP8266 AT 引擎初始化状态 */
typedef enum {
    ESP_STATE_INIT = 0,
    ESP_STATE_AT_TEST,
    ESP_STATE_AT_CWMODE,
    ESP_STATE_AT_CWSAP,
    ESP_STATE_AT_CIPMUX,
    ESP_STATE_AT_CIPSERVER,
    ESP_STATE_WAIT_CLIENT,
    ESP_STATE_RUNNING,
    ESP_STATE_ERROR
} esp_state_t;

void esp_init(esp_ipd_callback_t ipd_cb);
void esp_poll(void);
bool esp_send_data(uint8_t link_id, const uint8_t *data, uint16_t len);

/* 获取当前状态和客户端 link_id (仅 RUNNING 态有效; 0xFF 表示无效) */
esp_state_t esp_get_state(void);
uint8_t    esp_get_client_link(void);

/* 由 USART2 中断回调调用：将接收到的字节推入环形缓冲 */
void esp_uart_rx_push(uint8_t byte);

#ifdef __cplusplus
}
#endif

#endif /* __EA_MODULES_ESP8266_AT_H */
