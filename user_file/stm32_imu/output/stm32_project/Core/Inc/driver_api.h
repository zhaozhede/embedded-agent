#ifndef DRIVER_API_H
#define DRIVER_API_H

#include <stdint.h>

/* 应用层统一入口 */

/* 系统状态 */
typedef enum {
    SYS_STATE_INIT = 0,
    SYS_STATE_READY,
    SYS_STATE_WIFI_CONNECTING,
    SYS_STATE_TRANSPARENT_RUNNING,
    SYS_STATE_TRANSMIT_ACTIVE,    /* 透传运行 + IMU 传输中 */
    SYS_STATE_ERROR,
} SystemState_t;

/* 所有模块初始化 */
void Driver_Init(void);

/* 主循环每次调用 */
void Driver_Tick(void);

/* 获取系统状态 */
SystemState_t Driver_GetState(void);

#endif /* DRIVER_API_H */
