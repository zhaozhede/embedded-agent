#ifndef DRIVER_API_H
#define DRIVER_API_H

#ifdef __cplusplus
extern "C" {
#endif

/* 初始化板级支撑和需求功能模块；失败策略由具体项目补齐。 */
void Driver_Init(void);
/* 主循环周期调度入口，必须快速返回，不允许内部长时间阻塞。 */
void Driver_Tick(void);
/* 返回当前固件/模板简短描述，供调试日志或自检报告使用。 */
const char *Driver_Describe(void);

#ifdef __cplusplus
}
#endif

#endif
