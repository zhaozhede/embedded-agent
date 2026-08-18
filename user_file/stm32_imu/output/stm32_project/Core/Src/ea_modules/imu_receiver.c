#include "imu_receiver.h"
#include "ring_buffer.h"
#include "board_config.h"
#include "debug_log.h"
#include <string.h>
#include <stdbool.h>

/* USART3 DMA 句柄（CubeMX 生成，外部声明） */
extern DMA_HandleTypeDef hdma_usart3_rx;

/* IMU 协议常量 */
#define IMU_HEADER1    0x7E
#define IMU_HEADER2    0x23
#define IMU_FRAME_MAX  64

/* DMA 接收缓冲区（2 倍帧长防止 DMA 循环时覆盖） */
#define DMA_RX_BUF_SIZE  256
static uint8_t  dma_rx_buf[2][DMA_RX_BUF_SIZE];
static uint8_t  dma_rx_idx = 0;  /* 当前使用的 buf 索引 */

/* 环形帧缓冲区 */
static uint8_t  rb_raw_buf[RB_SIZE];
static RingBuffer_t rb;

/* 帧解析状态机 */
typedef enum {
    PARSE_IDLE,
    PARSE_GOT_HDR1,
    PARSE_GOT_HDR2,
    PARSE_GOT_LEN,
    PARSE_DATA_PAYLOAD,  /* 接收数据字节（仅语义区分，实际由 PARSE_GOT_LEN 统一处理） */
} ParseState_t;

static ParseState_t parse_state = PARSE_IDLE;
static uint8_t  frame_buf[IMU_FRAME_MAX];
static uint8_t  frame_idx = 0;
static uint8_t  frame_len = 0;
static uint8_t  frame_cksum = 0;
static IMU_FrameType_t frame_type = IMU_FRAME_UNKNOWN;

/* 统计信息 */
static IMU_Stats_t stats = {0};
static uint32_t fps_counter = 0;
static uint32_t fps_last_tick = 0;
static uint32_t fps_period_ms = 1000; /* 每秒更新一次 FPS */

/* 传输控制 */
static bool transmit_enabled = false;

/* IDLE 标记 */
static volatile bool dma_idle_flag = false;
static volatile uint16_t dma_rx_len = 0;

/* ---- USART3 IDLE 回调 ---- */
void IMU_DMA_IdleCallback(void)
{
    /* 计算 DMA 已接收长度 */
    dma_rx_len = DMA_RX_BUF_SIZE - __HAL_DMA_GET_COUNTER(&hdma_usart3_rx);
    dma_idle_flag = true;
}

void IMU_Init(void)
{
    memset(dma_rx_buf, 0, sizeof(dma_rx_buf));
    dma_rx_idx = 0;
    dma_idle_flag = false;
    dma_rx_len = 0;

    RB_Init(&rb, rb_raw_buf, RB_SIZE);

    parse_state = PARSE_IDLE;
    frame_idx = 0;
    frame_len = 0;
    frame_cksum = 0;
    frame_type = IMU_FRAME_UNKNOWN;

    memset(&stats, 0, sizeof(stats));
    fps_counter = 0;
    fps_last_tick = HAL_GetTick();
    transmit_enabled = false;
}

void IMU_Start(void)
{
    /* 启动 DMA 循环接收 */
    memset(dma_rx_buf[dma_rx_idx], 0, DMA_RX_BUF_SIZE);
    dma_idle_flag = false;

    /* 先停止可能正在运行的 DMA */
    HAL_UART_DMAStop(IMU_UART);

    /* 启动 DMA 接收 */
    HAL_UART_Receive_DMA(IMU_UART, dma_rx_buf[dma_rx_idx], DMA_RX_BUF_SIZE);

    /* 使能 USART3 空闲中断 */
    __HAL_UART_ENABLE_IT(IMU_UART, UART_IT_IDLE);

    LOG_INFO("[IMU] 接收已启动");
}

void IMU_Stop(void)
{
    __HAL_UART_DISABLE_IT(IMU_UART, UART_IT_IDLE);
    HAL_UART_DMAStop(IMU_UART);
    LOG_INFO("[IMU] 接收已停止");
}

void IMU_SetTransmitEnable(bool enable)
{
    transmit_enabled = enable;
    LOG_INFO("[IMU] 传输 %s", enable ? "开启" : "关闭");
}

bool IMU_IsTransmitEnabled(void)
{
    return transmit_enabled;
}

void IMU_GetStats(IMU_Stats_t *s)
{
    if (s != NULL) {
        memcpy(s, &stats, sizeof(IMU_Stats_t));
    }
}

IMU_FrameType_t IMU_GetLastFrameType(void)
{
    return frame_type;
}

/* 验证帧校验和 */
static bool verify_checksum(const uint8_t *buf, uint8_t len)
{
    if (len < 4) return false;
    uint8_t sum = 0;
    for (uint8_t i = 0; i < len - 1; i++) {
        sum += buf[i];
    }
    return (sum == buf[len - 1]);
}

/* 解析一个字节，返回 true 表示得到一个完整帧 */
static bool parse_byte(uint8_t b)
{
    switch (parse_state) {
    case PARSE_IDLE:
        if (b == IMU_HEADER1) {
            parse_state = PARSE_GOT_HDR1;
            frame_buf[0] = b;
            frame_cksum = b;
            frame_idx = 1;
        }
        break;

    case PARSE_GOT_HDR1:
        if (b == IMU_HEADER2) {
            parse_state = PARSE_GOT_HDR2;
            frame_buf[1] = b;
            frame_cksum += b;
            frame_idx = 2;
        } else {
            parse_state = PARSE_IDLE;
        }
        break;

    case PARSE_GOT_HDR2:
        frame_len = b;
        if (frame_len < 4 || frame_len > IMU_FRAME_MAX) {
            parse_state = PARSE_IDLE;
            break;
        }
        parse_state = PARSE_GOT_LEN;
        frame_buf[2] = b;
        frame_cksum += b;
        frame_idx = 3;
        break;

    case PARSE_GOT_LEN:
        frame_buf[frame_idx] = b;
        frame_idx++;
        if (frame_idx < frame_len) {
            frame_cksum += b;
        }

        if (frame_idx == 4) {
            switch (b) {
            case 0x04: frame_type = IMU_FRAME_RAW; break;
            case 0x16: frame_type = IMU_FRAME_QUATERNION; break;
            case 0x26: frame_type = IMU_FRAME_EULER; break;
            case 0x32: frame_type = IMU_FRAME_BAROMETER; break;
            default:   frame_type = IMU_FRAME_UNKNOWN; break;
            }
        }
        if (frame_idx >= frame_len) {
            if (verify_checksum(frame_buf, frame_len)) {
                uint16_t written = RB_Put(&rb, frame_buf, frame_len);
                if (written > 0) {
                    stats.valid_frames++;
                    stats.total_rx_frames++;
                } else {
                    stats.overflow_drops++;
                    stats.error_frames++;
                }
            } else {
                stats.error_frames++;
                stats.total_rx_frames++;
            }
            parse_state = PARSE_IDLE;
            frame_idx = 0;
            return true;
        }
        break;

    default:
        parse_state = PARSE_IDLE;
        break;
    }
    return false;
}

void IMU_Tick(void)
{
    uint32_t now = HAL_GetTick();

    /* 处理 DMA 空闲中断 */
    if (dma_idle_flag) {
        dma_idle_flag = false;

        uint8_t *data = dma_rx_buf[dma_rx_idx];
        uint16_t len  = dma_rx_len;

        /* 解析接收到的所有字节 */
        for (uint16_t i = 0; i < len; i++) {
            parse_byte(data[i]);
        }

        /* 重新 arm DMA 接收 */
        dma_rx_idx ^= 1;
        memset(dma_rx_buf[dma_rx_idx], 0, DMA_RX_BUF_SIZE);
        HAL_UART_Receive_DMA(IMU_UART, dma_rx_buf[dma_rx_idx], DMA_RX_BUF_SIZE);
        __HAL_UART_ENABLE_IT(IMU_UART, UART_IT_IDLE);

        fps_counter++;
    }

    /* 每秒更新 FPS */
    if (now - fps_last_tick >= fps_period_ms) {
        float elapsed_sec = (now - fps_last_tick) / 1000.0f;
        if (elapsed_sec > 0) {
            stats.fps = fps_counter / elapsed_sec;
        }
        fps_counter = 0;
        fps_last_tick = now;
    }
}

uint16_t IMU_GetFrame(uint8_t *buf, uint16_t max_len)
{
    return RB_Get(&rb, buf, max_len);
}
