#ifndef RING_BUFFER_H
#define RING_BUFFER_H

#include <stdint.h>
#include <stddef.h>
#include <stdbool.h>

/* FIFO 环形缓冲区：按整帧入队/出队，溢出时丢弃最旧帧 */

typedef struct {
    uint8_t *buf;
    uint16_t size;
    uint16_t head;   /* 写入位置 */
    uint16_t tail;   /* 读取位置 */
    uint16_t count;  /* 当前已用字节数 */
} RingBuffer_t;

/* 初始化环形缓冲区，buf 需由调用方分配 */
void RB_Init(RingBuffer_t *rb, uint8_t *buf, uint16_t size);

/* 写入一帧数据，返回实际写入字节数；溢出返回 0 */
uint16_t RB_Put(RingBuffer_t *rb, const uint8_t *data, uint16_t len);

/* 读取一帧数据，data 长度必须 >= 帧数据后面跟的 uint16_t 长度字段 */
/* 返回 0 表示队列为空，>0 为帧长度（不包含长度字段） */
uint16_t RB_Get(RingBuffer_t *rb, uint8_t *data, uint16_t max_len);

/* 已存储字节数 */
uint16_t RB_Count(const RingBuffer_t *rb);

/* 总容量 */
uint16_t RB_Capacity(const RingBuffer_t *rb);

/* 清空缓冲区 */
void RB_Flush(RingBuffer_t *rb);

#endif /* RING_BUFFER_H */
