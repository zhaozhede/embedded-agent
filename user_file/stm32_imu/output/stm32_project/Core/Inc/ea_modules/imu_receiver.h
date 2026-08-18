#ifndef IMU_RECEIVER_H
#define IMU_RECEIVER_H

#include <stdint.h>
#include <stdbool.h>

/* IMU 数据帧类型 */
typedef enum {
    IMU_FRAME_RAW       = 0x04,  /* 原始数据（9轴，18字节） */
    IMU_FRAME_QUATERNION = 0x16, /* 四元数（16字节） */
    IMU_FRAME_EULER     = 0x26,  /* 欧拉角（12字节） */
    IMU_FRAME_BAROMETER = 0x32,  /* 气压计（16字节） */
    IMU_FRAME_UNKNOWN   = 0xFF,
} IMU_FrameType_t;

/* IMU 统计信息 */
typedef struct {
    uint32_t total_rx_frames;   /* 累计接收帧数 */
    uint32_t valid_frames;      /* 校验通过帧数 */
    uint32_t error_frames;      /* 校验失败帧数 */
    uint32_t overflow_drops;    /* 缓冲区溢出丢弃帧数 */
    float    fps;               /* 当前帧率 */
} IMU_Stats_t;

void IMU_Init(void);
void IMU_Start(void);
void IMU_Stop(void);

/* 每个 tick 调用，处理 DMA+IDLE 接收和帧解析 */
void IMU_Tick(void);

/* 获取统计信息 */
void IMU_GetStats(IMU_Stats_t *stats);

/* 获取一帧数据（从缓冲区出队），返回数据长度，0 表示无帧 */
uint16_t IMU_GetFrame(uint8_t *buf, uint16_t max_len);

/* 告知是否开启传输（由按键控制） */
void IMU_SetTransmitEnable(bool enable);

/* 当前传输是否开启 */
bool IMU_IsTransmitEnabled(void);

/* 获取最近一帧的类型 */
IMU_FrameType_t IMU_GetLastFrameType(void);

#endif /* IMU_RECEIVER_H */
