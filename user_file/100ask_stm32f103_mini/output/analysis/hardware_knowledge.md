# 硬件知识：100ask_stm32f103_mini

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
      "connection": "NRST经R1上拉3V3，K1按键或CH340G DTR经Q2拉低",
      "evidence": "K1手动复位，CH340G DTR自动下载复位",
      "gpio_pin": "NRST",
      "name": "硬件复位",
      "type": "reset"
    },
    {
      "active_level": "unknown",
      "connection": "BOOT0经R2接Q1漏极，Q1由CH340G RTS控制",
      "evidence": "Q1 AO3401 PMOS，RTS低时Q1导通BOOT0拉高",
      "gpio_pin": "BOOT0",
      "name": "BOOT0控制",
      "type": "boot"
    },
    {
      "active_level": "unknown",
      "connection": "BOOT1经R3(47K)上拉3V3",
      "evidence": "BOOT1默认高电平，兼作PB2功能",
      "gpio_pin": "BOOT1",
      "name": "BOOT1控制",
      "type": "boot"
    },
    {
      "active_level": "low",
      "connection": "PA0经R20(10K)上拉3V3，K2按下接GND",
      "evidence": "按键释放PA0高电平，按下低电平",
      "gpio_pin": "PA0",
      "name": "用户按键",
      "type": "key"
    },
    {
      "active_level": "unknown",
      "connection": "USB 5V经F1(0.5A)保险丝，U1 AMS1117-3.3稳压到3V3",
      "evidence": "MH1/MH2 USB接口，TVS保护，C3-C6滤波",
      "gpio_pin": "unknown",
      "name": "USB供电",
      "type": "power"
    },
    {
      "active_level": "unknown",
      "connection": "X1 8MHz晶振接OSC_IN/OUT，C12/C13(22pF)匹配",
      "evidence": "8MHz外部高速晶振，对应引脚5/6",
      "gpio_pin": "OSC_IN/OSC_OUT",
      "name": "高速晶振",
      "type": "clock"
    }
  ],
  "confidence": "high",
  "led_circuits": [
    {
      "anode_net": "3V3",
      "cathode_net": "LED",
      "drive_polarity": "active_low",
      "evidence": "3V3→D2→R22→PA1(LED)，PA1低电平点亮",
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
      "evidence": "D1直接接3V3和GND，无GPIO控制，非用户可控LED",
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
      "evidence": "U2 CH340G通过USART1_TX/RX连接MCU，实现USB转串口",
      "interface": "UART",
      "name": "CH340G USB转串口"
    },
    {
      "evidence": "U7 W25Q64通过SPI1连接MCU，CS经R15上拉",
      "interface": "SPI",
      "name": "W25Q64 FLASH"
    },
    {
      "evidence": "U6 AT24C02通过I2C1连接MCU，WP接地，A0-A2接地",
      "interface": "I2C",
      "name": "AT24C02 EEPROM"
    },
    {
      "evidence": "J1 HS0038输出经R14上拉、C10滤波后接PB1(IRDA)",
      "interface": "GPIO",
      "name": "HS0038红外接收"
    },
    {
      "evidence": "U4/U5模拟开关由P2控制，切换USB_DM/DP路径",
      "interface": "GPIO",
      "name": "SGM3157 USB切换开关"
    }
  ],
  "open_questions": [
    "PA15与PA4均标注SPI1_NSS，实际片选由哪个GPIO控制需确认",
    "BOOT0经Q1控制的具体电平逻辑需验证Q1导通条件",
    "PA11/PA12的USB功能与模拟开关SGM3157的切换逻辑需确认P2控制方式",
    "红外接收头HS0038输出到PB1是否使用TIM3_CH4输入捕获功能"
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
        "PA4",
        "PA5",
        "PA6",
        "PA7",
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
      "name": "TIM2_CH2",
      "pins": [
        "PA1"
      ],
      "type": "TIM"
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
      "type": "DEBUG"
    }
  ],
  "pins": [
    {
      "active_level": "low",
      "circuit_role": "KEY",
      "connected_to": "K2 User Key",
      "evidence": "K2按键经10K上拉电阻R20接3V3，按键按下接GND，PA0标注为KEY",
      "net": "KEY",
      "pin": "PA0",
      "signal": "WKUP"
    },
    {
      "active_level": "low",
      "circuit_role": "LED",
      "connected_to": "D2 User LED阴极",
      "evidence": "PA1标注LED，经D2、R22到GND，阳极接3V3",
      "net": "LED",
      "pin": "PA1",
      "signal": "LED"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U3 pin12/扩展接口P4 pin3",
      "evidence": "PA2标注USART2_TX，连接扩展接口P4",
      "net": "USART2_TX",
      "pin": "PA2",
      "signal": "USART2_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U3 pin13/扩展接口P4 pin4",
      "evidence": "PA3标注USART2_RX，连接扩展接口P4",
      "net": "USART2_RX",
      "pin": "PA3",
      "signal": "USART2_RX"
    },
    {
      "active_level": "low",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin1",
      "evidence": "PA4标注SPI1_NSS，经R15(10K)上拉接3V3，连接FLASH片选",
      "net": "SPI1_NSS",
      "pin": "PA4",
      "signal": "SPI1_NSS"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin6",
      "evidence": "PA5标注SPI1_SCK，连接FLASH时钟",
      "net": "SPI1_SCK",
      "pin": "PA5",
      "signal": "SPI1_SCK"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin2",
      "evidence": "PA6标注SPI1_MISO，连接FLASH数据输出",
      "net": "SPI1_MISO",
      "pin": "PA6",
      "signal": "SPI1_MISO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin5",
      "evidence": "PA7标注SPI1_MOSI，连接FLASH数据输入",
      "net": "SPI1_MOSI",
      "pin": "PA7",
      "signal": "SPI1_MOSI"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口P4 pin10",
      "evidence": "PA8连接扩展接口P4",
      "net": "PA8",
      "pin": "PA8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U2 CH340G pin3/扩展接口",
      "evidence": "PA9标注USART1_TX，连接USB转串口芯片CH340G",
      "net": "USART1_TX",
      "pin": "PA9",
      "signal": "USART1_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "U2 CH340G pin2",
      "evidence": "PA10标注USART1_RX，连接USB转串口芯片CH340G",
      "net": "USART1_RX",
      "pin": "PA10",
      "signal": "USART1_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "USB",
      "connected_to": "U4/U5模拟开关",
      "evidence": "PA11标注H_USB_DM，经模拟开关SGM3157连接USB接口",
      "net": "H_USB_DM",
      "pin": "PA11",
      "signal": "USB_DM"
    },
    {
      "active_level": "unknown",
      "circuit_role": "USB",
      "connected_to": "U4/U5模拟开关",
      "evidence": "PA12标注H_USB_DP，经模拟开关SGM3157连接USB接口",
      "net": "H_USB_DP",
      "pin": "PA12",
      "signal": "USB_DP"
    },
    {
      "active_level": "unknown",
      "circuit_role": "DEBUG",
      "connected_to": "P3 SWD接口",
      "evidence": "PA13标注SWDIO，连接SWD调试接口P3",
      "net": "T_SWDIO_IN",
      "pin": "PA13",
      "signal": "SWDIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "DEBUG",
      "connected_to": "P3 SWD接口",
      "evidence": "PA14标注SWCLK，连接SWD调试接口P3",
      "net": "SWCLK",
      "pin": "PA14",
      "signal": "SWCLK"
    },
    {
      "active_level": "low",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin1(经R15)",
      "evidence": "PA15标注SPI1_NSS，与PA4共用NSS功能需确认",
      "net": "SPI1_NSS",
      "pin": "PA15",
      "signal": "SPI1_NSS/JTDI"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PB0连接扩展接口",
      "net": "PB0",
      "pin": "PB0",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "TIM",
      "connected_to": "J1 HS0038 pin1",
      "evidence": "PB1标注TIM3_CH4和IRDA，连接红外接收头HS0038",
      "net": "IRDA",
      "pin": "PB1",
      "signal": "TIM3_CH4/IRDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin6",
      "evidence": "PB3标注SPI1_SCK",
      "net": "SPI1_SCK",
      "pin": "PB3",
      "signal": "SPI1_SCK/JTDO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin2",
      "evidence": "PB4标注SPI1_MISO",
      "net": "SPI1_MISO",
      "pin": "PB4",
      "signal": "SPI1_MISO/JTRST"
    },
    {
      "active_level": "unknown",
      "circuit_role": "SPI",
      "connected_to": "U7 W25Q64 pin5",
      "evidence": "PB5标注SPI1_MOSI",
      "net": "SPI1_MOSI",
      "pin": "PB5",
      "signal": "SPI1_MOSI"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "U6 AT24C02 pin6",
      "evidence": "PB6标注I2C1_SCL，连接EEPROM SCL",
      "net": "I2C1_SCL",
      "pin": "PB6",
      "signal": "I2C1_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "U6 AT24C02 pin5",
      "evidence": "PB7标注I2C1_SDA，连接EEPROM SDA",
      "net": "I2C1_SDA",
      "pin": "PB7",
      "signal": "I2C1_SDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PB8连接扩展接口",
      "net": "PB8",
      "pin": "PB8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口P4 pin13",
      "evidence": "PB9连接扩展接口",
      "net": "PB9",
      "pin": "PB9",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "扩展接口P4 pin7",
      "evidence": "PB10标注I2C2_SCL，连接扩展接口",
      "net": "I2C2_SCL",
      "pin": "PB10",
      "signal": "I2C2_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "扩展接口P4 pin9",
      "evidence": "PB11标注I2C2_SDA，连接扩展接口",
      "net": "I2C2_SDA",
      "pin": "PB11",
      "signal": "I2C2_SDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PB12连接扩展接口",
      "net": "PB12",
      "pin": "PB12",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PB13连接扩展接口",
      "net": "PB13",
      "pin": "PB13",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PB14连接扩展接口",
      "net": "PB14",
      "pin": "PB14",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PB15连接扩展接口",
      "net": "PB15",
      "pin": "PB15",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "扩展接口",
      "evidence": "PC13标注TAMPER，连接扩展接口",
      "net": "PC13",
      "pin": "PC13",
      "signal": "TAMPER"
    },
    {
      "active_level": "unknown",
      "circuit_role": "POWER",
      "connected_to": "X2 32.768kHz晶振",
      "evidence": "PC14标注OSC32_IN，连接低速外部晶振",
      "net": "OSC_IN",
      "pin": "PC14",
      "signal": "OSC32_IN"
    },
    {
      "active_level": "unknown",
      "circuit_role": "POWER",
      "connected_to": "X2 32.768kHz晶振",
      "evidence": "PC15标注OSC32_OUT，连接低速外部晶振",
      "net": "OSC_OUT",
      "pin": "PC15",
      "signal": "OSC32_OUT"
    },
    {
      "active_level": "low",
      "circuit_role": "RESET",
      "connected_to": "K1/R1/Q2",
      "evidence": "NRST经R1(10K)上拉接3V3，K1按键和CH340G DTR经Q2可拉低复位",
      "net": "RESET",
      "pin": "NRST",
      "signal": "RESET"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "R2/C2",
      "evidence": "BOOT0经R2(1K)接Q1漏极，Q1栅极由CH340G RTS控制，默认经R1(10K)上拉",
      "net": "BOOT0",
      "pin": "BOOT0",
      "signal": "BOOT0"
    },
    {
      "active_level": "unknown",
      "circuit_role": "BOOT",
      "connected_to": "R3(47K)上拉",
      "evidence": "BOOT1经R3(47K)上拉接3V3，兼作PB2",
      "net": "BOOT1",
      "pin": "BOOT1",
      "signal": "BOOT1"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/100ask_stm32f103_mini/output/analysis/schematic_pages/100ASK_STM32F103_MINI__1779193873_385492e3_p1.png"
}
```

### 第 2 页

```json
{
  "chip": "STM32F103C8T6",
  "circuits": [
    {
      "active_level": "unknown",
      "connection": "USART2_TX→ESP8266_RXD, USART2_RX→ESP8266_TXD交叉连接",
      "evidence": "P5.4接USART2_TX，P5.8接USART2_RX，模块TXD/RXD与MCU交叉连接",
      "gpio_pin": "PA2/PA3",
      "name": "ESP8266接口",
      "type": "wifi_module"
    },
    {
      "active_level": "unknown",
      "connection": "GPIO0→RST, GPIO2→EN",
      "evidence": "P5.3标注GPIO2接EN，P5.2标注GPIO0接RST，但GPIO0/GPIO2未明确连接到MCU哪个引脚",
      "gpio_pin": "unknown",
      "name": "ESP8266复位",
      "type": "reset_control"
    },
    {
      "active_level": "high",
      "connection": "3V3→P1.1/P3.2/P4.2/P5.5，5V0→P1.2/P2.1/P3.1/P4.1",
      "evidence": "多连接器引脚标注3V3和5V0电源",
      "gpio_pin": "N/A",
      "name": "3V3供电",
      "type": "power"
    }
  ],
  "confidence": "medium",
  "led_circuits": [],
  "modules": [
    {
      "evidence": "P5为ESP8266模块接口，TXD/RXD交叉连接到USART2_TX/RX，VCC接3V3，RST接GPIO0，EN接GPIO2",
      "interface": "UART",
      "name": "ESP8266"
    },
    {
      "evidence": "P2引出PA6/PA7/PA8/PB8/PB9，说明标注为GPIO接口，可外接GPIO模块或模拟SPI",
      "interface": "GPIO",
      "name": "P2_GPIO扩展"
    },
    {
      "evidence": "P3引出I2C2_SDA/I2C2_SCL及PC13，说明标注为I2C接口",
      "interface": "I2C",
      "name": "P3_I2C扩展"
    },
    {
      "evidence": "P4引出USART2_TX/USART2_RX，说明标注为UART接口",
      "interface": "UART",
      "name": "P4_UART扩展"
    }
  ],
  "open_questions": [
    "ESP8266的RST和EN控制信号(GPIO0/GPIO2)在图中未显示连接到MCU的具体哪个GPIO引脚，仅标注为GPIO0/GPIO2，是否由MCU控制或仅模块内部上拉不明确",
    "P1连接器标注为与100ASK_STM32F103_MINI开发板扩展接口连接，但图中未显示MCU芯片本体，所有引脚映射依赖右侧注释的↔标注，若注释有误则全部引脚对应关系错误",
    "图中所有GPIO引脚仅通过连接器引出，未显示具体外接模块或上下拉电阻，无法确定默认电平状态",
    "USART2_TX在P5.4处标注有交叉符号，是否表示实际连接关系需要确认",
    "未显示晶振、复位电路、BOOT引脚等MCU最小系统电路，本页仅为扩展板接口转接"
  ],
  "package": "LQFP48",
  "page_index": 2,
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
      "connected_to": "P1.3 / P4.3 / P5.4(经交叉连接)",
      "evidence": "P1引脚3标注USART2_TX，右侧注释USART2_TX↔PA2",
      "net": "USART2_TX",
      "pin": "PA2",
      "signal": "USART2_TX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "UART",
      "connected_to": "P1.5 / P4.5 / P5.8",
      "evidence": "P1引脚5标注USART2_RX，右侧注释USART2_RX↔PA3，P5.8标注USART2_RX",
      "net": "USART2_RX",
      "pin": "PA3",
      "signal": "USART2_RX"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "P1.7 / P3.6",
      "evidence": "P1引脚7标注I2C2_SCL，右侧注释I2C2_SCL↔PB10",
      "net": "I2C2_SCL",
      "pin": "PB10",
      "signal": "I2C2_SCL"
    },
    {
      "active_level": "unknown",
      "circuit_role": "I2C",
      "connected_to": "P1.9 / P3.4",
      "evidence": "P1引脚9标注I2C2_SDA，右侧注释I2C2_SDA↔PB11",
      "net": "I2C2_SDA",
      "pin": "PB11",
      "signal": "I2C2_SDA"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.4",
      "evidence": "P1引脚4标注PA4",
      "net": "PA4",
      "pin": "PA4",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.6 / P2.4",
      "evidence": "P1引脚6标注PA6，P2.4标注PA6",
      "net": "PA6",
      "pin": "PA6",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.8 / P2.5",
      "evidence": "P1引脚8标注PA7，P2.5标注PA7",
      "net": "PA7",
      "pin": "PA7",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.10 / P2.6",
      "evidence": "P1引脚10标注PA8，P2.6标注PA8",
      "net": "PA8",
      "pin": "PA8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.12 / P3.8",
      "evidence": "P1引脚12标注PC13，P3.8标注PC13",
      "net": "PC13",
      "pin": "PC13",
      "signal": "GPIO"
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
      "connected_to": "P1.11 / P2.7",
      "evidence": "P1引脚11标注PB8，P2.7标注PB8",
      "net": "PB8",
      "pin": "PB8",
      "signal": "GPIO"
    },
    {
      "active_level": "unknown",
      "circuit_role": "GPIO",
      "connected_to": "P1.13 / P2.8",
      "evidence": "P1引脚13标注PB9，P2.8标注PB9",
      "net": "PB9",
      "pin": "PB9",
      "signal": "GPIO"
    }
  ],
  "source_image": "/home/zhao/ai_code/embedded-agent-codex_2026.5.6/user_file/100ask_stm32f103_mini/output/analysis/schematic_pages/100ASK_STM32F103_MINI_f7aadc1a_p1.png"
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
    "evidence": "硬件拓扑规则：3V3 -> D2 -> R22 -> GPIO PA1，GPIO 低电平灌电流点亮。 原始证据：3V3→D2→R22→PA1(LED)，PA1低电平点亮",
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
