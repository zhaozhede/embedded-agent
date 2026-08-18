#ifndef __DRIVER_API_H__
#define __DRIVER_API_H__

#ifdef __cplusplus
extern "C" {
#endif

/* 统一驱动初始化: 按顺序初始化所有模块 */
void Driver_Init(void);

/* 统一驱动周期调度: 在主循环中调用 */
void Driver_Tick(void);

#ifdef __cplusplus
}
#endif

#endif /* __DRIVER_API_H__ */
