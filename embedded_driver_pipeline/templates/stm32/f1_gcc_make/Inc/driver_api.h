#ifndef DRIVER_API_H
#define DRIVER_API_H

#ifdef __cplusplus
extern "C" {
#endif

void Driver_Init(void);
void Driver_Tick(void);
const char *Driver_Describe(void);

#ifdef __cplusplus
}
#endif

#endif
