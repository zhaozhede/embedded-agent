# 硬件知识：stm32_imu

- 目标厂商：STMicroelectronics
- 目标芯片：STM32F103C8T6
- 目标封装：LQFP48

## 已解析页面

### 第 1 页

```json
{
  "chip": "STM32F103C8T6",
  "circuits": [
    {
      "active_level": "low",
      "connection": "NRST经R10k上拉至+3V3，SW1按键接地实现手动复位",
      "evidence": "SW1按下时NRST接地，C10滤除干扰",
      "gpio_pin": "NRST",
      "name": "复位电路",
      "type": "reset"
    },
    {
      "active_level": "unknown",
      "connection": "BOOT0经R15(10kΩ)接地，BOOT1经R14(10kΩ)接地，H1跳线可选上拉",
      "evidence": "H1为2x3P跳线座，可选择BOOT0/BOOT1接+3V3或GND",
      "gpio_pin": "BOOT0/BOOT1",
      "name": "启动模式选择",
      "type": "boot"
    },
    {
      "active_level": "unknown",
      "connection": "USB1 VBUS_5V经AMS1117-3.3稳压至+3V3",
      "evidence": "U6 AMS1117-3.3输入VBUS_5V，输出+3V3，C7/C8/C9/C31滤波",
      "gpio_pin": "N/A",
      "name": "USB供电与LDO",
      "type": "power"
    },
    {
      "active_level": "low",
      "connection": "PA0/PA1分别接U9/U10按键，按键另一端接地",
      "evidence": "U9/U10为ZX-QD667.5TP轻触开关，但未见明确上拉电阻标注",
      "gpio_pin": "PA0/PA1",
      "name": "按键输入",
      "type": "key"
    }
  ],
  "confidence": "medium",
  "led_circuits": [
    {
      "anode_net": "+3V3",
      "cathode_net": "PC13",
      "drive_polarity": "active_low",
      "evidence": "+3V3→LED2阳极→LED2阴极→R11(1kΩ)→PC13，GPIO低电平灌电流点亮",
      "gpio_net": "PC13",
      "gpio_pin": "PC13",
      "name": "LED2",
      "on_level": "GPIO_LOW",
      "refdes": "LED2",
      "resistor_value": "1kΩ",
      "series_resistor": "R11"
    },
    {
      "anode_net": "+3V3",
      "cathode_net": "PC13",
      "drive_polarity": "active_low",
      "evidence": "+3V3→LED3阳极→LED3阴极→R12(1kΩ)→PC13，GPIO低电平灌电流点亮",
      "gpio_net": "PC13",
      "gpio_pin": "PC13",
      "name": "LED3",
      "on_level": "GPIO_LOW",
      "refdes": "LED3",
      "resistor_value": "1kΩ",
      "series_resistor": "R12"
    }
  ],
  "modules": [
    {
      "evidence": "U2 CH340N通过USART1_TX/RX连接MCU，实现USB转TTL串口",
      "interface": "UART",
      "name": "CH340N USB转串口"
    },
    {
      "evidence": "PA2/PA3/PB0/PB1标注ESP8266相关网络，具体连接需查看其他页",
      "interface": "UART/GPIO",
      "name": "ESP8266 WiFi模块"
    }
  ],
  "open_questions": [
    "PA0/PA1按键电路是否有内部上拉或外部上拉电阻？图中未明确显示上拉连接",
    "ESP8266模块的具体连接方式及使用哪些引脚？当前仅见网络标注，详细连接在其他页",
    "LED2和LED3共用PC13一个GPIO，是否同时点亮或需分时控制？",
    "H1跳线座的BOOT0/BOOT1具体跳线配置方式需确认",
    "USART3的H3接口是否用于ESP8266通信或其他外设？"
  ],
  "package": "LQFP48",
  "page_index": 1,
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
      "name": "USART3",
      "pins": [
        "PB10",
        "PB11"
      ],
      "type": "UART"
    },
    {
      "name": "SWD",
      "pins": [
        "PA13",
        "PA14"
      ],
      "type": "DEBUG"
    }
  ],
  "pins": [
    {
      "active_level": "low",
      "circuit_role": "LED",
      "connected_to": "LED2阴极",
      "evidence": "PC13经R11(1kΩ)连接LED2阴极，LED2阳极接+3V3，GPIO低电平点亮",
      "net": "PC13",
      "pin": "PC13",
      "signal": "GPIO/LED"
    },
    {
      "active_level": "low",
      "circuit_role": "LED",
      "connected_to": "LED3阴极",
      "evidence": "PC13经R12(1kΩ)连接LED3阴极，LED3阳极接+3V3，GPIO低电平点亮",
      "net": "PC13",
      "pin": "PC13",
      "signal": "GPIO/LED"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U2 CH340N pin1 TXD",
      "evidence": "U1 pin30 PA9标注USART1_TX(PA9)，连接至CH340N的TXD",
      "net": "USART1_TX(PA9)",
      "pin": "PA9",
      "signal": "USART1_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U2 CH340N pin5 RXD",
      "evidence": "U1 pin31 PA10标注USART1_RX(PA10)，连接至CH340N的RXD",
      "net": "USART1_RX(PA10)",
      "pin": "PA10",
      "signal": "USART1_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "DEBUG",
      "connected_to": "H4 pin1 SWCLK",
      "evidence": "U1 pin37 PA14标注SWCLK，连接至调试接口H4",
      "net": "SWCLK",
      "pin": "PA14",
      "signal": "SWCLK"
    },
    {
      "active_level": "unknown",
      "circuit_role": "DEBUG",
      "connected_to": "H4 pin3 SWDIO",
      "evidence": "U1 pin34 PA13标注SWDIO，连接至调试接口H4",
      "net": "SWDIO",
      "pin": "PA13",
      "signal": "SWDIO"
    },
    {
      "active_level": "low",
      "circuit_role": "RESET",
      "connected_to": "SW1/R13/C10",
      "evidence": "U1 pin7 NRST经R13(10kΩ)上拉至+3V3，SW1按键接地，低电平复位",
      "net": "RST",
      "pin": "NRST",
      "signal": "RESET"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "H1 pin3/R15",
      "evidence": "U1 pin44 BOOT0经R15(10kΩ)接地，H1跳线可选择接+3V3",
      "net": "BOOT0",
      "pin": "BOOT0",
      "signal": "BOOT0"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "H1 pin6/R14",
      "evidence": "U1 pin20 BOOT1经R14(10kΩ)接地，H1跳线可选择接+3V3",
      "net": "BOOT1",
      "pin": "PB2/BOOT1",
      "signal": "BOOT1"
    },
    {
      "active_level": "low",
      "circuit_role": "KEY",
      "connected_to": "U9 ZX-QD667.5TP pin2",
      "evidence": "U1 pin10 PA0连接按键U9，按键另一端接地，需确认是否有上拉",
      "net": "PA0",
      "pin": "PA0",
      "signal": "GPIO/KEY"
    },
    {
      "active_level": "low",
      "circuit_role": "KEY",
      "connected_to": "U10 ZX-QD667.5TP pin2",
      "evidence": "U1 pin11 PA1连接按键U10，按键另一端接地，需确认是否有上拉",
      "net": "PA1",
      "pin": "PA1",
      "signal": "GPIO/KEY"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO/other",
      "connected_to": "网络标注ESP8266相关",
      "evidence": "U1 pin12 PA2标注ESP8266相关网络连接",
      "net": "ESP8266相关网络",
      "pin": "PA2",
      "signal": "ESP8266相关"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO/other",
      "connected_to": "网络标注ESP8266相关",
      "evidence": "U1 pin13 PA3标注ESP8266相关网络连接",
      "net": "ESP8266相关网络",
      "pin": "PA3",
      "signal": "ESP8266相关"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO/other",
      "connected_to": "网络标注ESP8266相关",
      "evidence": "U1 pin18 PB0标注ESP8266相关网络连接",
      "net": "ESP8266相关网络",
      "pin": "PB0",
      "signal": "ESP8266相关"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO/other",
      "connected_to": "网络标注ESP8266相关",
      "evidence": "U1 pin19 PB1标注ESP8266相关网络连接",
      "net": "ESP8266相关网络",
      "pin": "PB1",
      "signal": "ESP8266相关"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "H3 pin1",
      "evidence": "U1 pin21 PB10标注USART3_TX(PB10)，连接至H3接口",
      "net": "USART3_TX(PB10)",
      "pin": "PB10",
      "signal": "USART3_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "H3 pin2",
      "evidence": "U1 pin22 PB11标注USART3_RX(PB11)，连接至H3接口",
      "net": "USART3_RX(PB11)",
      "pin": "PB11",
      "signal": "USART3_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "POWER/CLK",
      "connected_to": "X2 8MHz/C3/C4",
      "evidence": "U1 pin5 OSC_IN连接8MHz晶振X2及22pF负载电容",
      "net": "OSCIN",
      "pin": "OSC_IN",
      "signal": "HSE_OSC_IN"
    },
    {
      "active_level": "unknown",
      "circuit_role": "POWER/CLK",
      "connected_to": "X2 8MHz/C3/C4",
      "evidence": "U1 pin6 OSC_OUT连接8MHz晶振X2及22pF负载电容",
      "net": "OSCOUT",
      "pin": "OSC_OUT",
      "signal": "HSE_OSC_OUT"
    },
    {
      "active_level": "unknown",
      "circuit_role": "POWER/CLK",
      "connected_to": "X1 32.768kHz/C15/C16",
      "evidence": "U1 pin3 OSC32_IN连接32.768kHz晶振X1及12pF负载电容",
      "net": "OSC32IN",
      "pin": "OSC32_IN",
      "signal": "LSE_OSC_IN"
    },
    {
      "active_level": "unknown",
      "circuit_role": "POWER/CLK",
      "connected_to": "X1 32.768kHz/C15/C16",
      "evidence": "U1 pin4 OSC32_OUT连接32.768kHz晶振X1及12pF负载电容",
      "net": "OSC32OUT",
      "pin": "OSC32_OUT",
      "signal": "LSE_OSC_OUT"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/stm32_imu/output/analysis/schematic_pages/SCH_Schematic1_2026-05-18_262c8214_p1.png"
}
```

### 第 2 页

```json
{
  "chip": "ESP8266",
  "circuits": [
    {
      "active_level": "N/A",
      "connection": "AMS1117-3.3将VBUS_5V转换为+3V3",
      "evidence": "U13 AMS1117-3.3输入VBUS_5V输出+3V3",
      "gpio_pin": "N/A",
      "name": "LDO稳压电路",
      "type": "power"
    },
    {
      "active_level": "low",
      "connection": "RST经1kΩ上拉至+3V3",
      "evidence": "R1 1kΩ连接+3V3与RST引脚",
      "gpio_pin": "RST",
      "name": "ESP8266复位电路",
      "type": "reset"
    },
    {
      "active_level": "low",
      "connection": "GPIO15经1kΩ下拉到GND",
      "evidence": "R6 1kΩ将GPIO15固定拉低确保正常启动",
      "gpio_pin": "GPIO15",
      "name": "启动模式配置",
      "type": "boot"
    },
    {
      "active_level": "high",
      "connection": "EN经1kΩ上拉到+3V3",
      "evidence": "R4 1kΩ连接+3V3与EN引脚",
      "gpio_pin": "EN",
      "name": "芯片使能电路",
      "type": "power"
    },
    {
      "active_level": "N/A",
      "connection": "+3V3经R7-LED1到GND",
      "evidence": "LED1直接由+3V3供电，非GPIO控制",
      "gpio_pin": "unknown",
      "name": "电源指示LED",
      "type": "LED"
    }
  ],
  "confidence": "medium",
  "led_circuits": [
    {
      "anode_net": "+3V3",
      "cathode_net": "LED1_GND",
      "drive_polarity": "unknown",
      "evidence": "LED1阳极经R7接+3V3，阴极接地，未连接MCU GPIO",
      "gpio_net": "unknown",
      "gpio_pin": "unknown",
      "name": "LED1",
      "on_level": "unknown",
      "refdes": "LED1",
      "resistor_value": "1kΩ",
      "series_resistor": "R7"
    }
  ],
  "modules": [
    {
      "evidence": "U3为ESP8266芯片，通过TXD0/RXD0与外部UART通信",
      "interface": "UART",
      "name": "ESP8266 WiFi模块"
    }
  ],
  "open_questions": [
    "目标芯片为STM32F103C8T6但图中实际为ESP8266，请确认解析目标",
    "GPIO0经R5后的网络终点未在图中显示，无法确定是否连接MCU",
    "LED1未连接MCU GPIO，是否为预期设计",
    "ESP8266TX/ESP8266RX网络未显示连接到STM32的具体引脚",
    "GPIO2/4/5/16等多引脚悬空，是否需外部连接"
  ],
  "package": "SMD",
  "page_index": 2,
  "peripherals": [
    {
      "name": "UART0",
      "pins": [
        "TXD0",
        "RXD0"
      ],
      "type": "UART"
    },
    {
      "name": "SPI",
      "pins": [
        "SCLK",
        "MOSI",
        "MISO",
        "CS0"
      ],
      "type": "SPI"
    }
  ],
  "pins": [
    {
      "active_level": "low",
      "circuit_role": "RESET",
      "connected_to": "R1 1kΩ +3V3",
      "evidence": "RST经1kΩ电阻R1上拉到+3V3",
      "net": "ESP8266_RST",
      "pin": "RST",
      "signal": "ESP8266_RST"
    },
    {
      "active_level": "high",
      "circuit_role": "POWER",
      "connected_to": "R4 1kΩ +3V3",
      "evidence": "EN经1kΩ电阻R4上拉到+3V3",
      "net": "ESP8266_EN",
      "pin": "EN",
      "signal": "ESP8266_EN"
    },
    {
      "active_level": "low",
      "circuit_role": "BOOT",
      "connected_to": "R6 1kΩ GND",
      "evidence": "GPIO15经1kΩ电阻R6下拉到GND",
      "net": "GPIO15",
      "pin": "GPIO15",
      "signal": "GPIO15"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "R5 1kΩ 悬空/下载控制",
      "evidence": "GPIO0经1kΩ电阻R5连接至未标注网络",
      "net": "GPIO0",
      "pin": "GPIO0",
      "signal": "GPIO0"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO2未连接可见外部电路",
      "net": "GPIO2",
      "pin": "GPIO2",
      "signal": "GPIO2"
    },
    {
      "active_level": "high",
      "circuit_role": "UART",
      "connected_to": "U5 MBR0520 R2 5.6kΩ +3V3",
      "evidence": "TXD0经肖特基二极管U5和5.6kΩ上拉电阻R2输出",
      "net": "ESP8266TX",
      "pin": "TXD0",
      "signal": "TXD0"
    },
    {
      "active_level": "high",
      "circuit_role": "UART",
      "connected_to": "U4 MBR0520 R3 5.6kΩ +3V3",
      "evidence": "RXD0经肖特基二极管U4和5.6kΩ上拉电阻R3输入",
      "net": "ESP8266RX",
      "pin": "RXD0",
      "signal": "RXD0"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO5未连接可见外部电路",
      "net": "GPIO5",
      "pin": "GPIO5",
      "signal": "GPIO5"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO4未连接可见外部电路",
      "net": "GPIO4",
      "pin": "GPIO4",
      "signal": "GPIO4"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO16未连接可见外部电路",
      "net": "GPIO16",
      "pin": "GPIO16",
      "signal": "GPIO16"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO14未连接可见外部电路",
      "net": "GPIO14",
      "pin": "GPIO14",
      "signal": "GPIO14"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO12未连接可见外部电路",
      "net": "GPIO12",
      "pin": "GPIO12",
      "signal": "GPIO12"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO13未连接可见外部电路",
      "net": "GPIO13",
      "pin": "GPIO13",
      "signal": "GPIO13"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "悬空",
      "evidence": "SCLK未连接可见外部电路",
      "net": "SCLK",
      "pin": "SCLK",
      "signal": "SCLK"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "悬空",
      "evidence": "MOSI未连接可见外部电路",
      "net": "MOSI",
      "pin": "MOSI",
      "signal": "MOSI"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO10未连接可见外部电路",
      "net": "GPIO10",
      "pin": "GPIO10",
      "signal": "GPIO10"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "悬空",
      "evidence": "GPIO9未连接可见外部电路",
      "net": "GPIO9",
      "pin": "GPIO9",
      "signal": "GPIO9"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "悬空",
      "evidence": "MISO未连接可见外部电路",
      "net": "MISO",
      "pin": "MISO",
      "signal": "MISO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "悬空",
      "evidence": "CS0未连接可见外部电路",
      "net": "CS0",
      "pin": "CS0",
      "signal": "CS0"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/stm32_imu/output/analysis/schematic_pages/SCH_Schematic1_2026-05-18_262c8214_p2.png"
}
```

### 第 3 页

```json
{
  "chip": "STM32F103C8T6",
  "circuits": [
    {
      "active_level": "low",
      "connection": "OLEDRS网络经R16(7kΩ)接+3V3，C19(4.7μF)下地，接U8 pin 9 RES#",
      "evidence": "RC上电复位电路，R16上拉+C19下地，RES#低电平有效，但OLEDRS未标注连接MCU哪个GPIO",
      "gpio_pin": "unknown",
      "name": "OLED复位电路",
      "type": "reset"
    }
  ],
  "confidence": "medium",
  "led_circuits": [],
  "modules": [
    {
      "evidence": "U8为14脚OLED模块，型号N087-2832TSWYG02-H14，通过SCL/SDA与MCU通信，RES#由OLEDRS网络控制",
      "interface": "I2C",
      "name": "OLED显示屏N087-2832TSWYG02-H14"
    }
  ],
  "open_questions": [
    "OLEDRS网络未显示连接到MCU哪个GPIO引脚，无法确定OLED复位控制引脚",
    "P86和P87是否为MCU的PB6/PB7需要确认，图中仅标注P86/P87未明确对应STM32引脚号",
    "U8的VBAT(pin5)接+3V3而非电池，VREF(pin6)悬空是否影响显示",
    "I2C地址未在图中标注，需软件配置确认",
    "RES#引脚是否由MCU GPIO控制还是仅上电复位，图中无MCU连接证据"
  ],
  "package": "LQFP48",
  "page_index": 3,
  "peripherals": [
    {
      "name": "I2C1_OLED",
      "pins": [
        "PB6",
        "PB7"
      ],
      "type": "I2C"
    }
  ],
  "pins": [
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "U8 pin 10 SCL / R17 / P86",
      "evidence": "网络标号OLEDSCL连接U8的SCL引脚，同时通过R17(4.7kΩ)上拉到+3V3，并连接至P86",
      "net": "OLEDSCL",
      "pin": "PB6",
      "signal": "I2C1_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "U8 pin 11 SDA / R18 / P87",
      "evidence": "网络标号OLEDSDA连接U8的SDA引脚，同时通过R18(4.7kΩ)上拉到+3V3，并连接至P87",
      "net": "OLEDSDA",
      "pin": "PB7",
      "signal": "I2C1_SDA"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/stm32_imu/output/analysis/schematic_pages/SCH_Schematic1_2026-05-18_262c8214_p3.png"
}
```
