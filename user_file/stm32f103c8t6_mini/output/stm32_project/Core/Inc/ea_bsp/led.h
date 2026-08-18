#ifndef __EA_BSP_LED_H
#define __EA_BSP_LED_H

#ifdef __cplusplus
extern "C" {
#endif

#include <stdbool.h>

void led_init(void);
void led_on(void);
void led_off(void);
void led_toggle(void);
bool led_is_on(void);

#ifdef __cplusplus
}
#endif

#endif /* __EA_BSP_LED_H */
