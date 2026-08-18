#ifndef __EA_BSP_KEY_H
#define __EA_BSP_KEY_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdbool.h>

void key_init(void);
bool key_scan(void); /* 每 10ms 调用一次，返回本次是否有下降沿按下事件 */

#ifdef __cplusplus
}
#endif

#endif /* __EA_BSP_KEY_H */
