#include "ring_buffer.h"
#include <string.h>

/* 帧存储格式：[2字节帧长度 LE] [帧数据] */
#define RB_FRAME_HDR_SIZE 2

void RB_Init(RingBuffer_t *rb, uint8_t *buf, uint16_t size)
{
    rb->buf   = buf;
    rb->size  = size;
    rb->head  = 0;
    rb->tail  = 0;
    rb->count = 0;
}

uint16_t RB_Put(RingBuffer_t *rb, const uint8_t *data, uint16_t len)
{
    if (rb == NULL || rb->buf == NULL || data == NULL || len == 0) {
        return 0;
    }

    uint16_t total_len = RB_FRAME_HDR_SIZE + len;
    if (total_len > rb->size) {
        return 0; /* 单帧超过缓冲区总容量 */
    }

    /* 溢出时丢弃最旧帧 */
    while (rb->count + total_len > rb->size) {
        if (rb->count == 0) {
            return 0; /* 无法丢弃空队列 */
        }
        /* 读取并丢弃最旧帧的长度 */
        uint16_t oldest_len;
        memcpy(&oldest_len, &rb->buf[rb->tail], RB_FRAME_HDR_SIZE);
        uint16_t drop_size = RB_FRAME_HDR_SIZE + oldest_len;
        rb->tail  = (rb->tail + drop_size) % rb->size;
        rb->count -= drop_size;
    }

    /* 写入帧长度头 */
    memcpy(&rb->buf[rb->head], &len, RB_FRAME_HDR_SIZE);
    rb->head = (rb->head + RB_FRAME_HDR_SIZE) % rb->size;
    rb->count += RB_FRAME_HDR_SIZE;

    /* 写入帧数据 */
    uint16_t remaining = rb->size - rb->head;
    if (len <= remaining) {
        memcpy(&rb->buf[rb->head], data, len);
    } else {
        memcpy(&rb->buf[rb->head], data, remaining);
        memcpy(&rb->buf[0], data + remaining, len - remaining);
    }
    rb->head = (rb->head + len) % rb->size;
    rb->count += len;

    return len;
}

uint16_t RB_Get(RingBuffer_t *rb, uint8_t *data, uint16_t max_len)
{
    if (rb == NULL || rb->buf == NULL || data == NULL || rb->count < RB_FRAME_HDR_SIZE) {
        return 0;
    }

    /* 读取帧长度 */
    uint16_t frame_len;
    memcpy(&frame_len, &rb->buf[rb->tail], RB_FRAME_HDR_SIZE);

    if (frame_len == 0 || frame_len > max_len) {
        return 0;
    }

    uint16_t total_len = RB_FRAME_HDR_SIZE + frame_len;
    if (rb->count < total_len) {
        return 0;
    }

    /* 跳过长度头，读取帧数据 */
    uint16_t data_start = (rb->tail + RB_FRAME_HDR_SIZE) % rb->size;
    uint16_t remaining   = rb->size - data_start;
    if (frame_len <= remaining) {
        memcpy(data, &rb->buf[data_start], frame_len);
    } else {
        memcpy(data, &rb->buf[data_start], remaining);
        memcpy(data + remaining, &rb->buf[0], frame_len - remaining);
    }

    rb->tail  = (rb->tail + total_len) % rb->size;
    rb->count -= total_len;

    return frame_len;
}

uint16_t RB_Count(const RingBuffer_t *rb)
{
    return (rb != NULL) ? rb->count : 0;
}

uint16_t RB_Capacity(const RingBuffer_t *rb)
{
    return (rb != NULL) ? rb->size : 0;
}

void RB_Flush(RingBuffer_t *rb)
{
    if (rb != NULL) {
        rb->head  = 0;
        rb->tail  = 0;
        rb->count = 0;
    }
}
