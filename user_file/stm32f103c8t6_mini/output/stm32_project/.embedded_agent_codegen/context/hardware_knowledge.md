# 硬件知识：stm32f103c8t6_mini

- 目标厂商：STMicroelectronics
- 目标芯片：UNKNOWN
- 目标封装：UNKNOWN

## 已解析页面

### 第 1 页

```json
{
  "chip": "UNKNOWN",
  "circuits": [
    {
      "active_level": "unknown",
      "connection": "P1.1, P3.2, P4.2, P5.5 接3V3",
      "evidence": "多个连接器引脚标注3V3",
      "gpio_pin": "unknown",
      "name": "3V3电源",
      "type": "power"
    },
    {
      "active_level": "unknown",
      "connection": "P1.2, P2.1, P3.1, P4.1 接5V0",
      "evidence": "多个连接器引脚标注5V0",
      "gpio_pin": "unknown",
      "name": "5V0电源",
      "type": "power"
    },
    {
      "active_level": "unknown",
      "connection": "P1.15/16, P2.3, P3.3, P4.3, P5.1 接GND",
      "evidence": "多个连接器引脚标注GND",
      "gpio_pin": "unknown",
      "name": "GND",
      "type": "power"
    }
  ],
  "confidence": "medium",
  "led_circuits": [],
  "modules": [
    {
      "evidence": "P5模块标注ESP8266，通过USART2_TX/RX与MCU连接，扩展板说明第6条P5为ESP8266 WIFI模块接口",
      "interface": "UART",
      "name": "ESP8266"
    }
  ],
  "open_questions": [
    "图中未显示MCU芯片本体，仅通过连接器P1的丝印和注释推断引脚映射，实际MCU型号和封装无法从本页确定",
    "P5的ESP8266模块中GPIO0和GPIO2引脚未明确连接到MCU GPIO还是仅模块内部使用",
    "P4的引脚6标注未完整显示，无法确认是否有额外信号",
    "未显示任何LED、按键或复位电路，本页仅为扩展板接口转接原理图"
  ],
  "package": "UNKNOWN",
  "page_index": 1,
  "peripherals": [
    {
      "name": "USART2",
      "pins": [
        "PA2",
        "PA3"
      ],
      "type": "UART"
    },
    {
      "name": "I2C2",
      "pins": [
        "PB10",
        "PB11"
      ],
      "type": "I2C"
    }
  ],
  "pins": [
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "P1.3 / P4.4 / P5.4",
      "evidence": "P1引脚3标注USART2_TX，右侧注释USART2 TX ↔ PA2，同时连接P4的UART接口和P5的ESP8266模块",
      "net": "USART2_TX",
      "pin": "PA2",
      "signal": "USART2_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "P1.5 / P4.5 / P5.8",
      "evidence": "P1引脚5标注USART2_RX，右侧注释USART2 RX ↔ PA3，同时连接P4的UART接口和P5的ESP8266模块",
      "net": "USART2_RX",
      "pin": "PA3",
      "signal": "USART2_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.4 / P4.7",
      "evidence": "P1引脚4标注PA4，P4引脚7标注PA4",
      "net": "PA4",
      "pin": "PA4",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.6 / P2.4",
      "evidence": "P1引脚6标注PA6，P2引脚4标注PA6，扩展板说明P2为GPIO接口",
      "net": "PA6",
      "pin": "PA6",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.8 / P2.5",
      "evidence": "P1引脚8标注PA7，P2引脚5标注PA7",
      "net": "PA7",
      "pin": "PA7",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.10 / P2.6",
      "evidence": "P1引脚10标注PA8，P2引脚6标注PA8",
      "net": "PA8",
      "pin": "PA8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.11 / P2.7",
      "evidence": "P1引脚11标注PB8，P2引脚7标注PB8",
      "net": "PB8",
      "pin": "PB8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.13 / P2.8",
      "evidence": "P1引脚13标注PB9，P2引脚8标注PB9",
      "net": "PB9",
      "pin": "PB9",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "P1.7 / P3.6",
      "evidence": "P1引脚7标注I2C2_SCL，右侧注释I2C2_SCL ↔ PB10，P3引脚6标注I2C2_SCL",
      "net": "I2C2_SCL",
      "pin": "PB10",
      "signal": "I2C2_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "P1.9 / P3.4",
      "evidence": "P1引脚9标注I2C2_SDA，右侧注释I2C2_SDA ↔ PB11，P3引脚4标注I2C2_SDA",
      "net": "I2C2_SDA",
      "pin": "PB11",
      "signal": "I2C2_SDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.14",
      "evidence": "P1引脚14标注PB15",
      "net": "PB15",
      "pin": "PB15",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.12 / P3.8",
      "evidence": "P1引脚12标注PC13，P3引脚8标注PC13",
      "net": "PC13",
      "pin": "PC13",
      "signal": "GPIO"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/stm32f103c8t6_mini/output/analysis/schematic_pages/100ASK_STM32F103_MINI__1779889439_ab8bb615_p1.png"
}
```

### 第 2 页

```json
{
  "chip": "STM32F103C8T6",
  "circuits": [
    {
      "active_level": "low",
      "connection": "3V3 -> R20 10K -> KEY/PA0，K2 按下接地",
      "evidence": "K2 为 User Key，R20 上拉，按下低电平有效",
      "gpio_pin": "PA0",
      "name": "User Key K2",
      "type": "KEY"
    },
    {
      "active_level": "low",
      "connection": "3V3 -> R19 10K -> RESET/NRST，K1 按下接地",
      "evidence": "K1 为 Reset 按键，低电平复位",
      "gpio_pin": "NRST",
      "name": "Reset K1",
      "type": "RESET"
    },
    {
      "active_level": "high",
      "connection": "3V3 -> R1 10K -> BOOT0 -> R2 1K -> GND",
      "evidence": "BOOT0 默认经分压电阻为高电平",
      "gpio_pin": "BOOT0",
      "name": "BOOT0 配置",
      "type": "BOOT"
    },
    {
      "active_level": "high",
      "connection": "3V3 -> R3 47K -> BOOT1",
      "evidence": "BOOT1 经 R3 47K 上拉到 3V3",
      "gpio_pin": "BOOT1",
      "name": "BOOT1 配置",
      "type": "BOOT"
    }
  ],
  "confidence": "high",
  "led_circuits": [
    {
      "anode_net": "3V3",
      "cathode_net": "LED",
      "drive_polarity": "active_low",
      "evidence": "D2 Blue LED 阳极接 3V3，阴极经 R22 10K 接 LED 网络到 PA1",
      "gpio_net": "LED",
      "gpio_pin": "PA1",
      "name": "User LED",
      "on_level": "GPIO_LOW",
      "refdes": "D2",
      "resistor_value": "10K",
      "series_resistor": "R22"
    },
    {
      "anode_net": "3V3",
      "cathode_net": "GND",
      "drive_polarity": "unknown",
      "evidence": "D1 Red LED 直接接 3V3 经 R21 到 GND，无 GPIO 控制，非用户可控",
      "gpio_net": "unknown",
      "gpio_pin": "unknown",
      "name": "Power LED",
      "on_level": "unknown",
      "refdes": "D1",
      "resistor_value": "10K",
      "series_resistor": "R21"
    }
  ],
  "modules": [
    {
      "evidence": "U2 CH340G 通过 USART1_TX/RX 连接 MCU，提供 USB 转串口功能",
      "interface": "UART",
      "name": "CH340G USB转串口"
    },
    {
      "evidence": "U7 W25Q64 通过 SPI1_NSS/SCK/MISO/MOSI 连接 MCU",
      "interface": "SPI",
      "name": "W25Q64 FLASH"
    },
    {
      "evidence": "U6 AT24C02 通过 I2C1_SCL/SDA 连接 MCU",
      "interface": "I2C",
      "name": "AT24C02 EEPROM"
    },
    {
      "evidence": "J1 HS0038 通过 IRDA 网络接 PB1 TIM3_CH4",
      "interface": "GPIO",
      "name": "HS0038 红外接收"
    },
    {
      "evidence": "U4/U5 SGM3157 通过 P2 开关控制 USB DM/DP 路径选择",
      "interface": "GPIO",
      "name": "SGM3157 USB切换开关"
    }
  ],
  "open_questions": [
    "D2 LED 的 PA1 驱动极性需确认：LED 网络标注在 R22 与 PA1 之间，但 D2 阴极方向未明确箭头，需确认是否为 3V3->R22->D2->PA1 的 active_low 拓扑",
    "PC14/PC15 标注为 OSC32_IN/OUT 但连接 8MHz 晶振 X2，而非 32.768kHz 晶振，是否为标注错误或特殊设计",
    "P2 ON_OFF 开关控制 U4/U5 的 B1 引脚，但 B1 网络未完整标注连接关系，USB 切换控制逻辑需确认",
    "PA11/PA12 的 USB 功能通过 SGM3157 切换，切换后是否连接到 CH340G 的 USB_DP/DM 或 P1 USB 接口需确认完整路径",
    "PB0、PB14 等 GPIO 无外部连接标注，是否为未使用引脚或内部连接未显示"
  ],
  "package": "LQFP48",
  "page_index": 2,
  "peripherals": [
    {
      "name": "USART1",
      "pins": [
        "PA9",
        "PA10"
      ],
      "type": "UART"
    },
    {
      "name": "USART2",
      "pins": [
        "PA2",
        "PA3"
      ],
      "type": "UART"
    },
    {
      "name": "SPI1",
      "pins": [
        "PA15",
        "PB3",
        "PB4",
        "PB5"
      ],
      "type": "SPI"
    },
    {
      "name": "I2C1",
      "pins": [
        "PB6",
        "PB7"
      ],
      "type": "I2C"
    },
    {
      "name": "I2C2",
      "pins": [
        "PB10",
        "PB11"
      ],
      "type": "I2C"
    },
    {
      "name": "TIM3_CH4",
      "pins": [
        "PB1"
      ],
      "type": "TIM"
    },
    {
      "name": "USB",
      "pins": [
        "PA11",
        "PA12"
      ],
      "type": "USB"
    },
    {
      "name": "SWD",
      "pins": [
        "PA13",
        "PA14"
      ],
      "type": "SWD"
    }
  ],
  "pins": [
    {
      "active_level": "low",
      "circuit_role": "KEY",
      "connected_to": "K2 User Key",
      "evidence": "K2 按键经 R20 10K 上拉到 3V3，按下接地，KEY 网络接 PA0",
      "net": "KEY",
      "pin": "PA0",
      "signal": "WKUP"
    },
    {
      "active_level": "unknown",
      "circuit_role": "LED",
      "connected_to": "D2 User LED",
      "evidence": "LED 网络标注接 PA1，D2 为 Blue LED",
      "net": "LED",
      "pin": "PA1",
      "signal": "LED"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "P4 扩展接口 pin3",
      "evidence": "USART2_TX 网络标注接 PA2",
      "net": "USART2_TX",
      "pin": "PA2",
      "signal": "USART2_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "P4 扩展接口 pin5",
      "evidence": "USART2_RX 网络标注接 PA3",
      "net": "USART2_RX",
      "pin": "PA3",
      "signal": "USART2_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin4",
      "evidence": "P4 扩展接口 pin4 标注 PA4",
      "net": "PA4",
      "pin": "PA4",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin6",
      "evidence": "P4 扩展接口 pin6 标注 PA5",
      "net": "PA5",
      "pin": "PA5",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin8",
      "evidence": "P4 扩展接口 pin8 标注 PA6",
      "net": "PA6",
      "pin": "PA6",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin10",
      "evidence": "P4 扩展接口 pin10 标注 PA7",
      "net": "PA7",
      "pin": "PA7",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin9",
      "evidence": "P4 扩展接口 pin9 标注 PA8",
      "net": "PA8",
      "pin": "PA8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U2 CH340G pin2",
      "evidence": "USART1_TX 网络标注接 PA9",
      "net": "USART1_TX",
      "pin": "PA9",
      "signal": "USART1_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U2 CH340G pin3",
      "evidence": "USART1_RX 网络标注接 PA10",
      "net": "USART1_RX",
      "pin": "PA10",
      "signal": "USART1_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "USB",
      "connected_to": "U4/U5 SGM3157",
      "evidence": "PA11 标注 H_USB_DM，经 USB 切换开关",
      "net": "H_USB_DM",
      "pin": "PA11",
      "signal": "USB_DM"
    },
    {
      "active_level": "unknown",
      "circuit_role": "USB",
      "connected_to": "U4/U5 SGM3157",
      "evidence": "PA12 标注 H_USB_DP，经 USB 切换开关",
      "net": "H_USB_DP",
      "pin": "PA12",
      "signal": "USB_DP"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SWD",
      "connected_to": "P3 SWD 接口 pin7",
      "evidence": "PA13 标注 SWDIO，经 R6 100R 接 T_SWDIO_IN",
      "net": "T_SWDIO_IN",
      "pin": "PA13",
      "signal": "SWDIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SWD",
      "connected_to": "P3 SWD 接口 pin4",
      "evidence": "PA14 标注 SWCLK，经 R9 22R 接 T_JTCK",
      "net": "T_JTCK",
      "pin": "PA14",
      "signal": "SWCLK"
    },
    {
      "active_level": "low",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin1",
      "evidence": "SPI1_NSS 网络标注接 PA15，经 R15 10K 上拉到 3V3",
      "net": "SPI1_NSS",
      "pin": "PA15",
      "signal": "SPI1_NSS"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "U3 pin18",
      "evidence": "PB0 为 GPIO 引脚，无外部连接标注",
      "net": "PB0",
      "pin": "PB0",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "TIM",
      "connected_to": "J1 HS0038 pin1",
      "evidence": "PB1 标注 TIM3_CH4，IRDA 网络接红外接收头",
      "net": "IRDA",
      "pin": "PB1",
      "signal": "TIM3_CH4"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin6",
      "evidence": "SPI1_SCK 网络标注接 PB3",
      "net": "SPI1_SCK",
      "pin": "PB3",
      "signal": "SPI1_SCK"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin2",
      "evidence": "SPI1_MISO 网络标注接 PB4",
      "net": "SPI1_MISO",
      "pin": "PB4",
      "signal": "SPI1_MISO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin5",
      "evidence": "SPI1_MOSI 网络标注接 PB5",
      "net": "SPI1_MOSI",
      "pin": "PB5",
      "signal": "SPI1_MOSI"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "U6 AT24C02 pin6",
      "evidence": "I2C1_SCL 网络标注接 PB6，经 R17 10K 上拉",
      "net": "I2C1_SCL",
      "pin": "PB6",
      "signal": "I2C1_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "U6 AT24C02 pin5",
      "evidence": "I2C1_SDA 网络标注接 PB7，经 R18 10K 上拉",
      "net": "I2C1_SDA",
      "pin": "PB7",
      "signal": "I2C1_SDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin11",
      "evidence": "P4 扩展接口 pin11 标注 PB8",
      "net": "PB8",
      "pin": "PB8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin13",
      "evidence": "P4 扩展接口 pin13 标注 PB9",
      "net": "PB9",
      "pin": "PB9",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "P4 扩展接口 pin7",
      "evidence": "I2C2_SCL 网络标注接 PB10",
      "net": "I2C2_SCL",
      "pin": "PB10",
      "signal": "I2C2_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "P4 扩展接口 pin9",
      "evidence": "I2C2_SDA 网络标注接 PB11",
      "net": "I2C2_SDA",
      "pin": "PB11",
      "signal": "I2C2_SDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin12",
      "evidence": "P4 扩展接口 pin12 标注 PB12",
      "net": "PB12",
      "pin": "PB12",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin14",
      "evidence": "P4 扩展接口 pin14 标注 PB13",
      "net": "PB13",
      "pin": "PB13",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "U3 pin27",
      "evidence": "PB14 为 GPIO 引脚，无外部连接标注",
      "net": "PB14",
      "pin": "PB14",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P4 扩展接口 pin16",
      "evidence": "P4 扩展接口 pin16 标注 PB15",
      "net": "PB15",
      "pin": "PB15",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "U3 pin2",
      "evidence": "PC13 标注 TAMPER，接 3V3",
      "net": "PC13",
      "pin": "PC13",
      "signal": "TAMPER"
    },
    {
      "active_level": "unknown",
      "circuit_role": "OSC",
      "connected_to": "X2 8MHz pin1",
      "evidence": "PC14 标注 OSC32_IN，实际接 8MHz 晶振 X2",
      "net": "OSC_IN",
      "pin": "PC14",
      "signal": "OSC32_IN"
    },
    {
      "active_level": "unknown",
      "circuit_role": "OSC",
      "connected_to": "X2 8MHz pin3",
      "evidence": "PC15 标注 OSC32_OUT，实际接 8MHz 晶振 X2",
      "net": "OSC_OUT",
      "pin": "PC15",
      "signal": "OSC32_OUT"
    },
    {
      "active_level": "low",
      "circuit_role": "RESET",
      "connected_to": "K1 Reset 按键/R1/R2/R4",
      "evidence": "NRST 经 R19 10K 上拉到 3V3，K1 按下接地复位",
      "net": "RESET",
      "pin": "NRST",
      "signal": "RESET"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "R1/R2 分压",
      "evidence": "BOOT0 经 R1 10K 接 3V3，R2 1K 接地，默认高电平",
      "net": "BOOT0",
      "pin": "BOOT0",
      "signal": "BOOT0"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "R3 47K 上拉",
      "evidence": "BOOT1 经 R3 47K 上拉到 3V3",
      "net": "BOOT1",
      "pin": "BOOT1",
      "signal": "BOOT1"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/stm32f103c8t6_mini/output/analysis/schematic_pages/100ASK_STM32F103_MINI_c3424b37_p1.png"
}
```

## 硬件拓扑规则修正

以下内容由通用电路拓扑规则从原理图连接关系推断，用于覆盖模型保守输出的 unknown：

```json
[
  {
    "anode_net": "3V3",
    "cathode_net": "LED",
    "drive_polarity": "active_low",
    "evidence": "硬件拓扑规则：3V3 -> D2 -> R22 -> GPIO PA1，GPIO 低电平灌电流点亮。 原始证据：D2 Blue LED 阳极接 3V3，阴极经 R22 10K 接 LED 网络到 PA1",
    "gpio_net": "LED",
    "gpio_pin": "PA1",
    "name": "User LED",
    "on_level": "GPIO_LOW",
    "refdes": "D2",
    "resistor_value": "10K",
    "series_resistor": "R22",
    "topology_rule": {
      "previous": {
        "drive_polarity": "active_low",
        "on_level": "GPIO_LOW"
      },
      "reason": "3V3 -> D2 -> R22 -> GPIO PA1，GPIO 低电平灌电流点亮",
      "rule": "led_supply_to_gpio_sink"
    }
  }
]
```
