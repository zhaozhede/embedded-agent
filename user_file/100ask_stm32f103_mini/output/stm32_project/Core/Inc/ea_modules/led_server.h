#ifndef __LED_SERVER_H__
#define __LED_SERVER_H__

#ifdef __cplusplus
extern "C" {
#endif

#include <stdint.h>

/* 初始化 LED 服务器 (注册 ESP8266 回调) */
void LedServer_Init(void);

/* 周期调用: 处理按键扫描、LED状态、客户端消息
   应在主循环中以 ~10ms 周期调用 */
void LedServer_Tick(void);

#ifdef __cplusplus
}
#endif

#endif /* __LED_SERVER_H__ */
