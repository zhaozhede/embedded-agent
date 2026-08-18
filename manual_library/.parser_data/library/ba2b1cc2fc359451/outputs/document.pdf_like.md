# SSD1780

<!-- page: 1 -->

SEMICONDUCTOR TECHNICAL DATA

This document contains information on a new product. Specifications and information herein are subject to change without notice.

http://www.solomon-systech.com SSD1306 Rev 1.0 P 1/59 Sep 2007

Copyright © 2007 Solomon Systech Limited

## Advance Information

### 128 x 64 Dot Matrix

OLED/PLED Segment/Common Driver with Controller

---

<!-- page: 2 -->

Sep 2007 P 2/59 Rev 1.0 SSD1306

CONTENTS
1
GENERAL DESCRIPTION（第 6 页）
2
FEATURES（第 6 页）
3
ORDERING INFORMATION（第 6 页）
4
BLOCK DIAGRAM（第 7 页）
5
DIE PAD FLOOR PLAN（第 8 页）
6
PIN ARRANGEMENT（第 11 页）
6.1
SSD1306TR1 PIN ASSIGNMENT（第 11 页）
7
PIN DESCRIPTION（第 13 页）
8
FUNCTIONAL BLOCK DESCRIPTIONS（第 15 页）
8.1
MCU INTERFACE SELECTION（第 15 页）
8.1.1
MCU Parallel 6800-series Interface（第 15 页）
8.1.2
MCU Parallel 8080-series Interface（第 16 页）
8.1.3
MCU Serial Interface (4-wire SPI)（第 17 页）
8.1.4
MCU Serial Interface (3-wire SPI)（第 18 页）
8.1.5
MCU I2C Interface（第 19 页）
8.2
COMMAND DECODER（第 22 页）
8.3
OSCILLATOR CIRCUIT AND DISPLAY TIME GENERATOR（第 22 页）
8.4
FR SYNCHRONIZATION（第 23 页）
8.5
RESET CIRCUIT（第 23 页）
8.6
SEGMENT DRIVERS / COMMON DRIVERS（第 24 页）
8.7
GRAPHIC DISPLAY DATA RAM (GDDRAM)（第 25 页）
8.8
SEG/COM DRIVING BLOCK（第 26 页）
8.9
POWER ON AND OFF SEQUENCE（第 27 页）
9
COMMAND TABLE（第 28 页）
9.1
DATA READ / WRITE（第 33 页）
10
COMMAND DESCRIPTIONS（第 34 页）
10.1
FUNDAMENTAL COMMAND（第 34 页）
10.1.1
Set Lower Column Start Address for Page Addressing Mode (00h~0Fh)（第 34 页）
10.1.2
Set Higher Column Start Address for Page Addressing Mode (10h~1Fh)（第 34 页）
10.1.3
Set Memory Addressing Mode (20h)（第 34 页）
10.1.4
Set Column Address (21h)（第 35 页）
10.1.5
Set Page Address (22h)（第 36 页）
10.1.6
Set Display Start Line (40h~7Fh)（第 36 页）
10.1.7
Set Contrast Control for BANK0 (81h)（第 36 页）
10.1.8
Set Segment Re-map (A0h/A1h)（第 36 页）
10.1.9
Entire Display ON (A4h/A5h)（第 37 页）
10.1.10
Set Normal/Inverse Display (A6h/A7h)（第 37 页）
10.1.11
Set Multiplex Ratio (A8h)（第 37 页）
10.1.12
Set Display ON/OFF (AEh/AFh)（第 37 页）
10.1.13
Set Page Start Address for Page Addressing Mode (B0h~B7h)（第 37 页）
10.1.14
Set COM Output Scan Direction (C0h/C8h)（第 37 页）
10.1.15
Set Display Offset (D3h)（第 37 页）
10.1.16
Set Display Clock Divide Ratio/ Oscillator Frequency (D5h)（第 40 页）
10.1.17
Set Pre-charge Period (D9h)（第 40 页）
10.1.18
Set COM Pins Hardware Configuration (DAh)（第 40 页）
10.1.19
Set VCOMH Deselect Level (DBh)（第 43 页）

---

<!-- page: 3 -->

P 3/59 Sep 2007

Solomon Systech

10.1.20
NOP (E3h)（第 43 页）
10.1.21
Status register Read（第 43 页）
10.2
GRAPHIC ACCELERATION COMMAND（第 44 页）
10.2.1
Horizontal Scroll Setup (26h/27h)（第 44 页）
10.2.2
Continuous Vertical and Horizontal Scroll Setup (29h/2Ah)（第 45 页）
10.2.3
Deactivate Scroll (2Eh)（第 46 页）
10.2.4
Activate Scroll (2Fh)（第 46 页）
10.2.5
Set Vertical Scroll Area(A3h)（第 46 页）
11
MAXIMUM RATINGS（第 47 页）
12
DC CHARACTERISTICS（第 48 页）
13
AC CHARACTERISTICS（第 49 页）
14
APPLICATION EXAMPLE（第 55 页）
15
PACKAGE INFORMATION（第 56 页）
15.1
SSD1306TR1 DETAIL DIMENSION（第 56 页）
15.2
SSD1306Z DIE TRAY INFORMATION（第 58 页）

---

<!-- page: 4 -->

Sep 2007 P 4/59 Rev 1.0 SSD1306

TABLES
TABLE 5-1 : SSD1306Z BUMP DIE PAD COORDINATES（第 10 页）
TABLE 6-1 : SSD1306TR1 PIN ASSIGNMENT TABLE（第 12 页）
TABLE 7-1 : MCU BUS INTERFACE PIN SELECTION（第 14 页）
TABLE 8-1 : MCU INTERFACE ASSIGNMENT UNDER DIFFERENT BUS INTERFACE MODE（第 15 页）
TABLE 8-2 : CONTROL PINS OF 6800 INTERFACE（第 15 页）
TABLE 8-3 : CONTROL PINS OF 8080 INTERFACE（第 17 页）
TABLE 8-4 : CONTROL PINS OF 4-WIRE SERIAL INTERFACE（第 17 页）
TABLE 8-5 : CONTROL PINS OF 3-WIRE SERIAL INTERFACE（第 18 页）
TABLE 9-1: COMMAND TABLE（第 28 页）
TABLE 9-2 : READ COMMAND TABLE（第 33 页）
TABLE 9-3 : ADDRESS INCREMENT TABLE (AUTOMATIC)（第 33 页）
TABLE 10-1 : EXAMPLE OF SET DISPLAY OFFSET AND DISPLAY START LINE WITH NO REMAP（第 38 页）
TABLE 10-2 :EXAMPLE OF SET DISPLAY OFFSET AND DISPLAY START LINE WITH REMAP（第 39 页）
TABLE 10-3 : COM PINS HARDWARE CONFIGURATION（第 40 页）
TABLE 11-1 : MAXIMUM RATINGS (VOLTAGE REFERENCED TO VSS)（第 47 页）
TABLE 12-1 : DC CHARACTERISTICS（第 48 页）
TABLE 13-1 : AC CHARACTERISTICS（第 49 页）
TABLE 13-2 : 6800-SERIES MCU PARALLEL INTERFACE TIMING CHARACTERISTICS（第 50 页）
TABLE 13-3 : 8080-SERIES MCU PARALLEL INTERFACE TIMING CHARACTERISTICS（第 51 页）
TABLE 13-4 : 4-WIRE SERIAL INTERFACE TIMING CHARACTERISTICS（第 52 页）
TABLE 13-5 : 3-WIRE SERIAL INTERFACE TIMING CHARACTERISTICS（第 53 页）
TABLE 13-6 :I2C INTERFACE TIMING CHARACTERISTICS（第 54 页）

---

<!-- page: 5 -->

P 5/59 Sep 2007

Solomon Systech

FIGURES
FIGURE 4-1 SSD1306 BLOCK DIAGRAM（第 7 页）
FIGURE 5-1 : SSD1306Z DIE DRAWING（第 8 页）
FIGURE 5-2 : SSD1306Z ALIGNMENT MARK DIMENSIONS（第 9 页）
FIGURE 6-1 : SSD1306TR1 PIN ASSIGNMENT（第 11 页）
FIGURE 7-1 PIN DESCRIPTION（第 13 页）
FIGURE 8-1 : DATA READ BACK PROCEDURE - INSERTION OF DUMMY READ（第 16 页）
FIGURE 8-2 : EXAMPLE OF WRITE PROCEDURE IN 8080 PARALLEL INTERFACE MODE（第 16 页）
FIGURE 8-3 : EXAMPLE OF READ PROCEDURE IN 8080 PARALLEL INTERFACE MODE（第 16 页）
FIGURE 8-4 : DISPLAY DATA READ BACK PROCEDURE - INSERTION OF DUMMY READ（第 17 页）
FIGURE 8-5 : WRITE PROCEDURE IN 4-WIRE SERIAL INTERFACE MODE（第 18 页）
FIGURE 8-6 : WRITE PROCEDURE IN 3-WIRE SERIAL INTERFACE MODE（第 18 页）
FIGURE 8-7 : I2C-BUS DATA FORMAT（第 20 页）
FIGURE 8-8 : DEFINITION OF THE START AND STOP CONDITION（第 21 页）
FIGURE 8-9 : DEFINITION OF THE ACKNOWLEDGEMENT CONDITION（第 21 页）
FIGURE 8-10 : DEFINITION OF THE DATA TRANSFER CONDITION（第 21 页）
FIGURE 8-11 : OSCILLATOR CIRCUIT AND DISPLAY TIME GENERATOR（第 22 页）
FIGURE 8-12 : SEGMENT OUTPUT WAVEFORM IN THREE PHASES（第 24 页）
FIGURE 8-13 : GDDRAM PAGES STRUCTURE OF SSD1306（第 25 页）
FIGURE 8-14 : ENLARGEMENT OF GDDRAM (NO ROW RE-MAPPING AND COLUMN-REMAPPING)（第 25 页）
FIGURE 8-15 : IREF CURRENT SETTING BY RESISTOR VALUE（第 26 页）
FIGURE 8-16 : THE POWER ON SEQUENCE（第 27 页）
FIGURE 8-17 : THE POWER OFF SEQUENCE（第 27 页）
FIGURE 10-1 : ADDRESS POINTER MOVEMENT OF PAGE ADDRESSING MODE（第 34 页）
FIGURE 10-2 : EXAMPLE OF GDDRAM ACCESS POINTER SETTING IN PAGE ADDRESSING MODE (NO ROW AND COLUMN-
REMAPPING)（第 34 页）
FIGURE 10-3 : ADDRESS POINTER MOVEMENT OF HORIZONTAL ADDRESSING MODE（第 35 页）
FIGURE 10-4 : ADDRESS POINTER MOVEMENT OF VERTICAL ADDRESSING MODE（第 35 页）
FIGURE 10-5 : EXAMPLE OF COLUMN AND ROW ADDRESS POINTER MOVEMENT（第 36 页）
FIGURE 10-6 :TRANSITION BETWEEN DIFFERENT MODES（第 37 页）
FIGURE 10-7 : HORIZONTAL SCROLL EXAMPLE: SCROLL RIGHT BY 1 COLUMN（第 44 页）
FIGURE 10-8 : HORIZONTAL SCROLL EXAMPLE: SCROLL LEFT BY 1 COLUMN（第 44 页）
FIGURE 10-9 : HORIZONTAL SCROLLING SETUP EXAMPLE（第 44 页）
FIGURE 10-10 : CONTINUOUS VERTICAL AND HORIZONTAL SCROLLING SETUP EXAMPLE（第 45 页）
FIGURE 13-1 : 6800-SERIES MCU PARALLEL INTERFACE CHARACTERISTICS（第 50 页）
FIGURE 13-2 : 8080-SERIES PARALLEL INTERFACE CHARACTERISTICS（第 51 页）
FIGURE 13-3 : 4-WIRE SERIAL INTERFACE CHARACTERISTICS（第 52 页）
FIGURE 13-4 : 3-WIRE SERIAL INTERFACE CHARACTERISTICS（第 53 页）
FIGURE 13-5 : I2C INTERFACE TIMING CHARACTERISTICS（第 54 页）
FIGURE 14-1 : APPLICATION EXAMPLE OF SSD1306Z（第 55 页）
FIGURE 15-1 SSD1306TR1 DETAIL DIMENSION（第 56 页）
FIGURE 15-2 : SSD1306Z DIE TRAY INFORMATION（第 58 页）

![FIGURE 4-1 SSD1306 BLOCK DIAGRAM ..........................................................](../figures/images/ba2b1cc2fc359451_figure_005_001.png)

**FIGURE 4-1 SSD1306 BLOCK DIAGRAM ..........................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 5-1 : SSD1306Z DIE DRAWING .........................................................](../figures/images/ba2b1cc2fc359451_figure_005_002.png)

**FIGURE 5-1 : SSD1306Z DIE DRAWING .........................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 5-2 : SSD1306Z ALIGNMENT MARK DIMENSIONS ...........................................](../figures/images/ba2b1cc2fc359451_figure_005_003.png)

**FIGURE 5-2 : SSD1306Z ALIGNMENT MARK DIMENSIONS ...........................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 6-1 : SSD1306TR1 PIN ASSIGNMENT ....................................................](../figures/images/ba2b1cc2fc359451_figure_005_004.png)

**FIGURE 6-1 : SSD1306TR1 PIN ASSIGNMENT ....................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 7-1 PIN DESCRIPTION.................................................................](../figures/images/ba2b1cc2fc359451_figure_005_005.png)

**FIGURE 7-1 PIN DESCRIPTION.................................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-1 : DATA READ BACK PROCEDURE - INSERTION OF DUMMY READ............................](../figures/images/ba2b1cc2fc359451_figure_005_006.png)

**FIGURE 8-1 : DATA READ BACK PROCEDURE - INSERTION OF DUMMY READ............................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-2 : EXAMPLE OF WRITE PROCEDURE IN 8080 PARALLEL INTERFACE MODE....................](../figures/images/ba2b1cc2fc359451_figure_005_007.png)

**FIGURE 8-2 : EXAMPLE OF WRITE PROCEDURE IN 8080 PARALLEL INTERFACE MODE....................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-3 : EXAMPLE OF READ PROCEDURE IN 8080 PARALLEL INTERFACE MODE ....................](../figures/images/ba2b1cc2fc359451_figure_005_008.png)

**FIGURE 8-3 : EXAMPLE OF READ PROCEDURE IN 8080 PARALLEL INTERFACE MODE ....................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-4 : DISPLAY DATA READ BACK PROCEDURE - INSERTION OF DUMMY READ....................](../figures/images/ba2b1cc2fc359451_figure_005_009.png)

**FIGURE 8-4 : DISPLAY DATA READ BACK PROCEDURE - INSERTION OF DUMMY READ....................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-5 : WRITE PROCEDURE IN 4-WIRE SERIAL INTERFACE MODE...............................](../figures/images/ba2b1cc2fc359451_figure_005_010.png)

**FIGURE 8-5 : WRITE PROCEDURE IN 4-WIRE SERIAL INTERFACE MODE...............................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-6 : WRITE PROCEDURE IN 3-WIRE SERIAL INTERFACE MODE...............................](../figures/images/ba2b1cc2fc359451_figure_005_011.png)

**FIGURE 8-6 : WRITE PROCEDURE IN 3-WIRE SERIAL INTERFACE MODE...............................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-7 : I2C-BUS DATA FORMAT...........................................................](../figures/images/ba2b1cc2fc359451_figure_005_012.png)

**FIGURE 8-7 : I2C-BUS DATA FORMAT...........................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-8 : DEFINITION OF THE START AND STOP CONDITION ...................................](../figures/images/ba2b1cc2fc359451_figure_005_013.png)

**FIGURE 8-8 : DEFINITION OF THE START AND STOP CONDITION ...................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-9 : DEFINITION OF THE ACKNOWLEDGEMENT CONDITION ..................................](../figures/images/ba2b1cc2fc359451_figure_005_014.png)

**FIGURE 8-9 : DEFINITION OF THE ACKNOWLEDGEMENT CONDITION ..................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-10 : DEFINITION OF THE DATA TRANSFER CONDITION.....................................](../figures/images/ba2b1cc2fc359451_figure_005_015.png)

**FIGURE 8-10 : DEFINITION OF THE DATA TRANSFER CONDITION.....................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-11 : OSCILLATOR CIRCUIT AND DISPLAY TIME GENERATOR.................................](../figures/images/ba2b1cc2fc359451_figure_005_016.png)

**FIGURE 8-11 : OSCILLATOR CIRCUIT AND DISPLAY TIME GENERATOR.................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-12 : SEGMENT OUTPUT WAVEFORM IN THREE PHASES ......................................](../figures/images/ba2b1cc2fc359451_figure_005_017.png)

**FIGURE 8-12 : SEGMENT OUTPUT WAVEFORM IN THREE PHASES ......................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-13 : GDDRAM PAGES STRUCTURE OF SSD1306.............................................](../figures/images/ba2b1cc2fc359451_figure_005_018.png)

**FIGURE 8-13 : GDDRAM PAGES STRUCTURE OF SSD1306.............................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-14 : ENLARGEMENT OF GDDRAM (NO ROW RE-MAPPING AND COLUMN-REMAPPING)................](../figures/images/ba2b1cc2fc359451_figure_005_019.png)

**FIGURE 8-14 : ENLARGEMENT OF GDDRAM (NO ROW RE-MAPPING AND COLUMN-REMAPPING)................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-15 : IREF  CURRENT SETTING BY RESISTOR VALUE ......................................](../figures/images/ba2b1cc2fc359451_figure_005_020.png)

**FIGURE 8-15 : IREF  CURRENT SETTING BY RESISTOR VALUE ......................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-16 : THE POWER ON SEQUENCE.........................................................](../figures/images/ba2b1cc2fc359451_figure_005_021.png)

**FIGURE 8-16 : THE POWER ON SEQUENCE.........................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 8-17 : THE POWER OFF SEQUENCE........................................................](../figures/images/ba2b1cc2fc359451_figure_005_022.png)

**FIGURE 8-17 : THE POWER OFF SEQUENCE........................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-1 : ADDRESS POINTER MOVEMENT OF PAGE ADDRESSING MODE .............................](../figures/images/ba2b1cc2fc359451_figure_005_023.png)

**FIGURE 10-1 : ADDRESS POINTER MOVEMENT OF PAGE ADDRESSING MODE .............................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-2 : EXAMPLE OF GDDRAM ACCESS POINTER SETTING IN PAGE ADDRESSING MODE (NO ROW AND C](../figures/images/ba2b1cc2fc359451_figure_005_024.png)

**FIGURE 10-2 : EXAMPLE OF GDDRAM ACCESS POINTER SETTING IN PAGE ADDRESSING MODE (NO ROW AND C**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-3 : ADDRESS POINTER MOVEMENT OF HORIZONTAL ADDRESSING MODE .......................](../figures/images/ba2b1cc2fc359451_figure_005_025.png)

**FIGURE 10-3 : ADDRESS POINTER MOVEMENT OF HORIZONTAL ADDRESSING MODE .......................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-4 : ADDRESS POINTER MOVEMENT OF VERTICAL ADDRESSING MODE..........................](../figures/images/ba2b1cc2fc359451_figure_005_026.png)

**FIGURE 10-4 : ADDRESS POINTER MOVEMENT OF VERTICAL ADDRESSING MODE..........................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-5 : EXAMPLE OF COLUMN AND ROW ADDRESS POINTER MOVEMENT ...........................](../figures/images/ba2b1cc2fc359451_figure_005_027.png)

**FIGURE 10-5 : EXAMPLE OF COLUMN AND ROW ADDRESS POINTER MOVEMENT ...........................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-6 :TRANSITION BETWEEN DIFFERENT MODES.............................................](../figures/images/ba2b1cc2fc359451_figure_005_028.png)

**FIGURE 10-6 :TRANSITION BETWEEN DIFFERENT MODES.............................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-7 : HORIZONTAL SCROLL EXAMPLE: SCROLL RIGHT BY 1 COLUMN...........................](../figures/images/ba2b1cc2fc359451_figure_005_029.png)

**FIGURE 10-7 : HORIZONTAL SCROLL EXAMPLE: SCROLL RIGHT BY 1 COLUMN...........................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-8 : HORIZONTAL SCROLL EXAMPLE: SCROLL LEFT BY 1 COLUMN ...........................](../figures/images/ba2b1cc2fc359451_figure_005_030.png)

**FIGURE 10-8 : HORIZONTAL SCROLL EXAMPLE: SCROLL LEFT BY 1 COLUMN ...........................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-9 : HORIZONTAL SCROLLING SETUP EXAMPLE............................................](../figures/images/ba2b1cc2fc359451_figure_005_031.png)

**FIGURE 10-9 : HORIZONTAL SCROLLING SETUP EXAMPLE............................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 10-10 : CONTINUOUS VERTICAL AND HORIZONTAL SCROLLING SETUP EXAMPLE....................](../figures/images/ba2b1cc2fc359451_figure_005_032.png)

**FIGURE 10-10 : CONTINUOUS VERTICAL AND HORIZONTAL SCROLLING SETUP EXAMPLE....................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 13-1 : 6800-SERIES MCU PARALLEL INTERFACE CHARACTERISTICS............................](../figures/images/ba2b1cc2fc359451_figure_005_033.png)

**FIGURE 13-1 : 6800-SERIES MCU PARALLEL INTERFACE CHARACTERISTICS............................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 13-2 : 8080-SERIES PARALLEL INTERFACE CHARACTERISTICS................................](../figures/images/ba2b1cc2fc359451_figure_005_034.png)

**FIGURE 13-2 : 8080-SERIES PARALLEL INTERFACE CHARACTERISTICS................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 13-3 : 4-WIRE SERIAL INTERFACE CHARACTERISTICS.......................................](../figures/images/ba2b1cc2fc359451_figure_005_035.png)

**FIGURE 13-3 : 4-WIRE SERIAL INTERFACE CHARACTERISTICS.......................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 13-4 : 3-WIRE SERIAL INTERFACE CHARACTERISTICS.......................................](../figures/images/ba2b1cc2fc359451_figure_005_036.png)

**FIGURE 13-4 : 3-WIRE SERIAL INTERFACE CHARACTERISTICS.......................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 13-5 : I2C INTERFACE TIMING CHARACTERISTICS..........................................](../figures/images/ba2b1cc2fc359451_figure_005_037.png)

**FIGURE 13-5 : I2C INTERFACE TIMING CHARACTERISTICS..........................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 14-1 : APPLICATION EXAMPLE OF SSD1306Z ..............................................](../figures/images/ba2b1cc2fc359451_figure_005_038.png)

**FIGURE 14-1 : APPLICATION EXAMPLE OF SSD1306Z ..............................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 15-1 SSD1306TR1 DETAIL DIMENSION.....................................................](../figures/images/ba2b1cc2fc359451_figure_005_039.png)

**FIGURE 15-1 SSD1306TR1 DETAIL DIMENSION.....................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

![FIGURE 15-2 : SSD1306Z DIE TRAY INFORMATION ................................................](../figures/images/ba2b1cc2fc359451_figure_005_040.png)

**FIGURE 15-2 : SSD1306Z DIE TRAY INFORMATION ................................................**

> 图像语义解析：
> 
> 该图像为SSD1306 OLED控制器技术手册的图目录页（Figures List），列出了文档中所有插图的编号、标题及对应页码。内容涵盖：芯片架构框图（Figure 4-1）、裸片尺寸与对准标记（Figure 5-1/5-2）、SSD1306TR1引脚分配（Figure 6-1）、引脚功能描述（Figure 7-1）、各类接口时序与操作过程（Figure 8-1至8-17，包括8080并行接口、4线/3线串行接口、I²C总线数据格式、起始/停止条件、应答条件、数据传输条件、振荡器电路、段输出波形、GDDRAM页结构、IREF电流设置、上电/下电时序）、地址指针操作与滚动显示示例（Figure 10-1至10-10，包括页寻址模式、水平/垂直寻址模式、滚动设置）、不同接口电气特性（Figure 13-1至13-5，包括6800/8080并行、4线/3线串行、I²C接口时序）、应用示例（Figure 14-1）以及封装尺寸与载盘信息（Figure 15-1/15-2）。该目录反映了SSD1306作为OLED/PLED点阵显示控制器的完整技术文档结构，支持多种MCU接口和灵活的显示寻址方式。
> - 文档版本：Rev 1.0
> - 页码：P 5/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech
> - 芯片型号：SSD1306

---

<!-- page: 6 -->

## 3 ORDERING INFORMATION

Sep 2007 P 6/59 Rev 1.0 SSD1306

#### 1

GENERAL DESCRIPTION SSD1306 is a single-chip CMOS OLED/PLED driver with controller for organic / polymer light emitting diode dot-matrix graphic display system. It consists of 128 segments and 64commons. This IC is designed for Common Cathode type OLED panel.

The SSD1306 embeds with contrast control, display RAM and oscillator, which reduces the number of external components and power consumption. It has 256-step brightness control. Data/Commands are sent from general MCU through the hardware selectable 6800/8000 series compatible Parallel Interface, I2C interface or Serial Peripheral Interface. It is suitable for many compact portable applications, such as mobile phone sub-display, MP3 player and calculator, etc.

#### 2

FEATURES • Resolution: 128 x 64 dot matrix panel • Power supply

• For matrix display o OLED driving output voltage, 15V maximum o Segment maximum source current: 100uA o Common maximum sink current: 15mA o 256 step contrast brightness current control • Embedded 128 x 64 bit SRAM display buffer • Pin selectable MCU Interfaces: o 8-bit 6800/8080-series parallel interface o 3 /4 wire Serial Peripheral Interface o I2C Interface • Screen saving continuous scrolling function in both horizontal and vertical direction • RAM write synchronization signal • Programmable Frame Rate and Multiplexing Ratio • Row Re-mapping and Column Re-mapping • On-Chip Oscillator • Chip layout for COG & COF • Wide range of operating temperature: -40°C to 85°C

#### 3

ORDERING INFORMATION Table 3-1: Ordering Information Ordering Part Number SEG COM Package Form Reference Remark SSD1306Z 128 64 COG 8 o Min SEG pad pitch : 47um o Min COM pad pitch : 40um o Die thickness: 300 +/- 25um SSD1306TR1 104 48 TAB 11, 56 o 35mm film, 4 sprocket hole, Folding TAB o 8-bit 80 / 8-bit 68 / SPI / I2C interface o SEG, COM lead pitch 0.1mm x 0.997 =0.0997mm o Die thickness: 457 +/- 25um

| o VDD = 1.65V to 3.3V | for IC logic |
| --- | --- |
| o VCC = 7V to 15V | for Panel driving |

---

<!-- page: 7 -->

## 4 BLOCK DIAGRAM

P 7/59 Sep 2007

Solomon Systech

#### 4

BLOCK DIAGRAM

Figure 4-1 SSD1306 Block Diagram

Common Driver Oscillator Graphic Display Data RAM (GDDRAM) MCU Interface Command Decoder RES# CS# D/C# E (RD#) R/W#(WR#) BS2 BS1 BS0 D7 D6 D5 D4 D3 D2 D1 D0 Current Control Voltage Control VDD SEG0 SEG1 | | SEG126 SEG127 CL CLS COM1 COM3 | | COM61 COM63 COM62 COM60 | | COM2 COM0 Display Controller TE VSS VLSS Common Driver Segment Driver VCC VCOMH IREF

![Figure 4-1 SSD1306 Block Diagram](../figures/images/ba2b1cc2fc359451_figure_007_001.png)

**Figure 4-1 SSD1306 Block Diagram**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动芯片的功能框图，展示了芯片内部各功能模块及其连接关系。左侧为与外部微控制器(MCU)的接口，包括控制信号（RES#复位、CS#片选、D/C#数据/命令选择、读写控制）、总线模式选择信号（BS0-BS2）以及8位双向数据总线（D0-D7）。MCU接口将命令送入命令解码器，将显示数据写入GDDRAM（图形显示数据RAM）。显示控制器从GDDRAM读取数据，并控制公共驱动器（Common Driver）和段驱动器（Segment Driver）输出COM和SEG信号驱动OLED面板。芯片内部还包含振荡器提供时钟、电流/电压控制模块管理驱动电源。右侧输出分为两组COM信号（偶数COM0/COM2/.../COM62和奇数COM1/COM3/.../COM63）以及SEG信号（SEG0-SEG127）。底部有外部参考电压V_COMH和参考电流I_REF输入，以及时钟输入CL/CLS和测试使能TE引脚。
> - 数据总线宽度：8位 (D0-D7)
> - COM信号数量：64 (COM0-COM63)
> - SEG信号数量：128 (SEG0-SEG127)
> - 总线选择引脚：BS0, BS1, BS2
> - 电源引脚：V_DD, V_CC, V_SS, V_LSS

---

<!-- page: 8 -->

## 5 DIE PAD FLOOR PLAN

Sep 2007 P 8/59 Rev 1.0 SSD1306

#### 5

DIE PAD FLOOR PLAN Figure 5-1 : SSD1306Z Die Drawing

Pad 1 SSD1306Z Die size
6.76mm x 0.86mm Die thickness 300 +/- 25um Min I/O pad pitch 60um Min SEG pad pitch 47um Min COM pad pitch 40um Bump height Nominal 15um

Bump size

Pad 1, 106, 124, 256 80um x 50um Pad 2-18, 89-105, 107-123, 257-273 25ium x 80um Pad 19-88 40um x 89um Pad 125-255 31um x 59um Pad 274-281 (TR pads) 30um x 50um

Alignment mark Position Size
+ shape
(-2973, 0) 75um x 75um
+ shape
(2973, 0) 75um x 75um Circle (2466.665, 7.575) R37.5um, inner 18um SSL Logo (-2862.35, 144.82) - (For details dimension please see p.9 ) Pad 1,2,3,…->281 Gold Bumps face up X Y

![Figure 5-1 : SSD1306Z Die Drawing](../figures/images/ba2b1cc2fc359451_figure_008_001.png)

**Figure 5-1 : SSD1306Z Die Drawing**

---

<!-- page: 9 -->

## 5 DIE PAD FLOOR PLAN

P 9/59 Sep 2007

Solomon Systech

Figure 5-2 : SSD1306Z alignment mark dimensions

T shape

+ shape

Circle

*All units are in um

![Figure 5-2 : SSD1306Z alignment mark dimensions](../figures/images/ba2b1cc2fc359451_figure_009_001.png)

**Figure 5-2 : SSD1306Z alignment mark dimensions**

---

<!-- page: 10 -->

## 5 DIE PAD FLOOR PLAN

Sep 2007 P 10/59 Rev 1.0 SSD1306

##### Table 5-1 : SSD1306Z Bump Die Pad Coordinates

Pad no. Pad Name X-pos Y-pos Pad no. Pad Name X-pos Y-pos Pad no. Pad Name X-pos Y-pos Pad no. Pad Name X-pos Y-pos 1 NC -3315 -377.5 81 VCOMH
1875.585 -352.83 161 SEG35 1364.5 356 241 SEG114 -2398.5 356 2 VSS -3084.77 -362.5 82 VCC
1967.185 -352.83 162 SEG36 1317.5 356 242 SEG115 -2445.5 356 3 COM49 -3044.77 -362.5 83 VCC
2027.185 -352.83 163 SEG37 1270.5 356 243 SEG116 -2492.5 356 4 COM50 -3004.77 -362.5 84 VLSS
2109.185 -352.83 164 SEG38 1223.5 356 244 SEG117 -2539.5 356 5 COM51 -2964.77 -362.5 85 VLSS
2169.185 -352.83 165 SEG39 1176.5 356 245 SEG118 -2586.5 356 6 COM52 -2924.77 -362.5 86 VLSS
2254.185 -352.83 166 SEG40 1129.5 356 246 SEG119 -2633.5 356 7 COM53 -2884.77 -362.5 87 NC
2314.185 -352.83 167 SEG41 1082.5 356 247 SEG120 -2680.5 356 8 COM54 -2844.77 -362.5 88 NC
2374.185 -352.83 168 SEG42 1035.5 356 248 SEG121 -2727.5 356 9 COM55 -2804.77 -362.5 89 VSS
2444.77 -362.5 169 SEG43 988.5 356 249 SEG122 -2774.5 356 10 COM56 -2764.77 -362.5 90 COM31
2484.77 -362.5 170 SEG44 941.5 356 250 SEG123 -2821.5 356 11 COM57 -2724.77 -362.5 91 COM30
2524.77 -362.5 171 SEG45 894.5 356 251 SEG124 -2868.5 356 12 COM58 -2684.77 -362.5 92 COM29
2564.77 -362.5 172 SEG46 847.5 356 252 SEG125 -2915.5 356 13 COM59 -2644.77 -362.5 93 COM28
2604.77 -362.5 173 SEG47 800.5 356 253 SEG126 -2962.5 356 14 COM60 -2604.77 -362.5 94 COM27
2644.77 -362.5 174 SEG48 753.5 356 254 SEG127 -3009.5 356 15 COM61 -2564.77 -362.5 95 COM26
2684.77 -362.5 175 SEG49 706.5 356 255 NC -3056.5 356 16 COM62 -2524.77 -362.5 96 COM25
2724.77 -362.5 176 SEG50 659.5 356 256 NC -3315 367.5 17 COM63 -2484.77 -362.5 97 COM24
2764.77 -362.5 177 SEG51 612.5 356 257 COM32 -3315 315 18 VCOMH -2444.77 -362.5 98 COM23
2804.77 -362.5 178 SEG52 565.5 356 258 COM33 -3315 275 19 NC -2334.965 -352.83 99 COM22
2844.77 -362.5 179 SEG53 518.5 356 259 COM34 -3315 235 20 C2P -2278.265 -352.83 100 COM21
2884.77 -362.5 180 SEG54 471.5 356 260 COM35 -3315 195 21 C2P -2218.265 -352.83 101 COM20
2924.77 -362.5 181 SEG55 424.5 356 261 COM36 -3315 155 22 C2N -2136.715 -352.83 102 COM19
2964.77 -362.5 182 SEG56 377.5 356 262 COM37 -3315 115 23 C2N -2055.465 -352.83 103 COM18
3004.77 -362.5 183 SEG57 330.5 356 263 COM38 -3315 75 24 C1P -1995.465 -352.83 104 COM17
3044.77 -362.5 184 SEG58 283.5 356 264 COM39 -3315 35 25 C1P -1904.115 -352.83 105 VSS
3084.77 -362.5 185 SEG59 236.5 356 265 COM40 -3315 -5 26 C1N -1844.115 -352.83 106 NC 3315 -377.5 186 SEG60 189.5 356 266 COM41 -3315 -45 27 C1N -1762.865 -352.83 107 COM16 3315 -325 187 SEG61 142.5 356 267 COM42 -3315 -85 28 VBAT -1679.31 -352.83 108 COM15 3315 -285 188 SEG62 95.5 356 268 COM43 -3315 -125 29 VBAT -1619.31 -352.83 109 COM14 3315 -245 189 SEG63 48.5 356 269 COM44 -3315 -165 30 VBREF -1537.51 -352.83 110 COM13 3315 -205 190 SEG64 1.5 356 270 COM45 -3315 -205 31 BGGND -1477.51 -352.83 111 COM12 3315 -165 191 SEG65 -45.5 356 271 COM46 -3315 -245 32 VCC -1416.01 -352.83 112 COM11 3315 -125 192 SEG66 -92.5 356 272 COM47 -3315 -285 33 VCC -1356.01 -352.83 113 COM10 3315 -85 193 SEG67 -139.5 356 273 COM48 -3315 -325 34 VCOMH -1266.955 -352.83 114 COM9 3315 -45 194 SEG68 -186.5 356 35 VCOMH -1206.955 -352.83 115 COM8 3315 -5 195 SEG69 -233.5 356 Pad no. Pad Name X-pos Y-pos 36 VLSS -1125.155 -352.83 116 COM7 3315 35 196 SEG70 -280.5 356 Pin# Pin name X-dir Y-dir 37 VLSS -1043.355 -352.83 117 COM6 3315 75 197 SEG71 -327.5 356 274 TR0
2757.05 114.8 38 VLSS -983.355 -352.83 118 COM5 3315 115 198 SEG72 -374.5 356 275 TR1
2697.05 114.8 39 VSS -920 -352.83 119 COM4 3315 155 199 SEG73 -421.5 356 276 TR2
2637.05 114.8 40 VSS -856 -352.83 120 COM3 3315 195 200 SEG74 -468.5 356 277 TR3
2577.05 114.8 41 VSS -796 -352.83 121 COM2 3315 235 201 SEG75 -515.5 356 278 VSS
2517.05 114.8 42 VDD -732.645 -352.83 122 COM1 3315 275 202 SEG76 -562.5 356 279 TR4
2457.05 114.8 43 VDD -672.645 -352.83 123 COM0 3315 315 203 SEG77 -609.5 356 280 TR5
2397.05 114.8 44 BS0 -595.655 -352.83 124 NC 3315 367.5 204 SEG78 -656.5 356 281 TR6
2337.05 114.8 45 VSS -531.955 -352.83 125 NC 3055.5 356 205 SEG79 -703.5 356 46 BS1 -467.655 -352.83 126 SEG0 3009.5 356 206 SEG80 -750.5 356 47 VDD -403.155 -352.83 127 SEG1 2962.5 356 207 SEG81 -797.5 356 48 VDD -342.555 -352.83 128 SEG2 2915.5 356 208 SEG82 -844.5 356 49 BS2 -279.705 -352.83 129 SEG3 2868.5 356 209 SEG83 -891.5 356 50 VSS -215.705 -352.83 130 SEG4 2821.5 356 210 NC -940 356 51 FR -151.955 -352.83 131 SEG5 2774.5 356 211 SEG84 -988.5 356 52 CL -89.815 -352.83 132 SEG6 2727.5 356 212 SEG85 -1035.5 356 53 VSS -25.665 -352.83 133 SEG7 2680.5 356 213 SEG86 -1082.5 356 54 CS#
38.635 -352.83 134 SEG8 2633.5 356 214 SEG87 -1129.5 356 55 RES#
109.835 -352.83 135 SEG9 2586.5 356 215 SEG88 -1176.5 356 56 D/C#
182.425 -352.83 136 SEG10 2539.5 356 216 SEG89 -1223.5 356 57 VSS
246.125 -352.83 137 SEG11 2492.5 356 217 SEG90 -1270.5 356 58 R/W#
310.425 -352.83 138 SEG12 2445.5 356 218 SEG91 -1317.5 356 59 E
373.125 -352.83 139 SEG13 2398.5 356 219 SEG92 -1364.5 356 60 VDD
457.175 -352.83 140 SEG14 2351.5 356 220 SEG93 -1411.5 356 61 VDD
517.175 -352.83 141 SEG15 2304.5 356 221 SEG94 -1458.5 356 62 D0
609.275 -352.83 142 SEG16 2257.5 356 222 SEG95 -1505.5 356 63 D1
692.475 -352.83 143 SEG17 2210.5 356 223 SEG96 -1552.5 356 64 D2
765.675 -352.83 144 SEG18 2163.5 356 224 SEG97 -1599.5 356 65 D3
828.875 -352.83 145 SEG19 2116.5 356 225 SEG98 -1646.5 356 66 VSS
890.325 -352.83 146 SEG20 2069.5 356 226 SEG99 -1693.5 356 67 D4
951.275 -352.83 147 SEG21 2022.5 356 227 SEG100 -1740.5 356 68 D5
1013.315 -352.83 148 SEG22 1975.5 356 228 SEG101 -1787.5 356 69 D6
1075.355 -352.83 149 SEG23 1928.5 356 229 SEG102 -1834.5 356 70 D7
1137.395 -352.83 150 SEG24 1881.5 356 230 SEG103 -1881.5 356 71 VSS
1220.735 -352.83 151 SEG25 1834.5 356 231 SEG104 -1928.5 356 72 VSS
1280.735 -352.83 152 SEG26 1787.5 356 232 SEG105 -1975.5 356 73 CLS
1362.585 -352.83 153 SEG27 1740.5 356 233 SEG106 -2022.5 356 74 VDD
1425.285 -352.83 154 SEG28 1693.5 356 234 SEG107 -2069.5 356 75 VDD
1485.885 -352.83 155 SEG29 1646.5 356 235 SEG108 -2116.5 356 76 VDD
1553.185 -352.83 156 SEG30 1599.5 356 236 SEG109 -2163.5 356 77 VDD
1613.185 -352.83 157 SEG31 1552.5 356 237 SEG110 -2210.5 356 78 IREF
1684.585 -352.83 158 SEG32 1505.5 356 238 SEG111 -2257.5 356 79 IREF
1744.585 -352.83 159 SEG33 1458.5 356 239 SEG112 -2304.5 356 80 VCOMH
1815.585 -352.83 160 SEG34 1411.5 356 240 SEG113 -2351.5 356

---

<!-- page: 11 -->

### 6.1 SSD1306TR1 pin assignment

P 11/59 Sep 2007

Solomon Systech

#### 6

PIN ARRANGEMENT 6.1 SSD1306TR1 pin assignment

Figure 6-1 : SSD1306TR1 Pin Assignment

Note: (1) COM sequence (Split) is under command setting: DAh, 12h

![Figure 6-1 : SSD1306TR1 Pin Assignment](../figures/images/ba2b1cc2fc359451_figure_011_001.png)

**Figure 6-1 : SSD1306TR1 Pin Assignment**

---

<!-- page: 12 -->

### 6.1 SSD1306TR1 pin assignment

Sep 2007 P 12/59 Rev 1.0 SSD1306

##### Table 6-1 : SSD1306TR1 Pin Assignment Table

Pin no. Pin Name Pin no. Pin Name Pin no. Pin Name 1 NC 81 SEG90 161 SEG10 2 VCC 82 SEG89 162 SEG9 3 VCOMH 83 SEG88 163 SEG8 4 IREF 84 SEG87 164 SEG7 5 D7 85 SEG86 165 SEG6 6 D6 86 SEG85 166 SEG5 7 D5 87 SEG84 167 SEG4 8 D4 88 SEG83 168 SEG3 9 D3 89 SEG82 169 SEG2 10 D2 90 SEG81 170 SEG1 11 D1 91 SEG80 171 SEG0 12 D0 92 SEG79 172 NC 13 E/RD# 93 SEG78 173 NC 14 R/W# 94 SEG77 174 NC 15 D/C# 95 SEG76 175 NC 16 RES# 96 SEG75 176 NC 17 CS# 97 SEG74 177 NC 18 NC 98 SEG73 178 NC 19 BS2 99 SEG72 179 NC 20 BS1 100 SEG71 180 NC 21 VDD 101 SEG70 181 NC 22 NC 102 SEG69 182 COM0 23 NC 103 SEG68 183 COM2 24 NC 104 SEG67 184 COM4 25 NC 105 SEG66 185 COM6 26 NC 106 SEG65 186 COM8 27 NC 107 SEG64 187 COM10 28 NC 108 SEG63 188 COM12 29 NC 109 SEG62 189 COM14 30 VSS 110 SEG61 190 COM16 31 NC 111 SEG60 191 COM18 32 NC 112 SEG59 192 COM20 33 NC 113 SEG58 193 COM22 34 COM47 114 SEG57 194 COM24 35 COM45 115 SEG56 195 COM26 36 COM43 116 SEG55 196 COM28 37 COM41 117 SEG54 197 COM30 38 COM39 118 SEG53 198 COM32 39 COM37 119 SEG52 199 COM34 40 COM35 120 SEG51 200 COM36 41 COM33 121 SEG50 201 COM38 42 COM31 122 SEG49 202 COM40 43 COM29 123 SEG48 203 COM42 44 COM27 124 SEG47 204 COM44 45 COM25 125 SEG46 205 COM46 46 COM23 126 SEG45 206 NC 47 COM21 127 SEG44 207 NC 48 COM19 128 SEG43 49 COM17 129 SEG42 50 COM15 130 SEG41 51 COM13 131 SEG40 52 COM11 132 SEG39 53 COM9 133 SEG38 54 COM7 134 SEG37 55 COM5 135 SEG36 56 COM3 136 SEG35 57 COM1 137 SEG34 58 NC 138 SEG33 59 NC 139 SEG32 60 NC 140 SEG31 61 NC 141 SEG30 62 NC 142 SEG29 63 NC 143 SEG28 64 NC 144 SEG27 65 NC 145 SEG26 66 NC 146 SEG25 67 NC 147 SEG24 68 SEG103 148 SEG23 69 SEG102 149 SEG22 70 SEG101 150 SEG21 71 SEG100 151 SEG20 72 SEG99 152 SEG19 73 SEG98 153 SEG18 74 SEG97 154 SEG17 75 SEG96 155 SEG16 76 SEG95 156 SEG15 77 SEG94 157 SEG14 78 SEG93 158 SEG13 79 SEG92 159 SEG12 80 SEG91 160 SEG11

---

<!-- page: 13 -->

## 7 PIN DESCRIPTION

P 13/59 Sep 2007

Solomon Systech

#### 7

PIN DESCRIPTION

##### Key:

I = Input NC = Not Connected O =Output Pull LOW= connect to Ground I/O = Bi-directional (input/output) Pull HIGH= connect to VDD P = Power pin

Figure 7-1 Pin Description Pin Name Type Description VDD P Power supply pin for core logic operation. VCC P Power supply for panel driving voltage. This is also the most positive power voltage supply pin.

VSS P This is a ground pin.

VLSS P This is an analog ground pin. It should be connected to VSS externally.

VCOMH O The pin for COM signal deselected voltage level. A capacitor should be connected between this pin and VSS.

VBAT P Reserved pin. It should be connected to VDD.

BGGND P Reserved pin. It should be connected to ground.

C1P/C1N C2P/C2N I Reserved pin. It should be kept NC.

VBREF P Reserved pin. It should be kept NC.

BS[2:0]

I MCU bus interface selection pins. Please refer to Table 7-1 for the details of setting.

IREF

I This is segment output current reference pin. A resistor should be connected between this pin and VSS to maintain the IREF current at
12.5 uA. Please refer to Figure 8-15 for the details of resistor value.

FR O This pin outputs RAM write synchronization signal. Proper timing between MCU data writing and frame display timing can be achieved to prevent tearing effect. It should be kept NC if it is not used. Please refer to Section 8.4 for details usage.

CL I This is external clock input pin. When internal clock is enabled (i.e. HIGH in CLS pin), this pin is not used and should be connected to VSS. When internal clock is disabled (i.e. LOW in CLS pin), this pin is the external clock source input pin.

CLS I This is internal clock enable pin. When it is pulled HIGH (i.e. connect to VDD), internal clock is enabled. When it is pulled LOW, the internal clock is disabled; an external clock source must be connected to the CL pin for normal operation.

RES# I This pin is reset signal input. When the pin is pulled LOW, initialization of the chip is executed. Keep this pin HIGH (i.e. connect to VDD) during normal operation.

CS# I This pin is the chip select input. (active LOW)

![Figure 7-1 Pin Description](../figures/images/ba2b1cc2fc359451_figure_013_001.png)

**Figure 7-1 Pin Description**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动芯片的引脚描述表（图7-1），采用表格形式列出了芯片各引脚的名称、类型和功能说明。表格上方提供了类型缩写键值说明：I=输入、O=输出、I/O=双向、P=电源引脚、NC=不连接、Pull LOW=接地、Pull HIGH=接V_DD。表格包含16组引脚，涵盖电源引脚（V_DD、V_CC、V_SS、V_LSS）、模拟/保留引脚（V_COMH、V_BAT、BGGND、C1P/C1N/C2P/C2N、V_BREF）、接口配置引脚（BS[2:0]）、参考电流引脚（I_REF）、时钟相关引脚（CL、CLS）、控制信号引脚（FR、RES#、CS#）。其中特别说明了I_REF需要外接电阻到V_SS以产生12.5uA参考电流，CLS用于选择内部/外部时钟源，RES#为低电平复位、正常工作时需接高电平。
> - I_REF_current：12.5 uA
> - BS_width：3 bits [2:0]

![Figure 8-15 for the details of resistor value.](../figures/images/ba2b1cc2fc359451_figure_013_002.png)

**Figure 8-15 for the details of resistor value.**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动芯片的引脚描述表（图7-1），采用表格形式列出了芯片各引脚的名称、类型和功能说明。表格上方提供了类型缩写键值说明：I=输入、O=输出、I/O=双向、P=电源引脚、NC=不连接、Pull LOW=接地、Pull HIGH=接V_DD。表格包含16组引脚，涵盖电源引脚（V_DD、V_CC、V_SS、V_LSS）、模拟/保留引脚（V_COMH、V_BAT、BGGND、C1P/C1N/C2P/C2N、V_BREF）、接口配置引脚（BS[2:0]）、参考电流引脚（I_REF）、时钟相关引脚（CL、CLS）、控制信号引脚（FR、RES#、CS#）。其中特别说明了I_REF需要外接电阻到V_SS以产生12.5uA参考电流，CLS用于选择内部/外部时钟源，RES#为低电平复位、正常工作时需接高电平。
> - I_REF_current：12.5 uA
> - BS_width：3 bits [2:0]

---

<!-- page: 14 -->

## 7 PIN DESCRIPTION

Sep 2007 P 14/59 Rev 1.0 SSD1306

Pin Name Type Description D/C# I This is Data/Command control pin. When it is pulled HIGH (i.e. connect to VDD), the data at D[7:0] is treated as data. When it is pulled LOW, the data at D[7:0] will be transferred to the command register. In I2C mode, this pin acts as SA0 for slave address selection. When 3-wire serial interface is selected, this pin must be connected to VSS.

For detail relationship to MCU interface signals, please refer to the Timing Characteristics Diagrams: Figure 13-1 to Figure 13-5.

E (RD#) I When interfacing to a 6800-series microprocessor, this pin will be used as the Enable (E) signal. Read/write operation is initiated when this pin is pulled HIGH (i.e. connect to VDD) and the chip is selected. When connecting to an 8080-series microprocessor, this pin receives the Read (RD#) signal. Read operation is initiated when this pin is pulled LOW and the chip is selected. When serial interface is selected, this pin must be connected to VSS.

R/W#(WR#) I This is read / write control input pin connecting to the MCU interface. When interfacing to a 6800-series microprocessor, this pin will be used as Read/Write (R/W#) selection input. Read mode will be carried out when this pin is pulled HIGH (i.e. connect to VDD) and write mode when LOW. When 8080 interface mode is selected, this pin will be the Write (WR#) input. Data write operation is initiated when this pin is pulled LOW and the chip is selected. When serial interface is selected, this pin must be connected to VSS.

D[7:0] IO These are 8-bit bi-directional data bus to be connected to the microprocessor’s data bus. When serial interface mode is selected, D0 will be the serial clock input: SCLK; D1 will be the serial data input: SDIN and D2 should be kept NC. When I2C mode is selected, D2, D1 should be tied together and serve as SDAout, SDAin in application and D0 is the serial clock input, SCL.

TR0-TR6 - Testing reserved pins. It should be kept NC.

SEG0 ~ SEG127 O These pins provide Segment switch signals to OLED panel. These pins are VSS state when display is OFF.

COM0 ~ COM63 O These pins provide Common switch signals to OLED panel. They are in high impedance state when display is OFF.

NC - This is dummy pin. Do not group or short NC pins together.

Table 7-1 : MCU Bus Interface Pin Selection SSD1306 Pin Name I2C Interface 6800-parallel interface (8 bit) 8080-parallel interface (8 bit) 4-wire Serial interface 3-wire Serial interface BS0 0 0 0 0 1 BS1 1 0 1 0 0 BS2 0 1 1 0 0

Note (1) 0 is connected to VSS (2) 1 is connected to VDD

![Figure 13-1 to  Figure 13-5.](../figures/images/ba2b1cc2fc359451_figure_014_001.png)

**Figure 13-1 to  Figure 13-5.**

---

<!-- page: 15 -->

#### 8.1.1 MCU Parallel 6800-series Interface

P 15/59 Sep 2007

Solomon Systech

#### 8

FUNCTIONAL BLOCK DESCRIPTIONS 8.1 MCU Interface selection SSD1306 MCU interface consist of 8 data pins and 5 control pins. The pin assignment at different interface mode is summarized in Table 8-1. Different MCU mode can be set by hardware selection on BS[2:0] pins (please refer to Table 7-1 for BS[2:0] setting).

Table 8-1 : MCU interface assignment under different bus interface mode Data/Command Interface Control Signal Pin Name Bus Interface D7 D6 D5 D4 D3 D2 D1 D0 E R/W# CS# D/C# RES# 8-bit 8080 D[7:0] RD# WR# CS# D/C# RES# 8-bit 6800 D[7:0] E R/W# CS# D/C# RES# 3-wire SPI Tie LOW NC SDIN SCLK Tie LOW CS# Tie LOW RES# 4-wire SPI Tie LOW NC SDIN SCLK Tie LOW CS# D/C# RES# I2C Tie LOW SDAOUT SDAIN SCL Tie LOW SA0 RES#

#### 8.1.1

MCU Parallel 6800-series Interface The parallel interface consists of 8 bi-directional data pins (D[7:0]), R/W#, D/C#, E and CS#.

A LOW in R/W# indicates WRITE operation and HIGH in R/W# indicates READ operation. A LOW in D/C# indicates COMMAND read/write and HIGH in D/C# indicates DATA read/write. The E input serves as data latch signal while CS# is LOW. Data is latched at the falling edge of E signal.

Table 8-2 : Control pins of 6800 interface Function E R/W# CS# D/C# Write command ↓ L L L Read status ↓ H L L Write data ↓ L L H Read data ↓ H L H

Note (1) ↓ stands for falling edge of signal H stands for HIGH in signal L stands for LOW in signal

In order to match the operating frequency of display RAM with that of the microprocessor, some pipeline processing is internally performed which requires the insertion of a dummy read before the first actual display data read. This is shown in Figure 8-1.

![Figure 8-1.](../figures/images/ba2b1cc2fc359451_figure_015_001.png)

**Figure 8-1.**

> 图像语义解析：
> 
> 该表格是SSD1306 OLED驱动芯片的6800系列并行接口控制引脚真值表。表格定义了四种基本操作（写命令、读状态、写数据、读数据）所需的控制信号状态。所有操作都需要CS#为低电平（片选有效），E信号提供下降沿用于数据锁存。R/W#区分读写方向（低写高读），D/C#区分命令/数据类型（低命令高数据）。该接口使用8位双向数据总线D[7:0]传输实际数据。表格下方注释说明了符号含义：↓为下降沿、H为高电平、L为低电平。文档还提到为了匹配显示RAM与微处理器的操作频率，内部进行了流水线处理，需要在首次实际显示数据读取前插入一个虚拟读操作。
> - E_falling_edge_note：↓表示信号下降沿
> - H_note：H表示信号高电平
> - L_note：L表示信号低电平

---

<!-- page: 16 -->

#### 8.1.2 MCU Parallel 8080-series Interface

Sep 2007 P 16/59 Rev 1.0 SSD1306

##### Figure 8-1 : Data read back procedure - insertion of dummy read

N n n+1 n+2 R/W# E Databus Write column address Read 1st data Dummy read

#### 8.1.2

MCU Parallel 8080-series Interface The parallel interface consists of 8 bi-directional data pins (D[7:0]), RD#, WR#, D/C# and CS#.

A LOW in D/C# indicates COMMAND read/write and HIGH in D/C# indicates DATA read/write. A rising edge of RD# input serves as a data READ latch signal while CS# is kept LOW. A rising edge of WR# input serves as a data/command WRITE latch signal while CS# is kept LOW.

##### Figure 8-2 : Example of Write procedure in 8080 parallel interface mode

CS# WR# D[7:0] D/C# RD# high low

##### Figure 8-3 : Example of Read procedure in 8080 parallel interface mode

CS# WR# D[7:0] D/C# RD# high low

| Read 2nd | data |
| --- | --- |
| Read 3rd | data |

![Figure 8-1 : Data read back procedure - insertion of dummy read](../figures/images/ba2b1cc2fc359451_figure_016_001.png)

**Figure 8-1 : Data read back procedure - insertion of dummy read**

![Figure 8-2 : Example of Write procedure in 8080 parallel interface mode](../figures/images/ba2b1cc2fc359451_figure_016_002.png)

**Figure 8-2 : Example of Write procedure in 8080 parallel interface mode**

![Figure 8-3 : Example of Read procedure in 8080 parallel interface mode](../figures/images/ba2b1cc2fc359451_figure_016_003.png)

**Figure 8-3 : Example of Read procedure in 8080 parallel interface mode**

---

<!-- page: 17 -->

#### 8.1.3 MCU Serial Interface (4-wire SPI)

P 17/59 Sep 2007

Solomon Systech

Table 8-3 : Control pins of 8080 interface Function RD# WR# CS# D/C# Write command H ↑ L L Read status ↑ H L L Write data H ↑ L H Read data ↑ H L H Note (1) ↑ stands for rising edge of signal

In order to match the operating frequency of display RAM with that of the microprocessor, some pipeline processing is internally performed which requires the insertion of a dummy read before the first actual display data read. This is shown in Figure 8-4. Figure 8-4 : Display data read back procedure - insertion of dummy read

N n n+1 n+2 WR# RD# Databus Write column address Read 1st data Dummy read

#### 8.1.3

MCU Serial Interface (4-wire SPI)

The 4-wire serial interface consists of serial clock: SCLK, serial data: SDIN, D/C#, CS#. In 4-wire SPI mode, D0 acts as SCLK, D1 acts as SDIN. For the unused data pins, D2 should be left open. The pins from D3 to D7, E and R/W# (WR#)# can be connected to an external ground. Table 8-4 : Control pins of 4-wire Serial interface Function E R/W# CS# D/C# Write command Tie LOW Tie LOW L L Write data Tie LOW Tie LOW L H

Note (1) H stands for HIGH in signal (2) L stands for LOW in signal

SDIN is shifted into an 8-bit shift register on every rising edge of SCLK in the order of D7, D6, ... D0. D/C# is sampled on every eighth clock and the data byte in the shift register is written to the Graphic Display Data RAM (GDDRAM) or command register in the same clock.

Under serial mode, only write operations are allowed.

| (2) | H stands for HIGH in signal |
| --- | --- |
| (3) | L stands for LOW in signal |

| Read 2nd | data |
| --- | --- |
| Read 3rd | data |

![Figure 8-4. 
Figure 8-4 : Display data read back procedure - insertion of dummy read](../figures/images/ba2b1cc2fc359451_figure_017_001.png)

**Figure 8-4. 
Figure 8-4 : Display data read back procedure - insertion of dummy read**

---

<!-- page: 18 -->

#### 8.1.4 MCU Serial Interface (3-wire SPI)

Sep 2007 P 18/59 Rev 1.0 SSD1306

Figure 8-5 : Write procedure in 4-wire Serial interface mode

##### 8.1.4

MCU Serial Interface (3-wire SPI) The 3-wire serial interface consists of serial clock SCLK, serial data SDIN and CS#. In 3-wire SPI mode, D0 acts as SCLK, D1 acts as SDIN. For the unused data pins, D2 should be left open. The pins from D3 to D7, R/W# (WR#)#, E and D/C# can be connected to an external ground.

The operation is similar to 4-wire serial interface while D/C# pin is not used. There are altogether 9-bits will be shifted into the shift register on every ninth clock in sequence: D/C# bit, D7 to D0 bit. The D/C# bit (first bit of the sequential data) will determine the following data byte in the shift register is written to the Display Data RAM (D/C# bit = 1) or the command register (D/C# bit = 0). Under serial mode, only write operations are allowed. Table 8-5 : Control pins of 3-wire Serial interface Function E D0 CS# D/C# Write command Tie LOW SCLK L Tie LOW Write data Tie LOW SCLK L Tie LOW Note (1) L stands for LOW in signal

Figure 8-6 : Write procedure in 3-wire Serial interface mode

D7 D6 D5 D4 D3 D2 D1 D0 SCLK (D0) SDIN(D1) DB1 DB2 DBn CS# D/C# SDIN/SCLK D7 D6 D5 D4 D3 D2 D1 D0 SCLK (D0) SDIN(D1) DB1 DB2 DBn CS# D/C# SDIN/SCLK

![Figure 8-5 : Write procedure in 4-wire Serial interface mode](../figures/images/ba2b1cc2fc359451_figure_018_001.png)

**Figure 8-5 : Write procedure in 4-wire Serial interface mode**

![Figure 8-6 : Write procedure in 3-wire Serial interface mode](../figures/images/ba2b1cc2fc359451_figure_018_002.png)

**Figure 8-6 : Write procedure in 3-wire Serial interface mode**

---

<!-- page: 19 -->

#### 8.1.5 MCU I2C Interface

P 19/59 Sep 2007

Solomon Systech

#### 8.1.5

MCU I2C Interface The I2C communication interface consists of slave address bit SA0, I2C-bus data signal SDA (SDAOUT/D2 for output and SDAIN/D1 for input) and I2C-bus clock signal SCL (D0). Both the data and clock signals must be connected to pull-up resistors. RES# is used for the initialization of device.

a) Slave address bit (SA0) SSD1306 has to recognize the slave address before transmitting or receiving any information by the I2C-bus. The device will respond to the slave address following by the slave address bit (“SA0” bit) and the read/write select bit (“R/W#” bit) with the following byte format, b7 b6 b5 b4 b3 b2 b1 b0 0 1 1 1 1 0 SA0 R/W# “SA0” bit provides an extension bit for the slave address. Either “0111100” or “0111101”, can be selected as the slave address of SSD1306. D/C# pin acts as SA0 for slave address selection.

b) I2C-bus data signal (SDA) SDA acts as a communication channel between the transmitter and the receiver. The data and the acknowledgement are sent through the SDA. It should be noticed that the ITO track resistance and the pulled-up resistance at “SDA” pin becomes a voltage potential divider. As a result, the acknowledgement would not be possible to attain a valid logic 0 level in “SDA”. “SDAIN” and “SDAOUT” are tied together and serve as SDA. The “SDAIN” pin must be connected to act as SDA. The “SDAOUT” pin may be disconnected. When “SDAOUT” pin is disconnected, the acknowledgement signal will be ignored in the I2C-bus. c) I2C-bus clock signal (SCL) The transmission of information in the I2C-bus is following a clock signal, SCL. Each transmission of data bit is taken place during a single clock period of SCL.

| “R/W#” bit is used to determine the operation mode of the I2C-bus interface. | R/W#=1, it is in read |
| --- | --- |
| mode. | R/W#=0, it is in write mode. |

---

<!-- page: 20 -->

##### 8.1.5.2 Write mode for I2C

Sep 2007 P 20/59 Rev 1.0 SSD1306

#### 8.1.5.1 I2C-bus Write data

The I2C-bus interface gives access to write data and command into the device. Please refer to Figure 8-7 for the write mode of I2C-bus in chronological order. Figure 8-7 : I2C-bus data format

#### 8.1.5.2 Write mode for I2C

1) The master device initiates the data communication by a start condition. The definition of the start
condition is shown in Figure 8-8. The start condition is established by pulling the SDA from HIGH to LOW while the SCL stays HIGH.
2) The slave address is following the start condition for recognition use. For the SSD1306, the slave
address is either “b0111100” or “b0111101” by changing the SA0 to LOW or HIGH (D/C pin acts as SA0).
3) The write mode is established by setting the R/W# bit to logic “0”.
4) An acknowledgement signal will be generated after receiving one byte of data, including the slave
address and the R/W# bit. Please refer to the Figure 8-9 for the graphical representation of the acknowledge signal. The acknowledge bit is defined as the SDA line is pulled down during the HIGH period of the acknowledgement related clock pulse.
5) After the transmission of the slave address, either the control byte or the data byte may be sent across
the SDA. A control byte mainly consists of Co and D/C# bits following by six “0” ‘s. a. If the Co bit is set as logic “0”, the transmission of the following information will contain data bytes only. b. The D/C# bit determines the next data byte is acted as a command or a data. If the D/C# bit is set to logic “0”, it defines the following data byte as a command. If the D/C# bit is set to logic “1”, it defines the following data byte as a data which will be stored at the GDDRAM. The GDDRAM column address pointer will be increased by one automatically after each data write.
6) Acknowledge bit will be generated after receiving each control byte or data byte.
7) The write mode will be finished when a stop condition is applied. The stop condition is also defined
in Figure 8-8. The stop condition is established by pulling the “SDA in” from LOW to HIGH while the “SCL” stays HIGH. 0 1 1 1 1 P Slave Address m ≥ 0 words n ≥ 0 bytes MSB ……………….LSB 1 byte Write mode SSD1306 Slave Address R/W# D/C# Co ACK ACK Control byte Data byte Control byte ACK Data byte ACK S 0 1 1 1 1 0 SA0 R/W# Co D/C ACK Control byte Note: Co – Continuation bit D/C# – Data / Command Selection bit ACK – Acknowledgement SA0 – Slave address bit R/W# – Read / Write Selection bit S – Start Condition / P – Stop Condition 0 0 0 0 0 0 0 1 1 1 1 0 D/C# Co ACK

![Figure 8-7 for](../figures/images/ba2b1cc2fc359451_figure_020_001.png)

**Figure 8-7 for**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动器的I²C总线写数据时序图，展示了完整的写模式数据格式。通信由主设备发起起始条件开始，随后发送7位从机地址（011110X，X由SA0引脚决定）和1位写选择位（R/W#=0）。从机应答后，进入控制字节/数据字节传输阶段。控制字节包含Co（连续位）和D/C#（数据/命令选择位）以及6个固定为0的位。当Co=0时，后续只传输数据字节；D/C#位决定后续字节是命令（0）还是写入GDDRAM的显示数据（1）。每传输一个字节都有应答确认，最后由主设备发送停止条件结束通信。图中还展示了字节内MSB到LSB的传输顺序。
> - SSD1306_slave_address_SA0_LOW：0b0111100 (0x3C)
> - SSD1306_slave_address_SA0_HIGH：0b0111101 (0x3D)
> - R/W#_write_mode：0
> - control_byte_format：Co D/C# 0 0 0 0 0 0
> - Co_continuation_bit：Co=0表示后续仅数据字节
> - D/C#_command_mode：D/C#=0表示后续为命令
> - D/C#_data_mode：D/C#=1表示后续为GDDRAM数据
> - data_byte_range_m：m ≥ 0 words
> - data_byte_range_n：n ≥ 0 bytes

![Figure 8-7 : I2C-bus data format](../figures/images/ba2b1cc2fc359451_figure_020_002.png)

**Figure 8-7 : I2C-bus data format**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动器的I²C总线写数据时序图，展示了完整的写模式数据格式。通信由主设备发起起始条件开始，随后发送7位从机地址（011110X，X由SA0引脚决定）和1位写选择位（R/W#=0）。从机应答后，进入控制字节/数据字节传输阶段。控制字节包含Co（连续位）和D/C#（数据/命令选择位）以及6个固定为0的位。当Co=0时，后续只传输数据字节；D/C#位决定后续字节是命令（0）还是写入GDDRAM的显示数据（1）。每传输一个字节都有应答确认，最后由主设备发送停止条件结束通信。图中还展示了字节内MSB到LSB的传输顺序。
> - SSD1306_slave_address_SA0_LOW：0b0111100 (0x3C)
> - SSD1306_slave_address_SA0_HIGH：0b0111101 (0x3D)
> - R/W#_write_mode：0
> - control_byte_format：Co D/C# 0 0 0 0 0 0
> - Co_continuation_bit：Co=0表示后续仅数据字节
> - D/C#_command_mode：D/C#=0表示后续为命令
> - D/C#_data_mode：D/C#=1表示后续为GDDRAM数据
> - data_byte_range_m：m ≥ 0 words
> - data_byte_range_n：n ≥ 0 bytes

![Figure 8-8. The start condition is established by pulling the SDA from HIGH to](../figures/images/ba2b1cc2fc359451_figure_020_003.png)

**Figure 8-8. The start condition is established by pulling the SDA from HIGH to**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动器的I²C总线写数据时序图，展示了完整的写模式数据格式。通信由主设备发起起始条件开始，随后发送7位从机地址（011110X，X由SA0引脚决定）和1位写选择位（R/W#=0）。从机应答后，进入控制字节/数据字节传输阶段。控制字节包含Co（连续位）和D/C#（数据/命令选择位）以及6个固定为0的位。当Co=0时，后续只传输数据字节；D/C#位决定后续字节是命令（0）还是写入GDDRAM的显示数据（1）。每传输一个字节都有应答确认，最后由主设备发送停止条件结束通信。图中还展示了字节内MSB到LSB的传输顺序。
> - SSD1306_slave_address_SA0_LOW：0b0111100 (0x3C)
> - SSD1306_slave_address_SA0_HIGH：0b0111101 (0x3D)
> - R/W#_write_mode：0
> - control_byte_format：Co D/C# 0 0 0 0 0 0
> - Co_continuation_bit：Co=0表示后续仅数据字节
> - D/C#_command_mode：D/C#=0表示后续为命令
> - D/C#_data_mode：D/C#=1表示后续为GDDRAM数据
> - data_byte_range_m：m ≥ 0 words
> - data_byte_range_n：n ≥ 0 bytes

![Figure 8-9 for the graphical representation of the](../figures/images/ba2b1cc2fc359451_figure_020_004.png)

**Figure 8-9 for the graphical representation of the**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动器的I²C总线写数据时序图，展示了完整的写模式数据格式。通信由主设备发起起始条件开始，随后发送7位从机地址（011110X，X由SA0引脚决定）和1位写选择位（R/W#=0）。从机应答后，进入控制字节/数据字节传输阶段。控制字节包含Co（连续位）和D/C#（数据/命令选择位）以及6个固定为0的位。当Co=0时，后续只传输数据字节；D/C#位决定后续字节是命令（0）还是写入GDDRAM的显示数据（1）。每传输一个字节都有应答确认，最后由主设备发送停止条件结束通信。图中还展示了字节内MSB到LSB的传输顺序。
> - SSD1306_slave_address_SA0_LOW：0b0111100 (0x3C)
> - SSD1306_slave_address_SA0_HIGH：0b0111101 (0x3D)
> - R/W#_write_mode：0
> - control_byte_format：Co D/C# 0 0 0 0 0 0
> - Co_continuation_bit：Co=0表示后续仅数据字节
> - D/C#_command_mode：D/C#=0表示后续为命令
> - D/C#_data_mode：D/C#=1表示后续为GDDRAM数据
> - data_byte_range_m：m ≥ 0 words
> - data_byte_range_n：n ≥ 0 bytes

![Figure 8-8. The stop condition is established by pulling the “SDA in” from LOW to HIGH while](../figures/images/ba2b1cc2fc359451_figure_020_005.png)

**Figure 8-8. The stop condition is established by pulling the “SDA in” from LOW to HIGH while**

> 图像语义解析：
> 
> 本图为SSD1306 OLED驱动器的I²C总线写数据时序图，展示了完整的写模式数据格式。通信由主设备发起起始条件开始，随后发送7位从机地址（011110X，X由SA0引脚决定）和1位写选择位（R/W#=0）。从机应答后，进入控制字节/数据字节传输阶段。控制字节包含Co（连续位）和D/C#（数据/命令选择位）以及6个固定为0的位。当Co=0时，后续只传输数据字节；D/C#位决定后续字节是命令（0）还是写入GDDRAM的显示数据（1）。每传输一个字节都有应答确认，最后由主设备发送停止条件结束通信。图中还展示了字节内MSB到LSB的传输顺序。
> - SSD1306_slave_address_SA0_LOW：0b0111100 (0x3C)
> - SSD1306_slave_address_SA0_HIGH：0b0111101 (0x3D)
> - R/W#_write_mode：0
> - control_byte_format：Co D/C# 0 0 0 0 0 0
> - Co_continuation_bit：Co=0表示后续仅数据字节
> - D/C#_command_mode：D/C#=0表示后续为命令
> - D/C#_data_mode：D/C#=1表示后续为GDDRAM数据
> - data_byte_range_m：m ≥ 0 words
> - data_byte_range_n：n ≥ 0 bytes

---

<!-- page: 21 -->

##### 8.1.5.2 Write mode for I2C

P 21/59 Sep 2007

Solomon Systech

Figure 8-8 : Definition of the Start and Stop Condition

Figure 8-9 : Definition of the acknowledgement condition

Please be noted that the transmission of the data bit has some limitations.
1. The data bit, which is transmitted during each SCL pulse, must keep at a stable state within the “HIGH”
period of the clock pulse. Please refer to the Figure 8-10 for graphical representations. Except in start or stop conditions, the data line can be switched only when the SCL is LOW.
2. Both the data line (SDA) and the clock line (SCL) should be pulled up by external resistors.

Figure 8-10 : Definition of the data transfer condition

SDA SCL Data line is stable Change of data DATA OUTPUT BY RECEIVER DATA OUTPUT BY TRANSMITTER SCL FROM MASTER S

START Condition Clock pulse for acknowledgement 1 8 9 Non-acknowledge 2 Acknowledge S

START condition SDA SCL P

STOP condition SDA SCL tHSTART tSSTOP

![Figure 8-8 : Definition of the Start and Stop Condition](../figures/images/ba2b1cc2fc359451_figure_021_001.png)

**Figure 8-8 : Definition of the Start and Stop Condition**

![Figure 8-9 : Definition of the acknowledgement condition](../figures/images/ba2b1cc2fc359451_figure_021_002.png)

**Figure 8-9 : Definition of the acknowledgement condition**

![Figure 8-10 for graphical representations. Except in start or](../figures/images/ba2b1cc2fc359451_figure_021_003.png)

**Figure 8-10 for graphical representations. Except in start or**

![Figure 8-10 : Definition of the data transfer condition](../figures/images/ba2b1cc2fc359451_figure_021_004.png)

**Figure 8-10 : Definition of the data transfer condition**

---

<!-- page: 22 -->

### 8.3 Oscillator Circuit and Display Time Generator

Sep 2007 P 22/59 Rev 1.0 SSD1306

#### 8.2

Command Decoder This module determines whether the input data is interpreted as data or command. Data is interpreted based upon the input of the D/C# pin.

If D/C# pin is HIGH, D[7:0] is interpreted as display data written to Graphic Display Data RAM (GDDRAM). If it is LOW, the input at D[7:0] is interpreted as a command. Then data input will be decoded and written to the corresponding command register.

#### 8.3

Oscillator Circuit and Display Time Generator Figure 8-11 : Oscillator Circuit and Display Time Generator Divider Internal Oscillator Fosc M U X CL CLK DCLK Display Clock CLS

oscillator is selected, its output frequency Fosc can be changed by command D5h A[7:4].

The display clock (DCLK) for the Display Timing Generator is derived from CLK. The division factor “D” can be programmed from 1 to 16 by command D5h DCLK = FOSC / D

The frame frequency of display is determined by the following formula. Mux of No. K D F F osc FRM × × =

where • D stands for clock divide ratio. It is set by command D5h A[3:0]. The divide ratio has the range from 1 to 16. • K is the number of display clocks per row. The value is derived by K = Phase 1 period + Phase 2 period + BANK0 pulse width = 2 + 2 + 50 = 54 at power on reset (Please refer to Section 8.6 “Segment Drivers / Common Drivers” for the details of the “Phase”) • Number of multiplex ratio is set by command A8h. The power on reset value is 63 (i.e. 64MUX). • FOSC is the oscillator frequency. It can be changed by command D5h A[7:4]. The higher the register setting results in higher frequency.

| This module is an on-chip LOW power RC oscillator circuitry. | The operation clock (CLK) can be generated |  |
| --- | --- | --- |
| either from internal oscillator or external source CL pin. | This selection is done by CLS pin. | If CLS pin is |
| pulled HIGH, internal oscillator is chosen and CL should be left open. | Pulling CLS pin LOW disables |  |
| internal oscillator and external clock must be connected to CL pins for proper operation. | When the internal |  |

![Figure 8-11 : Oscillator Circuit and Display Time Generator](../figures/images/ba2b1cc2fc359451_figure_022_001.png)

**Figure 8-11 : Oscillator Circuit and Display Time Generator**

> 图像语义解析：
> 
> 该框图展示了SSD1306显示驱动芯片的时钟产生架构。系统包含一个片上低功耗RC内部振荡器，通过CLS引脚控制的多路选择器(MUX)来选择使用内部振荡器(Fosc)或外部CL引脚输入的时钟。选中的时钟作为CLK送入分频器(Divider)，产生显示时钟DCLK。DCLK的频率由公式 DCLK = F_OSC / D 决定，其中分频系数D可通过命令D5h编程设置为1到16。显示帧频进一步由 F_FRM = F_osc / (D × K × No.of Mux) 决定，K为每行显示时钟数（上电复位默认54），No.of Mux为多路复用比（上电复位默认63即64MUX）。内部振荡频率Fosc也可通过命令D5h的A[7:4]位进行调节。
> - DCLK_formula：DCLK = F_OSC / D
> - FRM_formula：F_FRM = F_osc / (D × K × No.of Mux)
> - D_range：1 到 16
> - D_command：D5h A[3:0]
> - K_default：54 (上电复位值)
> - K_formula：Phase 1 period + Phase 2 period + BANK0 pulse width = 2 + 2 + 50
> - Mux_default：63 (即64MUX)
> - Mux_command：A8h
> - Fosc_command：D5h A[7:4]

---

<!-- page: 23 -->

### 8.5 Reset Circuit

P 23/59 Sep 2007

Solomon Systech

#### 8.4

FR synchronization FR synchronization signal can be used to prevent tearing effect.

longer writing time to complete (more than one frame but within two frames), it is a slow write one.

For fast write MCU: MCU should start to write new frame of ram data just after rising edge of FR pulse and should be finished well before the rising edge of the next FR pulse.

For slow write MCU: MCU should start to write new frame ram data after the falling edge of the 1st FR pulse and must be finished before the rising edge of the 3rd FR pulse.

#### 8.5

Reset Circuit When RES# input is LOW, the chip is initialized with the following status:
1. Display is OFF
2. 128 x 64 Display Mode
3. Normal segment and display data column address and row address mapping (SEG0 mapped to
address 00h and COM0 mapped to address 00h)
4. Shift register data clear in serial interface
5. Display start line is set at display RAM address 0
6. Column address counter is set at 0
7. Normal scan direction of the COM outputs
8. Contrast control register is set at 7Fh
9. Normal display mode (Equivalent to A4h command)

Fast write MCU Slow write MCU SSD1306 displaying memory updates to OLED screen One frame FR 100%

0% Memory Access Process Time

| The starting time to write a new image to OLED driver is depended on the MCU writing speed. | If MCU can |
| --- | --- |
| finish writing a frame image within one frame period, it is classified as fast write MCU. | For MCU needs |

---

<!-- page: 24 -->

### 8.6 Segment Drivers / Common Drivers

Sep 2007 P 24/59 Rev 1.0 SSD1306

#### 8.6

Segment Drivers / Common Drivers Segment drivers deliver 128 current sources to drive the OLED panel. The driving current can be adjusted from 0 to 100uA with 256 steps. Common drivers generate voltage-scanning pulses.

The segment driving waveform is divided into three phases:
1. In phase 1, the OLED pixel charges of previous image are discharged in order to prepare for next
image content display.
2. In phase 2, the OLED pixel is driven to the targeted voltage. The pixel is driven to attain the

to charge up the capacitor to reach the desired voltage.
3. In phase 3, the OLED driver switches to use current source to drive the OLED pixels and this is the
current drive stage.

Figure 8-12 : Segment Output Waveform in three phases

After finishing phase 3, the driver IC will go back to phase 1 to display the next row image data. This three- step cycle is run continuously to refresh image display on OLED panel.

In phase 3, if the length of current drive pulse width is set to 50, after finishing 50 DCLKs in current drive phase, the driver IC will go back to phase 1 for next row display.

Segment VSS Phase: 1 2 3 Time

| corresponding voltage level from VSS. | The period of phase 2 can be programmed in length from 1 to |
| --- | --- |
| 15 DCLKs. | If the capacitance value of the pixel of OLED panel is larger, a longer period is required |

![Figure 8-12 : Segment Output Waveform in three phases](../figures/images/ba2b1cc2fc359451_figure_024_001.png)

**Figure 8-12 : Segment Output Waveform in three phases**

> 图像语义解析：
> 
> 该波形图展示了SSD1306 OLED驱动IC的段驱动器（Segment Driver）输出信号在三段式驱动周期中的电压变化。纵轴为Segment输出电压，横轴为时间。波形起始为高电平，在Phase 1阶段保持高电平（放电阶段）；随后进入Phase 2，信号快速下拉至VSS电平，然后迅速上升恢复至高电平（电压驱动/预充电阶段），此阶段持续时间可编程为1-15个DCLK；之后进入Phase 3，信号维持稳定的高电平（电流驱动阶段），该阶段持续时间也可编程。完成Phase 3后，驱动IC返回Phase 1以显示下一行图像数据，形成连续循环刷新。波形图中用虚线框标注了Phase 1和Phase 2的过渡区域，以及Phase 2和Phase 3的过渡点。
> - VSS：参考地电压/低电平基准
> - current_adjustment_range：0 至 100uA
> - current_adjustment_steps：256 级
> - segment_current_sources：128 路
> - phase_2_duration_range：1-15 DCLK
> - phase_3_example_pulse_width：50 DCLK

---

<!-- page: 25 -->

### 8.7 Graphic Display Data RAM (GDDRAM)

P 25/59 Sep 2007

Solomon Systech

8.7 Graphic Display Data RAM (GDDRAM) The GDDRAM is a bit mapped static RAM holding the bit pattern to be displayed. The size of the RAM is 128 x 64 bits and the RAM is divided into eight pages, from PAGE0 to PAGE7, which are used for monochrome 128x64 dot matrix display, as shown in Figure 8-13.

Figure 8-13 : GDDRAM pages structure of SSD1306

Row re-mapping PAGE0 (COM0-COM7) Page 0 PAGE0 (COM 63-COM56) PAGE1 (COM8-COM15) Page 1 PAGE1 (COM 55-COM48) PAGE2 (COM16-COM23) Page 2 PAGE2 (COM47-COM40) PAGE3 (COM24-COM31) Page 3 PAGE3 (COM39-COM32) PAGE4 (COM32-COM39) Page 4 PAGE4 (COM31-COM24) PAGE5 (COM40-COM47) Page 5 PAGE5 (COM23-COM16) PAGE6 (COM48–COM55) Page 6 PAGE6 (COM15-COM8) PAGE7 (COM56-COM63) Page 7 PAGE7 (COM 7-COM0)

SEG0 ---------------------------------------------SEG127

Column re-mapping SEG127 ---------------------------------------------SEG0

When one data byte is written into GDDRAM, all the rows image data of the same page of the current column are filled (i.e. the whole column (8 bits) pointed by the column address pointer is filled.). Data bit D0 is written into the top row, while data bit D7 is written into bottom row as shown in Figure 8-14.

Figure 8-14 : Enlargement of GDDRAM (No row re-mapping and column-remapping)

For mechanical flexibility, re-mapping on both Segment and Common outputs can be selected by software as shown in Figure 8-13.

For vertical shifting of the display, an internal register storing the display start line can be set to control the portion of the RAM data to be mapped to the display (command D3h).

LSB D0 MSB D7 Each lattice represents one bit of image data.................... PAGE2 COM16 COM17::::: COM23 SEG0 SEG1 SEG2 SEG3 SEG4 SEG123 SEG134 SEG125 SEG126 SEG127....................

![Figure 8-13.    
 
Figure 8-13 : GDDRAM pages structure of SSD1306](../figures/images/ba2b1cc2fc359451_figure_025_001.png)

**Figure 8-13.    
 
Figure 8-13 : GDDRAM pages structure of SSD1306**

![Figure 8-14. 
 
 
Figure 8-14 : Enlargement of GDDRAM (No row re-mapping and column-remapping)](../figures/images/ba2b1cc2fc359451_figure_025_002.png)

**Figure 8-14. 
 
 
Figure 8-14 : Enlargement of GDDRAM (No row re-mapping and column-remapping)**

![Figure 8-13. 
 
For vertical shifting of the display, an internal register storing the display s](../figures/images/ba2b1cc2fc359451_figure_025_003.png)

**Figure 8-13. 
 
For vertical shifting of the display, an internal register storing the display s**

---

<!-- page: 26 -->

### 8.8 SEG/COM Driving block

Sep 2007 P 26/59 Rev 1.0 SSD1306

#### 8.8

SEG/COM Driving block This block is used to derive the incoming power sources into the different levels of internal use voltage and current. • VCC is the most positive voltage supply. • VCOMH is the Common deselected level. It is internally regulated. • VLSS is the ground path of the analog and panel current. • IREF is a reference current source for segment current drivers ISEG. The relationship between reference current and segment current of a color is:

ISEG = Contrast / 256 x IREF x scale factor

in which the contrast (0~255) is set by Set Contrast command 81h; and the scale factor is 8 by default.

The magnitude of IREF is controlled by the value of resistor, which is connected between IREF pin and Vss as shown in Figure 8-15. It is recommended to set IREF to 12.5 ± 2uA so as to achieve ISEG = 100uA at maximum contrast 255.

Figure 8-15 : IREF Current Setting by Resistor Value

Since the voltage at IREF pin is VCC – 2.5V, the value of resistor R1 can be found as below:

For IREF = 12.5uA, VCC =12V:

R1 = (Voltage at IREF – VSS) / IREF

SSD1306 IREF (voltage at this pin = VCC – 2.5) R1 VSS IREF ~ 12.5uA

| = | (12 – 2.5) / 12.5uA |
| --- | --- |
| = | 760KΩ |

![Figure 8-15.  It is recommended to set IREF to 12.5 ± 2uA so as to achieve ISEG =](../figures/images/ba2b1cc2fc359451_figure_026_001.png)

**Figure 8-15.  It is recommended to set IREF to 12.5 ± 2uA so as to achieve ISEG =**

> 图像语义解析：
> 
> 本图为SSD1306芯片的I_REF参考电流设置原理图。芯片的I_REF引脚通过外部电阻R1连接到地(V_SS)，用于设定段驱动电流的参考电流值。I_REF引脚内部具有V_CC - 2.5V的固定电压降，因此流过R1的电流由(V_CC - 2.5V)/R1决定。文档推荐将I_REF设置为12.5±2uA，以在最大对比度255时获得100uA的段电流I_SEG。图中给出了当V_CC=12V时的计算示例：R1 = (12-2.5)/12.5uA = 760KΩ。段电流I_SEG与参考电流的关系为：I_SEG = Contrast/256 × I_REF × scale factor，其中对比度通过命令81h设置，范围0-255，默认缩放因子为8。
> - I_REF典型值：12.5uA
> - I_REF推荐范围：12.5 ± 2uA
> - I_REF引脚电压：V_CC - 2.5V
> - R1计算示例_V_CC：12V
> - R1计算结果：760KΩ
> - I_SEG最大值条件：最大对比度255时 I_SEG = 100uA
> - 对比度设置范围：0~255
> - 对比度设置命令：81h
> - 默认缩放因子：8

![Figure 8-15 : IREF  Current Setting by Resistor Value](../figures/images/ba2b1cc2fc359451_figure_026_002.png)

**Figure 8-15 : IREF  Current Setting by Resistor Value**

> 图像语义解析：
> 
> 本图为SSD1306芯片的I_REF参考电流设置原理图。芯片的I_REF引脚通过外部电阻R1连接到地(V_SS)，用于设定段驱动电流的参考电流值。I_REF引脚内部具有V_CC - 2.5V的固定电压降，因此流过R1的电流由(V_CC - 2.5V)/R1决定。文档推荐将I_REF设置为12.5±2uA，以在最大对比度255时获得100uA的段电流I_SEG。图中给出了当V_CC=12V时的计算示例：R1 = (12-2.5)/12.5uA = 760KΩ。段电流I_SEG与参考电流的关系为：I_SEG = Contrast/256 × I_REF × scale factor，其中对比度通过命令81h设置，范围0-255，默认缩放因子为8。
> - I_REF典型值：12.5uA
> - I_REF推荐范围：12.5 ± 2uA
> - I_REF引脚电压：V_CC - 2.5V
> - R1计算示例_V_CC：12V
> - R1计算结果：760KΩ
> - I_SEG最大值条件：最大对比度255时 I_SEG = 100uA
> - 对比度设置范围：0~255
> - 对比度设置命令：81h
> - 默认缩放因子：8

---

<!-- page: 27 -->

### 8.9 Power ON and OFF sequence

P 27/59 Sep 2007

Solomon Systech

#### 8.9

Power ON and OFF sequence The following figures illustrate the recommended power ON and power OFF sequence of SSD1306

Power ON sequence:
1. Power ON VDD
2. After VDD become stable, set RES# pin LOW (logic low) for at least 3us (t1) and then HIGH (logic
high).
3. After set RES# pin LOW (logic low), wait for at least 3us (t2). Then Power ON VCC.
(1)
4. After VCC become stable, send command AFh for display ON. SEG/COM will be ON after 100ms
(tAF). Figure 8-16 : The Power ON sequence

Power OFF sequence:
1. Send command AEh for display OFF.
2. Power OFF VCC.
(1), (2)
3. Wait for tOFF. Power OFF VDD .(where Minimum tOFF=0ms, Typical tOFF=100ms)
Figure 8-17 : The Power OFF sequence

Note: (1) Since an ESD protection circuit is connected between VDD and VCC, VCC becomes lower than VDD whenever VDD is ON and VCC is OFF as shown in the dotted line of VCC in Figure 8-16 and Figure 8-17. (2) VCC should be kept float (i.e. disable) when it is OFF. (3) Power Pins (VDD , VCC) can never be pulled to ground even power OFF. OFF

VDD RES# OFF t1 SEG/COM tAF ON

OFF VCC GND t2 OFF VDD VDD VCC Send command AEh for display OFF OFF VCC OFF OFF tOFF

| ON VDD | RES# |
| --- | --- |
| ON VCC | Send AFh command for Display ON |

![Figure 8-16 : The Power ON sequence](../figures/images/ba2b1cc2fc359451_figure_027_001.png)

**Figure 8-16 : The Power ON sequence**

![Figure 8-17 : The Power OFF sequence](../figures/images/ba2b1cc2fc359451_figure_027_002.png)

**Figure 8-17 : The Power OFF sequence**

![Figure 8-16  and Figure 8-17.](../figures/images/ba2b1cc2fc359451_figure_027_003.png)

**Figure 8-16  and Figure 8-17.**

---

<!-- page: 28 -->

## 9 COMMAND TABLE

Sep 2007 P 28/59 Rev 1.0 SSD1306

#### 9

COMMAND TABLE Table 9-1: Command Table (D/C#=0, R/W#(WR#) = 0, E(RD#=1) unless specific setting is stated)
1. Fundamental Command Table
D/C# Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 81 1 0 0 0 0 0 0 1 0 A[7:0] A7 A6 A5 A4 A3 A2 A1 A0

Set Contrast Control Double byte command to select 1 out of 256 contrast steps. Contrast increases as the value increases. (RESET = 7Fh )

0 A4/A5 1 0 1 0 0 1 0 X0 Entire Display ON A4h, X0=0b: Resume to RAM content display (RESET) Output follows RAM content A5h, X0=1b: Entire display ON Output ignores RAM content 0 A6/A7 1 0 1 0 0 1 1 X0

Set Normal/Inverse Display A6h, X[0]=0b: Normal display (RESET) 0 in RAM: OFF in display panel 1 in RAM: ON in display panel A7h, X[0]=1b: Inverse display 0 in RAM: ON in display panel 1 in RAM: OFF in display panel 0 AE 1 0 1 0 1 1 1 X0

AF

Set Display ON/OFF

AEh, X[0]=0b:Display OFF (sleep mode) (RESET) AFh X[0]=1b:Display ON in normal mode

2. Scrolling Command Table
D/C# Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 26/27 0 0 1 0 0 1 1 X0 0 A[7:0] 0 0 0 0 0 0 0 0 0 B[2:0]

B2 B1 B0 0 C[2:0]

C2 C1 C0 0 D[2:0]

D2 D1 D0

Continuous Horizontal Scroll Setup 26h, X[0]=0, Right Horizontal Scroll 27h, X[0]=1, Left Horizontal Scroll (Horizontal scroll by 1 column) A[7:0] : Dummy byte B[2:0] : Define start page address 000b – PAGE0 011b – PAGE3 110b – PAGE6 001b – PAGE1 100b – PAGE4 111b – PAGE7 010b – PAGE2 101b – PAGE5 C[2:0] : Set time interval between each scroll step in terms of frame frequency 000b – 5 frames 100b – 3 frames 001b – 64 frames 101b – 4 frames 010b – 128 frames 110b – 25 frame 011b – 256 frames 111b – 2 frame D[2:0] : Define end page address 000b – PAGE0 011b – PAGE3 110b – PAGE6 001b – PAGE1 100b – PAGE4 111b – PAGE7 010b – PAGE2 101b – PAGE5 The value of D[2:0] must be larger or equal to B[2:0]

```c
* 
* 
* 
* 
* 
```

```c
* 
* 
* 
* 
* 
```

```c
* 
* 
* 
* 
* 
```

---

<!-- page: 29 -->

## 9 COMMAND TABLE

P 29/59 Sep 2007

Solomon Systech

2. Scrolling Command Table
D/C# Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 29/2A 0 0 1 0 1 0 X1 X0 0 A[2:0] 0 0 0 0 0 0 0 0 0 B[2:0]

B2 B1 B0 0 C[2:0]

C2 C1 C0 0 D[2:0]

D2 D1 D0 0 E[5:0] * * E5 E4 E3 E2 E1 E0 Continuous Vertical and Horizontal Scroll Setup 29h, X1X0=01b : Vertical and Right Horizontal Scroll 2Ah, X1X0=10b : Vertical and Left Horizontal Scroll (Horizontal scroll by 1 column) A[7:0] : Dummy byte

B[2:0] : Define start page address 000b – PAGE0 011b – PAGE3 110b – PAGE6 001b – PAGE1 100b – PAGE4 111b – PAGE7 010b – PAGE2 101b – PAGE5

C[2:0] : Set time interval between each scroll step in terms of frame frequency 000b – 5 frames 100b – 3 frames 001b – 64 frames 101b – 4 frames 010b – 128 frames 110b – 25 frame 011b – 256 frames 111b – 2 frame

D[2:0] : Define end page address 000b – PAGE0 011b – PAGE3 110b – PAGE6 001b – PAGE1 100b – PAGE4 111b – PAGE7 010b – PAGE2 101b – PAGE5 The value of D[2:0] must be larger or equal to B[2:0]

E[5:0] : Vertical scrolling offset e.g. E[5:0]= 01h refer to offset =1 row E[5:0] =3Fh refer to offset =63 rows Note (1) No continuous vertical scrolling is available.

0 2E 0 0 1 0 1 1 1 0

Deactivate scroll Stop scrolling that is configured by command 26h/27h/29h/2Ah.

Note (1) After sending 2Eh command to deactivate the scrolling action, the ram data needs to be rewritten.

0 2F 0 0 1 0 1 1 1 1

Activate scroll Start scrolling that is configured by the scrolling setup commands :26h/27h/29h/2Ah with the following valid sequences:

Valid command sequence 1: 26h ;2Fh. Valid command sequence 2: 27h ;2Fh.

For example, if “26h; 2Ah; 2Fh.” commands are issued, the setting in the last scrolling setup command, i.e. 2Ah in this case, will be executed. In other words, setting in the last scrolling setup command overwrites the setting in the previous scrolling setup commands.

| Valid command | sequence 3: 29h ;2Fh. |
| --- | --- |
| Valid command | sequence 4: 2Ah ;2Fh. |

```c
* 
* 
* 
* 
* 
```

```c
* 
* 
* 
* 
* 
```

```c
* 
* 
* 
* 
* 
```

---

<!-- page: 30 -->

## 9 COMMAND TABLE

Sep 2007 P 30/59 Rev 1.0 SSD1306

2. Scrolling Command Table
D/C# Hex
D7 D6 D5 D4 D3
D2
D1
D0
Command
Description
0
A3
1
0
1
0
0
0
1
1
0
A[5:0]
*
*
A5
A4
A3
A2
A1
A0
0
B[6:0]
*
B6
B5
B4
B3
B2
B1
B0
Set Vertical Scroll
Area
A[5:0] : Set No. of rows in top fixed area. The No. of
rows in top fixed area is referenced to the
top of the GDDRAM (i.e. row 0).[RESET =
0]

B[6:0] : Set No. of rows in scroll area. This is the number of rows to be used for vertical scrolling. The scroll area starts in the first row below the top fixed area. [RESET = 64] Note (1) A[5:0]+B[6:0] <= MUX ratio (2) B[6:0] <= MUX ratio (3a) Vertical scrolling offset (E[5:0] in 29h/2Ah) < B[6:0] (3b) Set Display Start Line (X5X4X3X2X1X0 of 40h~7Fh) < B[6:0] (4) The last row of the scroll area shifts to the first row of the scroll area. (5) For 64d MUX display A[5:0] = 0, B[6:0]=64 : whole area scrolls A[5:0]= 0, B[6:0] < 64 : top area scrolls

3. Addressing Setting Command Table
D/C# Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 00~0F 0 0 0 0 X3 X2 X1 X0

Set Lower Column Start Address for Page Addressing Mode Set the lower nibble of the column start address register for Page Addressing Mode using X[3:0] as data bits. The initial display line register is reset to 0000b after RESET.

0 10~1F 0 0 0 1 X3 X2 X1 X0

Set Higher Column Start Address for Page Addressing Mode Set the higher nibble of the column start address register for Page Addressing Mode using X[3:0] as data bits. The initial display line register is reset to 0000b after RESET.

0 20 0 0 1 0 0 0 0 0 0 A[1:0]

A1 A0

Set Memory Addressing Mode A[1:0] = 00b, Horizontal Addressing Mode A[1:0] = 01b, Vertical Addressing Mode A[1:0] = 10b, Page Addressing Mode (RESET) A[1:0] = 11b, Invalid

0 21 0 0 1 0 0 0 0 1 0 A[6:0] * A6 A5 A4 A3 A2 A1 A0 0 B[6:0] * B6 B5 B4 B3 B2 B1 B0

Set Column Address Setup column start and end address A[6:0] : Column start address, range : 0-127d, (RESET=0d)

B[6:0]: Column end address, range : 0-127d, (RESET =127d)

| A[5:0] | + B[6:0] < 64 : central area scrolls |
| --- | --- |
| A[5:0] | + B[6:0] = 64 : bottom area scrolls |

```c
* 
* 
* 
* 
* 
* 
```

---

<!-- page: 31 -->

## 9 COMMAND TABLE

P 31/59 Sep 2007

Solomon Systech

3. Addressing Setting Command Table
D/C# Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 22 0 0 1 0 0 0 1 0 0 A[2:0]

A2 A1 A0 0 B[2:0]

B2 B1 B0

Set Page Address Setup page start and end address A[2:0] : Page start Address, range : 0-7d, (RESET = 0d) B[2:0] : Page end Address, range : 0-7d, (RESET = 7d)

0 B0~B7 1 0 1 1 0 X2 X1 X0

Set Page Start Address for Page Addressing Mode Set GDDRAM Page Start Address (PAGE0~PAGE7) for Page Addressing Mode using X[2:0].

4. Hardware Configuration (Panel resolution & layout related) Command Table
D/C# Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 40~7F 0 1 X5 X4 X3 X2 X1 X0

Set Display Start LineSet display RAM display start line register from 0-63 using X5X3X2X1X0. Display start line register is reset to 000000b during RESET.

0 A0/A1 1 0 1 0 0 0 0 X0

Set Segment Re-map A0h, X[0]=0b: column address 0 is mapped to SEG0 (RESET) A1h, X[0]=1b: column address 127 is mapped to SEG0

0 A8 1 0 1 0 1 0 0 0 0 A[5:0] * * A5 A4 A3 A2 A1 A0 Set Multiplex Ratio Set MUX ratio to N+1 MUX N=A[5:0] : from 16MUX to 64MUX, RESET= 111111b (i.e. 63d, 64MUX) A[5:0] from 0 to 14 are invalid entry.

0 C0/C8 1 1 0 0 X3 0 0 0

Set COM Output Scan Direction C0h, X[3]=0b: normal mode (RESET) Scan from COM0 to COM[N –1] C8h, X[3]=1b: remapped mode. Scan from COM[N-1] to COM0 Where N is the Multiplex ratio.

0 D3 1 1 0 1 0 0 1 1 0 A[5:0] * * A5 A4 A3 A2 A1 A0

Set Display Offset Set vertical shift by COM from 0d~63d The value is reset to 00h after RESET. 0 DA 1 1 0 1 1 0 1 0 0 A[5:4] 0 0 A5 A4 0 0 1 0

Set COM Pins Hardware Configuration A[4]=0b, Sequential COM pin configuration A[4]=1b(RESET), Alternative COM pin configuration

A[5]=0b(RESET), Disable COM Left/Right remap A[5]=1b, Enable COM Left/Right remap

```c
* 
* 
* 
* 
* 
```

```c
* 
* 
* 
* 
* 
```

---

<!-- page: 32 -->

## 9 COMMAND TABLE

Sep 2007 P 32/59 Rev 1.0 SSD1306

5. Timing & Driving Scheme Setting Command Table
D/C#Hex D7 D6 D5 D4 D3 D2 D1 D0 Command Description 0 D5 1 1 0 1 0 1 0 1 0 A[7:0] A7 A6 A5 A4 A3 A2 A1 A0

Set Display Clock Divide Ratio/Oscillator Frequency A[3:0] : Define the divide ratio (D) of the display clocks (DCLK): Divide ratio= A[3:0] + 1, RESET is 0000b (divide ratio = 1)

A[7:4] : Set the Oscillator Frequency, FOSC. Oscillator Frequency increases with the value of A[7:4] and vice versa. RESET is 1000b Range:0000b~1111b Frequency increases as setting value increases. 0 D9 1 1 0 1 1 0 0 1 0 A[7:0] A7 A6 A5 A4 A3 A2 A1 A0 Set Pre-charge Period A[3:0] : Phase 1 period of up to 15 DCLK clocks 0 is invalid entry (RESET=2h)

A[7:4] : Phase 2 period of up to 15 DCLK clocks 0 is invalid entry (RESET=2h ) 0 DB 1 1 0 1 1 0 1 1 0 A[6:4] 0 A6 A5 A4 0 0 0 0 Set VCOMH Deselect Level

A[6:4] Hex code V COMH deselect level 000b 00h ~ 0.65 x VCC 010b 20h ~ 0.77 x VCC (RESET) 011b 30h ~ 0.83 x VCC 0 E3 1 1 1 0 0 0 1 1

NOP Command for no operation

Note (1) “*” stands for “Don’t care”.

---

<!-- page: 33 -->

### 9.1 Data Read / Write

P 33/59 Sep 2007

Solomon Systech

Table 9-2 : Read Command Table Bit Pattern Command Description D7D6D5D4D3D2D1D0

Status Register Read

D[7] : Reserved D[6] : “1” for display OFF / “0” for display ON D[5] : Reserved D[4] : Reserved D[3] : Reserved D[2] : Reserved D[1] : Reserved D[0] : Reserved

Note (1) Patterns other than those given in the Command Table are prohibited to enter the chip as a command; as unexpected results can occur.

#### 9.1

Data Read / Write To read data from the GDDRAM, select HIGH for both the R/W# (WR#) pin and the D/C# pin for 6800- series parallel mode and select LOW for the E (RD#) pin and HIGH for the D/C# pin for 8080-series parallel mode. No data read is provided in serial mode operation. In normal data read mode the GDDRAM column address pointer will be increased automatically by one after each data read. Also, a dummy read is required before the first data read. To write data to the GDDRAM, select LOW for the R/W# (WR#) pin and HIGH for the D/C# pin for both 6800-series parallel mode and 8080-series parallel mode. The serial interface mode is always in write mode. The GDDRAM column address pointer will be increased automatically by one after each data write.

Table 9-3 : Address increment table (Automatic) D/C# R/W# (WR#) Comment Address Increment 0 0 Write Command No 0 1 Read Status No 1 0 Write Data Yes 1 1 Read Data Yes

---

<!-- page: 34 -->

#### 10.1.3 Set Memory Addressing Mode (20h)

Sep 2007 P 34/59 Rev 1.0 SSD1306

#### 10 COMMAND DESCRIPTIONS

10.1 Fundamental Command
10.1.1 Set Lower Column Start Address for Page Addressing Mode (00h~0Fh) This command specifies the lower nibble of the 8-bit column start address for the display data RAM under Page Addressing Mode. The column address will be incremented by each data access. Please refer to Section Table 9-1 and Section 10.1.3 for details.
10.1.2 Set Higher Column Start Address for Page Addressing Mode (10h~1Fh) This command specifies the higher nibble of the 8-bit column start address for the display data RAM under Page Addressing Mode. The column address will be incremented by each data access. Please refer to Section Table 9-1 and Section 10.1.3 for details.
10.1.3 Set Memory Addressing Mode (20h) There are 3 different memory addressing mode in SSD1306: page addressing mode, horizontal addressing mode and vertical addressing mode. This command sets the way of memory addressing into one of the above three modes. In there, “COL” means the graphic display data RAM column.

Page addressing mode (A[1:0]=10xb) In page addressing mode, after the display RAM is read/written, the column address pointer is increased automatically by 1. If the column address pointer reaches column end address, the column address pointer is reset to column start address and page address pointer is not changed. Users have to set the new page and column addresses in order to access the next page RAM content The sequence of movement of the PAGE and column address point for page addressing mode is shown in Figure 10-1. Figure 10-1 : Address Pointer Movement of Page addressing mode

COL0 COL 1 ….. COL 126 COL 127 PAGE0

PAGE1

:::::: PAGE6

PAGE7

In normal display data RAM read or write and page addressing mode, the following steps are required to define the starting RAM access pointer location: • Set the page start address of the target display location by command B0h to B7h. • Set the lower start column address of pointer by command 00h~0Fh. • Set the upper start column address of pointer by command 10h~1Fh. For example, if the page address is set to B2h, lower column address is 03h and upper column address is 00h, then that means the starting column is SEG3 of PAGE2. The RAM access pointer is located as shown in Figure 10-2. The input data byte will be written into RAM position of column 3. Figure 10-2 : Example of GDDRAM access pointer setting in Page Addressing Mode (No row and column- remapping)

#### LSB D0

MSB D7 Each lattice represents one bit of image data.................... PAGE2 (Starting page) COM16 COM17::::: COM23 SEG0 SEG3 (Starting column) SEG127 RAM access pointer

![Figure 10-1. 
Figure 10-1 : Address Pointer Movement of Page addressing mode](../figures/images/ba2b1cc2fc359451_figure_034_001.png)

**Figure 10-1. 
Figure 10-1 : Address Pointer Movement of Page addressing mode**

![Figure 10-2.  The input data byte will be written into RAM position of column 3.](../figures/images/ba2b1cc2fc359451_figure_034_002.png)

**Figure 10-2.  The input data byte will be written into RAM position of column 3.**

![Figure 10-2 : Example of GDDRAM access pointer setting in Page Addressing Mode (No row and c](../figures/images/ba2b1cc2fc359451_figure_034_003.png)

**Figure 10-2 : Example of GDDRAM access pointer setting in Page Addressing Mode (No row and c**

---

<!-- page: 35 -->

#### 10.1.4 Set Column Address (21h)

P 35/59 Sep 2007

Solomon Systech

Horizontal addressing mode (A[1:0]=00b) In horizontal addressing mode, after the display RAM is read/written, the column address pointer is increased

page and column address point for horizontal addressing mode is shown in Figure 10-3. When both column and page address pointers reach the end address, the pointers are reset to column start address and page start address (Dotted line in Figure 10-3.)

Figure 10-3 : Address Pointer Movement of Horizontal addressing mode

COL0 COL 1 ….. COL 126 COL 127 PAGE0

PAGE1

:::::: PAGE6

PAGE7

Vertical addressing mode: (A[1:0]=01b) In vertical addressing mode, after the display RAM is read/written, the page address pointer is increased automatically by 1. If the page address pointer reaches the page end address, the page address pointer is reset to page start address and column address pointer is increased by 1. The sequence of movement of the page and column address point for vertical addressing mode is shown in Figure 10-4. When both column and page address pointers reach the end address, the pointers are reset to column start address and page start address (Dotted line in Figure 10-4.)

Figure 10-4 : Address Pointer Movement of Vertical addressing mode

COL0 COL 1 ….. COL 126 COL 127 PAGE0

…..

PAGE1

…..

:

:

PAGE6

…..

PAGE7

…..

In normal display data RAM read or write and horizontal / vertical addressing mode, the following steps are required to define the RAM access pointer location: • Set the column start and end address of the target display location by command 21h. • Set the page start and end address of the target display location by command 22h. Example is shown in Figure 10-5.

#### 10.1.4 Set Column Address (21h)

This triple byte command specifies column start address and end address of the display data RAM. This

enabled by command 20h, after finishing read/write one column data, it is incremented automatically to the next column address. Whenever the column address pointer finishes accessing the end column address, it is reset back to start column address and the row address is incremented to the next row.

| automatically by 1. | If the column address pointer reaches column end address, the column address pointer is |
| --- | --- |
| reset to column start address and page address pointer is increased by 1. | The sequence of movement of the |

| command also sets the column address pointer to column start address. | This pointer is used to define the |
| --- | --- |
| current read/write column address in graphic display data RAM. | If horizontal address increment mode is |

![Figure 10-3. When both column](../figures/images/ba2b1cc2fc359451_figure_035_001.png)

**Figure 10-3. When both column**

![Figure 10-3.)](../figures/images/ba2b1cc2fc359451_figure_035_002.png)

**Figure 10-3.)**

![Figure 10-3 : Address Pointer Movement of Horizontal addressing mode](../figures/images/ba2b1cc2fc359451_figure_035_003.png)

**Figure 10-3 : Address Pointer Movement of Horizontal addressing mode**

![Figure 10-4. When both column and page](../figures/images/ba2b1cc2fc359451_figure_035_004.png)

**Figure 10-4. When both column and page**

![Figure 10-4.)](../figures/images/ba2b1cc2fc359451_figure_035_005.png)

**Figure 10-4.)**

![Figure 10-4 : Address Pointer Movement of Vertical addressing mode](../figures/images/ba2b1cc2fc359451_figure_035_006.png)

**Figure 10-4 : Address Pointer Movement of Vertical addressing mode**

![Figure 10-5. 
 
10.1.4 Set Column Address (21h)](../figures/images/ba2b1cc2fc359451_figure_035_007.png)

**Figure 10-5. 
 
10.1.4 Set Column Address (21h)**

---

<!-- page: 36 -->

#### 10.1.8 Set Segment Re-map (A0h/A1h)

Sep 2007 P 36/59 Rev 1.0 SSD1306

#### 10.1.5 Set Page Address (22h)

This triple byte command specifies page start address and end address of the display data RAM. This command also sets the page address pointer to page start address. This pointer is used to define the current read/write page address in graphic display data RAM. If vertical address increment mode is enabled by command 20h, after finishing read/write one page data, it is incremented automatically to the next page address. Whenever the page address pointer finishes accessing the end page address, it is reset back to start page address.

The figure below shows the way of column and page address pointer movement through the example: column start address is set to 2 and column end address is set to 125, page start address is set to 1 and page end address is set to 6; Horizontal address increment mode is enabled by command 20h. In this case, the graphic display data RAM column accessible range is from column 2 to column 125 and from page 1 to page 6 only. In addition, the column address pointer is set to 2 and page address pointer is set to 1. After finishing read/write one pixel of data, the column address is increased automatically by 1 to access the next RAM location for next read/write operation (solid line in Figure 10-5). Whenever the column address pointer finishes accessing the end column 125, it is reset back to column 2 and page address is automatically increased by 1 (solid line in Figure 10-5). While the end page 6 and end column 125 RAM location is accessed, the page address is reset back to 1 and the column address is reset back to 2 (dotted line in Figure 10-5). . Figure 10-5 : Example of Column and Row Address Pointer Movement

Col 0 Col 1 Col 2 ….. ……. Col 125 Col 126 Col 127 PAGE0

PAGE1

:

:

PAGE6

PAGE7

:

#### 10.1.6 Set Display Start Line (40h~7Fh)

This command sets the Display Start Line register to determine starting address of display RAM, by selecting a value from 0 to 63. With value equal to 0, RAM row 0 is mapped to COM0. With value equal to 1, RAM row 1 is mapped to COM0 and so on.

Refer to Table 10-1 for more illustrations.

#### 10.1.7 Set Contrast Control for BANK0 (81h)

This command sets the Contrast Setting of the display. The chip has 256 contrast steps from 00h to FFh. The segment output current increases as the contrast step value increases.

#### 10.1.8 Set Segment Re-map (A0h/A1h)

This command changes the mapping between the display data column address and the segment driver. It allows flexibility in OLED module design. Please refer to Table 9-1.

This command only affects subsequent data input. Data already stored in GDDRAM will have no changes.

![Figure 10-5).  Whenever the column address pointer](../figures/images/ba2b1cc2fc359451_figure_036_001.png)

**Figure 10-5).  Whenever the column address pointer**

![Figure 10-5).  While the end page 6 and end column 125 RAM location is](../figures/images/ba2b1cc2fc359451_figure_036_002.png)

**Figure 10-5).  While the end page 6 and end column 125 RAM location is**

![Figure 
10-5).  .](../figures/images/ba2b1cc2fc359451_figure_036_003.png)

**Figure 
10-5).  .**

![Figure 10-5 : Example of Column and Row Address Pointer Movement](../figures/images/ba2b1cc2fc359451_figure_036_004.png)

**Figure 10-5 : Example of Column and Row Address Pointer Movement**

---

<!-- page: 37 -->

#### 10.1.15 Set Display Offset (D3h)

P 37/59 Sep 2007

Solomon Systech

#### 10.1.9 Entire Display ON (A4h/A5h)

A4h command enable display outputs according to the GDDRAM contents. If A5h command is issued, then by using A4h command, the display will resume to the GDDRAM contents. In other words, A4h command resumes the display from entire display “ON” stage. A5h command forces the entire display to be “ON”, regardless of the contents of the display data RAM.

#### 10.1.10 Set Normal/Inverse Display (A6h/A7h)

This command sets the display to be either normal or inverse. In normal display a RAM data of 1 indicates an “ON” pixel while in inverse display a RAM data of 0 indicates an “ON” pixel.

#### 10.1.11 Set Multiplex Ratio (A8h)

This command switches the default 63 multiplex mode to any multiplex ratio, ranging from 16 to 63. The output pads COM0~COM63 will be switched to the corresponding COM signal.

#### 10.1.12 Set Display ON/OFF (AEh/AFh)

These single byte commands are used to turn the OLED panel display ON or OFF. When the display is ON, the selected circuits by Set Master Configuration command will be turned ON. When the display is OFF, those circuits will be turned OFF and the segment and common output are in high impedance state. These commands set the display to one of the two states: o AEh : Display OFF o AFh : Display ON

Figure 10-6 :Transition between different modes

#### 10.1.13 Set Page Start Address for Page Addressing Mode (B0h~B7h)

This command positions the page start address from 0 to 7 in GDDRAM under Page Addressing Mode. Please refer to Table 9-1 and Section 10.1.3 for details.

#### 10.1.14 Set COM Output Scan Direction (C0h/C8h)

This command sets the scan direction of the COM output, allowing layout flexibility in the OLED module design. Additionally, the display will show once this command is issued. For example, if this command is sent during normal display then the graphic display will be vertically flipped immediately. Please refer to Table 10-3 for details.

#### 10.1.15 Set Display Offset (D3h)

This is a double byte command. The second command specifies the mapping of the display start line to one of COM0~COM63 (assuming that COM0 is the display start line then the display start line register is equal to 0).

For example, to move the COM16 towards the COM0 direction by 16 lines the 6-bit data in the second byte should be given as 010000b. To move in the opposite direction by 16 lines the 6-bit data should be given by 64 – 16, so the second byte would be 100000b. The following two tables (Table 10-1, Table 10-2) show the example of setting the command C0h/C8h and D3h.

Normal mode Sleep mode AFh AEh

![Figure 10-6 :Transition between different modes](../figures/images/ba2b1cc2fc359451_figure_037_001.png)

**Figure 10-6 :Transition between different modes**

---

<!-- page: 38 -->

#### 10.1.15 Set Display Offset (D3h)

##### Sep 2007

P 38/59 Rev 1.0 SSD1306

##### Table 10-1 : Example of Set Display Offset and Display Start Line with no Remap

Set MUX ratio(A8h) COM Normal / Remapped (C0h / C8h) Display offset (D3h) Display start line (40h - 7Fh) COM0 Row0 RAM0 Row8 RAM8 Row0 RAM8 Row0 RAM0 Row8 RAM8 Row0 RAM8 COM1 Row1 RAM1 Row9 RAM9 Row1 RAM9 Row1 RAM1 Row9 RAM9 Row1 RAM9 COM2 Row2 RAM2 Row10 RAM10 Row2 RAM10 Row2 RAM2 Row10 RAM10 Row2 RAM10 COM3 Row3 RAM3 Row11 RAM11 Row3 RAM11 Row3 RAM3 Row11 RAM11 Row3 RAM11 COM4 Row4 RAM4 Row12 RAM12 Row4 RAM12 Row4 RAM4 Row12 RAM12 Row4 RAM12 COM5 Row5 RAM5 Row13 RAM13 Row5 RAM13 Row5 RAM5 Row13 RAM13 Row5 RAM13 COM6 Row6 RAM6 Row14 RAM14 Row6 RAM14 Row6 RAM6 Row14 RAM14 Row6 RAM14 COM7 Row7 RAM7 Row15 RAM15 Row7 RAM15 Row7 RAM7 Row15 RAM15 Row7 RAM15 COM8 Row8 RAM8 Row16 RAM16 Row8 RAM16 Row8 RAM8 Row16 RAM16 Row8 RAM16 COM9 Row9 RAM9 Row17 RAM17 Row9 RAM17 Row9 RAM9 Row17 RAM17 Row9 RAM17 COM10 Row10 RAM10 Row18 RAM18 Row10 RAM18 Row10 RAM10 Row18 RAM18 Row10 RAM18 COM11 Row11 RAM11 Row19 RAM19 Row11 RAM19 Row11 RAM11 Row19 RAM19 Row11 RAM19 COM12 Row12 RAM12 Row20 RAM20 Row12 RAM20 Row12 RAM12 Row20 RAM20 Row12 RAM20 COM13 Row13 RAM13 Row21 RAM21 Row13 RAM21 Row13 RAM13 Row21 RAM21 Row13 RAM21 COM14 Row14 RAM14 Row22 RAM22 Row14 RAM22 Row14 RAM14 Row22 RAM22 Row14 RAM22 COM15 Row15 RAM15 Row23 RAM23 Row15 RAM23 Row15 RAM15 Row23 RAM23 Row15 RAM23 COM16 Row16 RAM16 Row24 RAM24 Row16 RAM24 Row16 RAM16 Row24 RAM24 Row16 RAM24 COM17 Row17 RAM17 Row25 RAM25 Row17 RAM25 Row17 RAM17 Row25 RAM25 Row17 RAM25 COM18 Row18 RAM18 Row26 RAM26 Row18 RAM26 Row18 RAM18 Row26 RAM26 Row18 RAM26 COM19 Row19 RAM19 Row27 RAM27 Row19 RAM27 Row19 RAM19 Row27 RAM27 Row19 RAM27 COM20 Row20 RAM20 Row28 RAM28 Row20 RAM28 Row20 RAM20 Row28 RAM28 Row20 RAM28 COM21 Row21 RAM21 Row29 RAM29 Row21 RAM29 Row21 RAM21 Row29 RAM29 Row21 RAM29 COM22 Row22 RAM22 Row30 RAM30 Row22 RAM30 Row22 RAM22 Row30 RAM30 Row22 RAM30 COM23 Row23 RAM23 Row31 RAM31 Row23 RAM31 Row23 RAM23 Row31 RAM31 Row23 RAM31 COM24 Row24 RAM24 Row32 RAM32 Row24 RAM32 Row24 RAM24 Row32 RAM32 Row24 RAM32 COM25 Row25 RAM25 Row33 RAM33 Row25 RAM33 Row25 RAM25 Row33 RAM33 Row25 RAM33 COM26 Row26 RAM26 Row34 RAM34 Row26 RAM34 Row26 RAM26 Row34 RAM34 Row26 RAM34 COM27 Row27 RAM27 Row35 RAM35 Row27 RAM35 Row27 RAM27 Row35 RAM35 Row27 RAM35 COM28 Row28 RAM28 Row36 RAM36 Row28 RAM36 Row28 RAM28 Row36 RAM36 Row28 RAM36 COM29 Row29 RAM29 Row37 RAM37 Row29 RAM37 Row29 RAM29 Row37 RAM37 Row29 RAM37 COM30 Row30 RAM30 Row38 RAM38 Row30 RAM38 Row30 RAM30 Row38 RAM38 Row30 RAM38 COM31 Row31 RAM31 Row39 RAM39 Row31 RAM39 Row31 RAM31 Row39 RAM39 Row31 RAM39 COM32 Row32 RAM32 Row40 RAM40 Row32 RAM40 Row32 RAM32 Row40 RAM40 Row32 RAM40 COM33 Row33 RAM33 Row41 RAM41 Row33 RAM41 Row33 RAM33 Row41 RAM41 Row33 RAM41 COM34 Row34 RAM34 Row42 RAM42 Row34 RAM42 Row34 RAM34 Row42 RAM42 Row34 RAM42 COM35 Row35 RAM35 Row43 RAM43 Row35 RAM43 Row35 RAM35 Row43 RAM43 Row35 RAM43 COM36 Row36 RAM36 Row44 RAM44 Row36 RAM44 Row36 RAM36 Row44 RAM44 Row36 RAM44 COM37 Row37 RAM37 Row45 RAM45 Row37 RAM45 Row37 RAM37 Row45 RAM45 Row37 RAM45 COM38 Row38 RAM38 Row46 RAM46 Row38 RAM46 Row38 RAM38 Row46 RAM46 Row38 RAM46 COM39 Row39 RAM39 Row47 RAM47 Row39 RAM47 Row39 RAM39 Row47 RAM47 Row39 RAM47 COM40 Row40 RAM40 Row48 RAM48 Row40 RAM48 Row40 RAM40 Row48 RAM48 Row40 RAM48 COM41 Row41 RAM41 Row49 RAM49 Row41 RAM49 Row41 RAM41 Row49 RAM49 Row41 RAM49 COM42 Row42 RAM42 Row50 RAM50 Row42 RAM50 Row42 RAM42 Row50 RAM50 Row42 RAM50 COM43 Row43 RAM43 Row51 RAM51 Row43 RAM51 Row43 RAM43 Row51 RAM51 Row43 RAM51 COM44 Row44 RAM44 Row52 RAM52 Row44 RAM52 Row44 RAM44 Row52 RAM52 Row44 RAM52 COM45 Row45 RAM45 Row53 RAM53 Row45 RAM53 Row45 RAM45 Row53 RAM53 Row45 RAM53 COM46 Row46 RAM46 Row54 RAM54 Row46 RAM54 Row46 RAM46 Row54 RAM54 Row46 RAM54 COM47 Row47 RAM47 Row55 RAM55 Row47 RAM55 Row47 RAM47 Row55 RAM55 Row47 RAM55 COM48 Row48 RAM48 Row56 RAM56 Row48 RAM56 Row48 RAM48 - - Row48 RAM56 COM49 Row49 RAM49 Row57 RAM57 Row49 RAM57 Row49 RAM49 - - Row49 RAM57 COM50 Row50 RAM50 Row58 RAM58 Row50 RAM58 Row50 RAM50 - - Row50 RAM58 COM51 Row51 RAM51 Row59 RAM59 Row51 RAM59 Row51 RAM51 - - Row51 RAM59 COM52 Row52 RAM52 Row60 RAM60 Row52 RAM60 Row52 RAM52 - - Row52 RAM60 COM53 Row53 RAM53 Row61 RAM61 Row53 RAM61 Row53 RAM53 - - Row53 RAM61 COM54 Row54 RAM54 Row62 RAM62 Row54 RAM62 Row54 RAM54 - - Row54 RAM62 COM55 Row55 RAM55 Row63 RAM63 Row55 RAM63 Row55 RAM55 - - Row55 RAM63 COM56 Row56 RAM56 Row0 RAM0 Row56 RAM0 - - Row0 RAM0 - - COM57 Row57 RAM57 Row1 RAM1 Row57 RAM1 - - Row1 RAM1 - - COM58 Row58 RAM58 Row2 RAM2 Row58 RAM2 - - Row2 RAM2 - - COM59 Row59 RAM59 Row3 RAM3 Row59 RAM3 - - Row3 RAM3 - - COM60 Row60 RAM60 Row4 RAM4 Row60 RAM4 - - Row4 RAM4 - - COM61 Row61 RAM61 Row5 RAM5 Row61 RAM5 - - Row5 RAM5 - - COM62 Row62 RAM62 Row6 RAM6 Row62 RAM6 - - Row6 RAM6 - - COM63 Row63 RAM63 Row7 RAM7 Row63 RAM7 - - Row7 RAM7 - - Display examples (e) (f) (a) (b) (c) (d) 0 8 0 0 0 8 56 56 56 Normal Normal Normal 64 Normal 0 8 Output Hardware pin name 0 0 Normal 64 64 Normal 8 0 (a) (b) (d) (c) (e) (f) (RAM)

---

<!-- page: 39 -->

#### 10.1.15 Set Display Offset (D3h)

##### P 39/59

Sep 2007

##### Solomon Systech

##### Table 10-2 :Example of Set Display Offset and Display Start Line with Remap

##### (a)

(b) (d) (c) (e) (f) (g) (RAM) Set MUX ratio(A8h) COM Normal / Remapped (C0h / C8h) Display offset (D3h) Display start line (40h - 7Fh) COM0 Row 63 RAM63 Row 7 RAM7 Row 63 RAM7 Row 47 RAM47 - - Row 47 RAM7 - - COM1 Row 62 RAM62 Row 6 RAM6 Row 62 RAM6 Row 46 RAM46 - - Row 46 RAM6 - - COM2 Row 61 RAM61 Row 5 RAM5 Row 61 RAM5 Row 45 RAM45 - - Row 45 RAM5 - - COM3 Row 60 RAM60 Row 4 RAM4 Row 60 RAM4 Row 44 RAM44 - - Row 44 RAM4 - - COM4 Row 59 RAM59 Row 3 RAM3 Row 59 RAM3 Row 43 RAM43 - - Row 43 RAM3 - - COM5 Row 58 RAM58 Row 2 RAM2 Row 58 RAM2 Row 42 RAM42 - - Row 42 RAM2 - - COM6 Row 57 RAM57 Row 1 RAM1 Row 57 RAM1 Row 41 RAM41 - - Row 41 RAM1 - - COM7 Row 56 RAM56 Row 0 RAM0 Row 56 RAM0 Row 40 RAM40 - - Row 40 RAM0 - - COM8 Row 55 RAM55 Row 63 RAM63 Row 55 RAM63 Row 39 RAM39 Row 47 RAM47 Row 39 RAM47 Row 47 RAM63 COM9 Row 54 RAM54 Row 62 RAM62 Row 54 RAM62 Row 38 RAM38 Row 46 RAM46 Row 38 RAM46 Row 46 RAM62 COM10 Row 53 RAM53 Row 61 RAM61 Row 53 RAM61 Row 37 RAM37 Row 45 RAM45 Row 37 RAM45 Row 45 RAM61 COM11 Row 52 RAM52 Row 60 RAM60 Row 52 RAM60 Row 36 RAM36 Row 44 RAM44 Row 36 RAM44 Row 44 RAM60 COM12 Row 51 RAM51 Row 59 RAM59 Row 51 RAM59 Row 35 RAM35 Row 43 RAM43 Row 35 RAM43 Row 43 RAM59 COM13 Row 50 RAM50 Row 58 RAM58 Row 50 RAM58 Row 34 RAM34 Row 42 RAM42 Row 34 RAM42 Row 42 RAM58 COM14 Row 49 RAM49 Row 57 RAM57 Row 49 RAM57 Row 33 RAM33 Row 41 RAM41 Row 33 RAM41 Row 41 RAM57 COM15 Row 48 RAM48 Row 56 RAM56 Row 48 RAM56 Row 32 RAM32 Row 40 RAM40 Row 32 RAM40 Row 40 RAM56 COM16 Row 47 RAM47 Row 55 RAM55 Row 47 RAM55 Row 31 RAM31 Row 39 RAM39 Row 31 RAM39 Row 39 RAM55 COM17 Row 46 RAM46 Row 54 RAM54 Row 46 RAM54 Row 30 RAM30 Row 38 RAM38 Row 30 RAM38 Row 38 RAM54 COM18 Row 45 RAM45 Row 53 RAM53 Row 45 RAM53 Row 29 RAM29 Row 37 RAM37 Row 29 RAM37 Row 37 RAM53 COM19 Row 44 RAM44 Row 52 RAM52 Row 44 RAM52 Row 28 RAM28 Row 36 RAM36 Row 28 RAM36 Row 36 RAM52 COM20 Row 43 RAM43 Row 51 RAM51 Row 43 RAM51 Row 27 RAM27 Row 35 RAM35 Row 27 RAM35 Row 35 RAM51 COM21 Row 42 RAM42 Row 50 RAM50 Row 42 RAM50 Row 26 RAM26 Row 34 RAM34 Row 26 RAM34 Row 34 RAM50 COM22 Row 41 RAM41 Row 49 RAM49 Row 41 RAM49 Row 25 RAM25 Row 33 RAM33 Row 25 RAM33 Row 33 RAM49 COM23 Row 40 RAM40 Row 48 RAM48 Row 40 RAM48 Row 24 RAM24 Row 32 RAM32 Row 24 RAM32 Row 32 RAM48 COM24 Row 39 RAM39 Row 47 RAM47 Row 39 RAM47 Row 23 RAM23 Row 31 RAM31 Row 23 RAM31 Row 31 RAM47 COM25 Row 38 RAM38 Row 46 RAM46 Row 38 RAM46 Row 22 RAM22 Row 30 RAM30 Row 22 RAM30 Row 30 RAM46 COM26 Row 37 RAM37 Row 45 RAM45 Row 37 RAM45 Row 21 RAM21 Row 29 RAM29 Row 21 RAM29 Row 29 RAM45 COM27 Row 36 RAM36 Row 44 RAM44 Row 36 RAM44 Row 20 RAM20 Row 28 RAM28 Row 20 RAM28 Row 28 RAM44 COM28 Row 35 RAM35 Row 43 RAM43 Row 35 RAM43 Row 19 RAM19 Row 27 RAM27 Row 19 RAM27 Row 27 RAM43 COM29 Row 34 RAM34 Row 42 RAM42 Row 34 RAM42 Row 18 RAM18 Row 26 RAM26 Row 18 RAM26 Row 26 RAM42 COM30 Row 33 RAM33 Row 41 RAM41 Row 33 RAM41 Row 17 RAM17 Row 25 RAM25 Row 17 RAM25 Row 25 RAM41 COM31 Row 32 RAM32 Row 40 RAM40 Row 32 RAM40 Row 16 RAM16 Row 24 RAM24 Row 16 RAM24 Row 24 RAM40 COM32 Row 31 RAM31 Row 39 RAM39 Row 31 RAM39 Row 15 RAM15 Row 23 RAM23 Row 15 RAM23 Row 23 RAM39 COM33 Row 30 RAM30 Row 38 RAM38 Row 30 RAM38 Row 14 RAM14 Row 22 RAM22 Row 14 RAM22 Row 22 RAM38 COM34 Row 29 RAM29 Row 37 RAM37 Row 29 RAM37 Row 13 RAM13 Row 21 RAM21 Row 13 RAM21 Row 21 RAM37 COM35 Row 28 RAM28 Row 36 RAM36 Row 28 RAM36 Row 12 RAM12 Row 20 RAM20 Row 12 RAM20 Row 20 RAM36 COM36 Row 27 RAM27 Row 35 RAM35 Row 27 RAM35 Row 11 RAM11 Row 19 RAM19 Row 11 RAM19 Row 19 RAM35 COM37 Row 26 RAM26 Row 34 RAM34 Row 26 RAM34 Row 10 RAM10 Row 18 RAM18 Row 10 RAM18 Row 18 RAM34 COM38 Row 25 RAM25 Row 33 RAM33 Row 25 RAM33 Row 9 RAM9 Row 17 RAM17 Row 9 RAM17 Row 17 RAM33 COM39 Row 24 RAM24 Row 32 RAM32 Row 24 RAM32 Row 8 RAM8 Row 16 RAM16 Row 8 RAM16 Row 16 RAM32 COM40 Row 23 RAM23 Row 31 RAM31 Row 23 RAM31 Row 7 RAM7 Row 15 RAM15 Row 7 RAM15 Row 15 RAM31 COM41 Row 22 RAM22 Row 30 RAM30 Row 22 RAM30 Row 6 RAM6 Row 14 RAM14 Row 6 RAM14 Row 14 RAM30 COM42 Row 21 RAM21 Row 29 RAM29 Row 21 RAM29 Row 5 RAM5 Row 13 RAM13 Row 5 RAM13 Row 13 RAM29 COM43 Row 20 RAM20 Row 28 RAM28 Row 20 RAM28 Row 4 RAM4 Row 12 RAM12 Row 4 RAM12 Row 12 RAM28 COM44 Row 19 RAM19 Row 27 RAM27 Row 19 RAM27 Row 3 RAM3 Row 11 RAM11 Row 3 RAM11 Row 11 RAM27 COM45 Row 18 RAM18 Row 26 RAM26 Row 18 RAM26 Row 2 RAM2 Row 10 RAM10 Row 2 RAM10 Row 10 RAM26 COM46 Row 17 RAM17 Row 25 RAM25 Row 17 RAM25 Row 1 RAM1 Row 9 RAM9 Row 1 RAM9 Row 9 RAM25 COM47 Row 16 RAM16 Row 24 RAM24 Row 16 RAM24 Row 0 RAM0 Row 8 RAM8 Row 0 RAM8 Row 8 RAM24 COM48 Row 15 RAM15 Row 23 RAM23 Row 15 RAM23 - - Row 7 RAM7 - - Row 7 RAM23 COM49 Row 14 RAM14 Row 22 RAM22 Row 14 RAM22 - - Row 6 RAM6 - - Row 6 RAM22 COM50 Row 13 RAM13 Row 21 RAM21 Row 13 RAM21 - - Row 5 RAM5 - - Row 5 RAM21 COM51 Row 12 RAM12 Row 20 RAM20 Row 12 RAM20 - - Row 4 RAM4 - - Row 4 RAM20 COM52 Row 11 RAM11 Row 19 RAM19 Row 11 RAM19 - - Row 3 RAM3 - - Row 3 RAM19 COM53 Row 10 RAM10 Row 18 RAM18 Row 10 RAM18 - - Row 2 RAM2 - - Row 2 RAM18 COM54 Row 9 RAM9 Row 17 RAM17 Row 9 RAM17 - - Row 1 RAM1 - - Row 1 RAM17 COM55 Row 8 RAM8 Row 16 RAM16 Row 8 RAM16 - - Row 0 RAM0 - - Row 0 RAM16 COM56 Row 7 RAM7 Row 15 RAM15 Row 7 RAM15 - - - - - - - - COM57 Row 6 RAM6 Row 14 RAM14 Row 6 RAM14 - - - - - - - - COM58 Row 5 RAM5 Row 13 RAM13 Row 5 RAM13 - - - - - - - - COM59 Row 4 RAM4 Row 12 RAM12 Row 4 RAM12 - - - - - - - - COM60 Row 3 RAM3 Row 11 RAM11 Row 3 RAM11 - - - - - - - - COM61 Row 2 RAM2 Row 10 RAM10 Row 2 RAM10 - - - - - - - - COM62 Row 1 RAM1 Row 9 RAM9 Row 1 RAM9 - - - - - - - - COM63 Row 0 RAM0 Row 8 RAM8 Row 0 RAM8 - - - - - - - - Display examples (e) (f) (g) (a) (b) (c) (d) Hardw are pin name Output 64 64 64 Remap Remap Remap 0 8 0 0 0 8 48 Remap 0 0 48 48 Remap Remap 8 0 0 8 48 Remap 8 16

---

<!-- page: 40 -->

#### 10.1.18 Set COM Pins Hardware Configuration (DAh)

Sep 2007 P 40/59 Rev 1.0 SSD1306

#### 10.1.16 Set Display Clock Divide Ratio/ Oscillator Frequency (D5h)

This command consists of two functions:

• Display Clock Divide Ratio (D)(A[3:0])

• Oscillator Frequency (A[7:4])

1000b.
10.1.17 Set Pre-charge Period (D9h) This command is used to set the duration of the pre-charge period. The interval is counted in number of DCLK, where RESET equals 2 DCLKs.

#### 10.1.18 Set COM Pins Hardware Configuration (DAh)

This command sets the COM signals pin configuration to match the OLED panel hardware layout. The table below shows the COM pin configuration under different conditions (for MUX ratio =64): Table 10-3 : COM Pins Hardware Configuration Conditions COM pins Configurations 1 Sequential COM pin configuration (DAh A[4] =0) COM output Scan direction: from COM0 to COM63 (C0h) Disable COM Left/Right remap (DAh A[5] =0)

2 Sequential COM pin configuration (DAh A[4] =0) COM output Scan direction: from COM0 to COM63 (C0h) Enable COM Left/Right remap (DAh A[5] =1)

128 x 64 ROW32 ROW63 ROW0 ROW31 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM63 COM32

128x 64 ROW0 ROW31 ROW32 ROW63 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM31 COM32 COM63

| Set the divide ratio to generate DCLK (Display Clock) from CLK. | The divide ratio is from 1 to 16, |
| --- | --- |
| with reset value = 1. | Please refer to section 8.3 for the details relationship of DCLK and CLK. |

| Program the oscillator frequency Fosc that is the source of CLK if CLS pin is pulled high. | The 4-bit |
| --- | --- |
| value results in 16 different frequency settings available as shown below. | The default setting is |

---

<!-- page: 41 -->

#### 10.1.18 Set COM Pins Hardware Configuration (DAh)

P 41/59 Sep 2007

Solomon Systech

##### Conditions

COM pins Configurations 3 Sequential COM pin configuration (DAh A[4] =0) COM output Scan direction: from COM63 to COM0 (C8h) Disable COM Left/Right remap (DAh A[5] =0)

4 Sequential COM pin configuration (DAh A[4] =0) COM output Scan direction: from COM63 to COM0 (C8h) Enable COM Left/Right remap (DAh A[5] =1)

5 Alternative COM pin configuration (DAh A[4] =1) COM output Scan direction: from COM0 to COM63 (C0h) Disable COM Left/Right remap (DAh A[5] =0)

##### 128 x 64

ROW0 ROW62 ROW1 ROW63 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM31 COM32 COM63 ROW61 COM62 ROW2 COM1

##### 128 x 64

ROW31 ROW0 ROW63 ROW32 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM31 COM63 COM32

##### 128 x 64

ROW63 ROW32 ROW31 ROW0 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM31 COM32 COM63

---

<!-- page: 42 -->

#### 10.1.18 Set COM Pins Hardware Configuration (DAh)

Sep 2007 P 42/59 Rev 1.0 SSD1306

##### Conditions

COM pins Configurations 6 Alternative COM pin configuration (DAh A[4] =1) COM output Scan direction: from COM0 to COM63 (C0h) Enable COM Left/Right remap (DAh A[5] =1)

7 Alternative COM pin configuration (DAh A[4] =1) COM output Scan direction: from COM63 to COM0(C8h) Disable COM Left/Right remap (DAh A[5] =0)

8 Alternative COM pin configuration (DAh A[4] =1) COM output Scan direction: from COM63 to COM0(C8h) Enable COM Left/Right remap (DAh A[5] =1)

##### 128 x 64

ROW61 ROW0 ROW63 ROW1 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM32 COM63 ROW2 COM33 ROW62 COM31 COM30

##### 128 x 64

ROW63 ROW1 ROW62 ROW0 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM31 COM32 COM63 ROW2 COM62 ROW61 COM1

##### 128 x 64

ROW2 ROW63 ROW0 ROW62 Pad 1,2,3,…->126 Gold Bumps face up SSD1306Z COM0 COM32 COM63 ROW61 COM33 ROW1 COM31 COM30

---

<!-- page: 43 -->

#### 10.1.21 Status register Read

P 43/59 Sep 2007

Solomon Systech

#### 10.1.19 Set VCOMH Deselect Level (DBh)

This command adjusts the VCOMH regulator output.

#### 10.1.20 NOP (E3h)

No Operation Command

parallel interface waveform). It allows the MCU to monitor the internal status of the chip. No status read is provided for serial mode.

| 10.1.21 | Status register Read |
| --- | --- |
| This command is issued by setting D/C# ON LOW during a data read (See Figure 13-1 to | Figure 13-2 for |

![Figure 13-1 to  Figure 13-2 for](../figures/images/ba2b1cc2fc359451_figure_043_001.png)

**Figure 13-1 to  Figure 13-2 for**

> 图像语义解析：
> 
> 本页为SSD1306 OLED驱动芯片的技术手册第43页，包含三个命令的简要描述。10.1.19节描述设置VCOMH取消选择电平命令(DBh)，用于调整VCOMH稳压器输出电压。10.1.20节为NOP空操作命令(E3h)。10.1.21节为状态寄存器读取命令，说明该命令仅在并行接口模式下通过将D/C#信号置为低电平来触发，使MCU能够读取芯片内部状态，而串行模式不支持此功能。页面底部包含文档标识信息。
> - 命令1_编号：10.1.19
> - 命令1_名称：Set VCOMH Deselect Level
> - 命令1_操作码：DBh
> - 命令1_功能：调整VCOMH稳压器输出
> - 命令2_编号：10.1.20
> - 命令2_名称：NOP
> - 命令2_操作码：E3h
> - 命令2_功能：无操作命令
> - 命令3_编号：10.1.21
> - 命令3_名称：Status register Read
> - 命令3_功能：通过在读数据期间将D/C#置低来发出该命令，允许MCU监控芯片内部状态
> - 命令3_限制：串行模式不提供状态读取
> - 文档型号：SSD1306
> - 版本：Rev 1.0
> - 页码：P 43/59
> - 日期：Sep 2007
> - 制造商：Solomon Systech

---

<!-- page: 44 -->

#### 10.2.1 Horizontal Scroll Setup (26h/27h)

Sep 2007 P 44/59 Rev 1.0 SSD1306

#### 10.2 Graphic Acceleration Command

10.2.1 Horizontal Scroll Setup (26h/27h)

This command consists of 5 consecutive bytes to set up the horizontal scroll parameters and determines the scrolling start page, end page and scrolling speed.

Before issuing this command the horizontal scroll must be deactivated (2Eh). Otherwise, RAM content may be corrupted.

The SSD1306 horizontal scroll is designed for 128 columns scrolling. The following two figures (Figure 10-7, Figure 10-8, Figure 10-9) show the examples of using the horizontal scroll:

Figure 10-7 : Horizontal scroll example: Scroll RIGHT by 1 column Original Setting SEG0 SEG1 SEG2 SEG3 SEG4 SEG5 … … … SEG122 SEG123 SEG124 SEG125 SEG126 SEG127 After one scroll step SEG127 SEG0 SEG1 SEG2 SEG3 SEG4 … … … SEG121 SEG122 SEG123 SEG124 SEG125 SEG126

Figure 10-8 : Horizontal scroll example: Scroll LEFT by 1 column Original Setting SEG0 SEG1 SEG2 SEG3 SEG4 SEG5 … … … SEG122 SEG123 SEG124 SEG125 SEG126 SEG127 After one scroll step SEG1 SEG2 SEG3 SEG4 SEG5 SEG6 … … … SEG123 SEG124 SEG125 SEG126 SEG127 SEG0

Figure 10-9 : Horizontal scrolling setup example

![Figure 10-7,](../figures/images/ba2b1cc2fc359451_figure_044_001.png)

**Figure 10-7,**

> 图像语义解析：
> 
> 本图展示了SSD1306 OLED控制器的水平滚动命令设置方法。图10-7演示了向右滚动1列的SEG映射变化：原始设置中SEG0-SEG127顺序排列，滚动一步后SEG127移到最左端，其余SEG依次右移。图10-8演示了向左滚动1列的SEG映射变化：滚动一步后SEG0移到最右端，其余SEG依次左移。图10-9给出了水平滚动的实际应用示例，显示SOLOMON SYSTECH标志在水平滚动前后的效果对比，并附有示例代码：使用26h命令设置向右水平滚动，00h为虚拟字节，05h定义起始页地址为PAGE5，00h设置每5帧滚动一步，07h定义结束页地址为PAGE7，最后用2Fh激活滚动。该命令由5个连续字节组成，用于设置滚动起始页、结束页和滚动速度；发送前必须先用2Eh命令停用水平滚动，否则RAM内容可能损坏。
> - command_bytes：5个连续字节
> - right_scroll_command：26h
> - left_scroll_command：27h
> - deactivate_command：2Eh
> - columns_supported：128列
> - example1_start_page：PAGE5
> - example1_end_page：PAGE7
> - example1_time_interval：5帧
> - example1_scroll_direction：向右水平滚动
> - example1_column_shift：1列

![Figure 10-8, Figure 10-9) show the examples of using the horizontal scroll:](../figures/images/ba2b1cc2fc359451_figure_044_002.png)

**Figure 10-8, Figure 10-9) show the examples of using the horizontal scroll:**

> 图像语义解析：
> 
> 本图展示了SSD1306 OLED控制器的水平滚动命令设置方法。图10-7演示了向右滚动1列的SEG映射变化：原始设置中SEG0-SEG127顺序排列，滚动一步后SEG127移到最左端，其余SEG依次右移。图10-8演示了向左滚动1列的SEG映射变化：滚动一步后SEG0移到最右端，其余SEG依次左移。图10-9给出了水平滚动的实际应用示例，显示SOLOMON SYSTECH标志在水平滚动前后的效果对比，并附有示例代码：使用26h命令设置向右水平滚动，00h为虚拟字节，05h定义起始页地址为PAGE5，00h设置每5帧滚动一步，07h定义结束页地址为PAGE7，最后用2Fh激活滚动。该命令由5个连续字节组成，用于设置滚动起始页、结束页和滚动速度；发送前必须先用2Eh命令停用水平滚动，否则RAM内容可能损坏。
> - command_bytes：5个连续字节
> - right_scroll_command：26h
> - left_scroll_command：27h
> - deactivate_command：2Eh
> - columns_supported：128列
> - example1_start_page：PAGE5
> - example1_end_page：PAGE7
> - example1_time_interval：5帧
> - example1_scroll_direction：向右水平滚动
> - example1_column_shift：1列

![Figure 10-7 : Horizontal scroll example: Scroll RIGHT by 1 column](../figures/images/ba2b1cc2fc359451_figure_044_003.png)

**Figure 10-7 : Horizontal scroll example: Scroll RIGHT by 1 column**

> 图像语义解析：
> 
> 本图展示了SSD1306 OLED控制器的水平滚动命令设置方法。图10-7演示了向右滚动1列的SEG映射变化：原始设置中SEG0-SEG127顺序排列，滚动一步后SEG127移到最左端，其余SEG依次右移。图10-8演示了向左滚动1列的SEG映射变化：滚动一步后SEG0移到最右端，其余SEG依次左移。图10-9给出了水平滚动的实际应用示例，显示SOLOMON SYSTECH标志在水平滚动前后的效果对比，并附有示例代码：使用26h命令设置向右水平滚动，00h为虚拟字节，05h定义起始页地址为PAGE5，00h设置每5帧滚动一步，07h定义结束页地址为PAGE7，最后用2Fh激活滚动。该命令由5个连续字节组成，用于设置滚动起始页、结束页和滚动速度；发送前必须先用2Eh命令停用水平滚动，否则RAM内容可能损坏。
> - command_bytes：5个连续字节
> - right_scroll_command：26h
> - left_scroll_command：27h
> - deactivate_command：2Eh
> - columns_supported：128列
> - example1_start_page：PAGE5
> - example1_end_page：PAGE7
> - example1_time_interval：5帧
> - example1_scroll_direction：向右水平滚动
> - example1_column_shift：1列

![Figure 10-8 : Horizontal scroll example: Scroll LEFT by 1 column](../figures/images/ba2b1cc2fc359451_figure_044_004.png)

**Figure 10-8 : Horizontal scroll example: Scroll LEFT by 1 column**

> 图像语义解析：
> 
> 本图展示了SSD1306 OLED控制器的水平滚动命令设置方法。图10-7演示了向右滚动1列的SEG映射变化：原始设置中SEG0-SEG127顺序排列，滚动一步后SEG127移到最左端，其余SEG依次右移。图10-8演示了向左滚动1列的SEG映射变化：滚动一步后SEG0移到最右端，其余SEG依次左移。图10-9给出了水平滚动的实际应用示例，显示SOLOMON SYSTECH标志在水平滚动前后的效果对比，并附有示例代码：使用26h命令设置向右水平滚动，00h为虚拟字节，05h定义起始页地址为PAGE5，00h设置每5帧滚动一步，07h定义结束页地址为PAGE7，最后用2Fh激活滚动。该命令由5个连续字节组成，用于设置滚动起始页、结束页和滚动速度；发送前必须先用2Eh命令停用水平滚动，否则RAM内容可能损坏。
> - command_bytes：5个连续字节
> - right_scroll_command：26h
> - left_scroll_command：27h
> - deactivate_command：2Eh
> - columns_supported：128列
> - example1_start_page：PAGE5
> - example1_end_page：PAGE7
> - example1_time_interval：5帧
> - example1_scroll_direction：向右水平滚动
> - example1_column_shift：1列

![Figure 10-9 : Horizontal scrolling setup example](../figures/images/ba2b1cc2fc359451_figure_044_005.png)

**Figure 10-9 : Horizontal scrolling setup example**

> 图像语义解析：
> 
> 本图展示了SSD1306 OLED控制器的水平滚动命令设置方法。图10-7演示了向右滚动1列的SEG映射变化：原始设置中SEG0-SEG127顺序排列，滚动一步后SEG127移到最左端，其余SEG依次右移。图10-8演示了向左滚动1列的SEG映射变化：滚动一步后SEG0移到最右端，其余SEG依次左移。图10-9给出了水平滚动的实际应用示例，显示SOLOMON SYSTECH标志在水平滚动前后的效果对比，并附有示例代码：使用26h命令设置向右水平滚动，00h为虚拟字节，05h定义起始页地址为PAGE5，00h设置每5帧滚动一步，07h定义结束页地址为PAGE7，最后用2Fh激活滚动。该命令由5个连续字节组成，用于设置滚动起始页、结束页和滚动速度；发送前必须先用2Eh命令停用水平滚动，否则RAM内容可能损坏。
> - command_bytes：5个连续字节
> - right_scroll_command：26h
> - left_scroll_command：27h
> - deactivate_command：2Eh
> - columns_supported：128列
> - example1_start_page：PAGE5
> - example1_end_page：PAGE7
> - example1_time_interval：5帧
> - example1_scroll_direction：向右水平滚动
> - example1_column_shift：1列

---

<!-- page: 45 -->

#### 10.2.2 Continuous Vertical and Horizontal Scroll Setup (29h/2Ah)

P 45/59 Sep 2007

Solomon Systech

#### 10.2.2 Continuous Vertical and Horizontal Scroll Setup (29h/2Ah)

This command consists of 6 consecutive bytes to set up the continuous vertical scroll parameters and determines the scrolling start page, end page, scrolling speed and vertical scrolling offset.

The bytes B[2:0], C[2:0] and D[2:0] of command 29h/2Ah are for the setting of the continuous horizontal scrolling. The byte E[5:0] is for the setting of the continuous vertical scrolling offset. All these bytes together are for the setting of continuous diagonal (horizontal + vertical) scrolling. If the vertical scrolling offset byte E[5:0] is set to zero, then only horizontal scrolling is performed (like command 26/27h).

Before issuing this command the scroll must be deactivated (2Eh). Otherwise, RAM content may be corrupted. The following figure (Figure 10-10 ) show the example of using the continuous vertical and horizontal scroll:

Figure 10-10 : Continuous Vertical and Horizontal scrolling setup example

![Figure 10-10 ) show the example of using the continuous vertical and](../figures/images/ba2b1cc2fc359451_figure_045_001.png)

**Figure 10-10 ) show the example of using the continuous vertical and**

> 图像语义解析：
> 
> 本图展示了 SSD1306 OLED 控制器中连续垂直和水平滚动（对角线滚动）的设置示例。左侧显示滚动开始前的原始画面，中间显示滚动开始后的画面快照，右侧提供完整的示例代码和参数说明。示例实现了全屏对角线滚动效果：水平方向每 6 帧向右移动 1 列，同时垂直方向每 6 帧向上移动 1 行。图中标注了滚动区域的关键参数：顶部固定区域行数为 0（上电复位值），滚动区域行数为 64（上电复位值），起始页地址和结束页地址定义了滚动范围。示例代码展示了 6 个连续字节的完整配置序列，最后通过 2Fh 命令激活滚动。
> - command_setup：29h/2Ah
> - command_activate：2Fh
> - command_deactivate：2Eh
> - dummy_byte：00h
> - start_page_address：PAGE0 (00h)
> - end_page_address：PAGE7 (07h)
> - time_interval：6 frames
> - vertical_scrolling_offset：1 row (01h)
> - top_fixed_area_rows：0 (POR)
> - scroll_area_rows：64 (POR)
> - horizontal_scroll_direction：right
> - total_consecutive_bytes：6

![Figure 10-10 : Continuous Vertical and Horizontal scrolling setup example](../figures/images/ba2b1cc2fc359451_figure_045_002.png)

**Figure 10-10 : Continuous Vertical and Horizontal scrolling setup example**

> 图像语义解析：
> 
> 本图展示了 SSD1306 OLED 控制器中连续垂直和水平滚动（对角线滚动）的设置示例。左侧显示滚动开始前的原始画面，中间显示滚动开始后的画面快照，右侧提供完整的示例代码和参数说明。示例实现了全屏对角线滚动效果：水平方向每 6 帧向右移动 1 列，同时垂直方向每 6 帧向上移动 1 行。图中标注了滚动区域的关键参数：顶部固定区域行数为 0（上电复位值），滚动区域行数为 64（上电复位值），起始页地址和结束页地址定义了滚动范围。示例代码展示了 6 个连续字节的完整配置序列，最后通过 2Fh 命令激活滚动。
> - command_setup：29h/2Ah
> - command_activate：2Fh
> - command_deactivate：2Eh
> - dummy_byte：00h
> - start_page_address：PAGE0 (00h)
> - end_page_address：PAGE7 (07h)
> - time_interval：6 frames
> - vertical_scrolling_offset：1 row (01h)
> - top_fixed_area_rows：0 (POR)
> - scroll_area_rows：64 (POR)
> - horizontal_scroll_direction：right
> - total_consecutive_bytes：6

---

<!-- page: 46 -->

#### 10.2.5 Set Vertical Scroll Area(A3h)

Sep 2007 P 46/59 Rev 1.0 SSD1306

#### 10.2.3 Deactivate Scroll (2Eh)

This command stops the motion of scrolling. After sending 2Eh command to deactivate the scrolling action, the ram data needs to be rewritten.

#### 10.2.4 Activate Scroll (2Fh)

This command starts the motion of scrolling and should only be issued after the scroll setup parameters have been defined by the scrolling setup commands :26h/27h/29h/2Ah . The setting in the last scrolling setup command overwrites the setting in the previous scrolling setup commands.

The following actions are prohibited after the scrolling is activated 1. RAM access (Data write or read) 2. Changing the horizontal scroll setup parameters

#### 10.2.5 Set Vertical Scroll Area(A3h)

This command consists of 3 consecutive bytes to set up the vertical scroll area. For the continuous vertical scroll function (command 29/2Ah), the number of rows that in vertical scrolling can be set smaller or equal to the MUX ratio.

---

<!-- page: 47 -->

## 11 MAXIMUM RATINGS

P 47/59 Sep 2007

Solomon Systech

#### 11 MAXIMUM RATINGS

Table 11-1 : Maximum Ratings (Voltage Referenced to VSS) Symbol Parameter Value Unit VDD -0.3 to +4 V VCC Supply Voltage 0 to 16 V VSEG SEG output voltage 0 to VCC V VCOM COM output voltage 0 to 0.9*VCC V Vin Input voltage VSS-0.3 to VDD+0.3 V TA Operating Temperature -40 to +85 ºC Tstg Storage Temperature Range -65 to +150 ºC

Maximum ratings are those values beyond which damages to the device may occur. Functional operation should be restricted to the limits in the Electrical Characteristics tables or Pin Description section

This device may be light sensitive. Caution should be taken to avoid exposure of this device to any light source during normal operation. This device is not radiation protected.

---

<!-- page: 48 -->

## 12 DC CHARACTERISTICS

Sep 2007 P 48/59 Rev 1.0 SSD1306

#### 12 DC CHARACTERISTICS

Condition (Unless otherwise specified): Voltage referenced to VSS VDD = 1.65 to 3.3V TA = 25°C

Table 12-1 : DC Characteristics Symbol Parameter Test Condition Min Typ Max Unit VCC Operating Voltage - 7 - 15 V VDD Logic Supply Voltage -
1.65 - 3.3 V

VOH High Logic Output Level IOUT = 100uA, 3.3MHz
0.9 x VDD - - V VOL Low Logic Output Level IOUT = 100uA, 3.3MHz - -
0.1 x VDD V VIH High Logic Input Level -
0.8 x VDD - - V VIL Low Logic Input Level - - -
0.2 x VDD V ICC, SLEEP

ICC, Sleep mode Current VDD = 1.65V~3.3V, VCC = 7V~15V Display OFF, No panel attached - - 10 uA IDD, SLEEP

IDD, Sleep mode Current VDD = 1.65V~3.3V, VCC = 7V~15V Display OFF, No panel attached - - 10 uA ICC VCC Supply Current VDD = 2.8V, VCC = 12V, IREF = 12.5uA No loading, Display ON, All ON - 430 780 uA IDD

VDD Supply Current VDD = 2.8V, VCC = 12V, IREF = 12.5uA No loading, Display ON, All ON Contrast = FFh

- 50 150

uA

Contrast=FFh - 100 - Contrast=AFh - 69 - ISEG Segment Output Current

VDD=2.8V, VCC=12V, IREF=12.5uA, Display ON. Contrast=3Fh - 25 - uA Dev Segment output current uniformity Dev = (ISEG – IMID)/IMID IMID = (IMAX + IMIN)/2 ISEG[0:131] = Segment current at contrast = FFh -3 - +3% Adj. Dev Adjacent pin output current uniformity (contrast = FF) Adj Dev = (I[n]-I[n+1]) /(I[n]+I[n+1]) -2 - +2%

---

<!-- page: 49 -->

## 13 AC CHARACTERISTICS

P 49/59 Sep 2007

Solomon Systech

#### 13 AC CHARACTERISTICS

##### Conditions:

Voltage referenced to VSS VDD=1.65 to3.3V TA = 25°C

Table 13-1 : AC Characteristics Symbol Parameter Test Condition Min Typ Max Unit FOSC (1) Oscillation Frequency of Display Timing Generator VDD = 2.8V

333 370 407 kHz FFRM Frame Frequency for 64 MUX Mode 128x64 Graphic Display Mode, Display ON, Internal Oscillator Enabled - FOSC x 1/(DxKx64) (2) - Hz RES# Reset low pulse width

3 - - us

Note (1) FOSC stands for the frequency value of the internal oscillator and the value is measured when command D5h A[7:4] is in default value.

(2) D: divide ratio (default value = 1) K: number of display clocks (default value = 54) Please refer to Table 9-1 (Set Display Clock Divide Ratio/Oscillator Frequency, D5h) for detailed description

---

<!-- page: 50 -->

## 13 AC CHARACTERISTICS

Sep 2007 P 50/59 Rev 1.0 SSD1306

Table 13-2 : 6800-Series MCU Parallel Interface Timing Characteristics (VDD - VSS = 2.8V, TA = 25°C) Symbol Parameter Min Typ Max Unit tcycle Clock Cycle Time 300 - - ns tAS Address Setup Time 0 - - ns tAH Address Hold Time 0 - - ns tDSW Write Data Setup Time 40 - - ns tDHW Write Data Hold Time 7 - - ns tDHR Read Data Hold Time 20 - - ns tOH Output Disable Time - - 70 ns tACC Access Time - - 140 ns PWCSL Chip Select Low Pulse Width (read) Chip Select Low Pulse Width (write) 120 60 - - ns PWCSH Chip Select High Pulse Width (read) Chip Select High Pulse Width (write) 60 60 - - ns tR Rise Time - - 40 ns tF Fall Time - - 40 ns

Figure 13-1 : 6800-series MCU parallel interface characteristics

D[7:0](WRITE) D[7:0](READ) E CS# R/W# PWCSL tR tF tDHW tOH tACC tDHR Valid Data tDSW Valid Data tcycle PWCSH tAH tAS D/C#

![Figure 13-1 : 6800-series MCU parallel interface characteristics](../figures/images/ba2b1cc2fc359451_figure_050_001.png)

**Figure 13-1 : 6800-series MCU parallel interface characteristics**

> 图像语义解析：
> 
> 该图为SSD1306 OLED驱动芯片的6800系列MCU并行接口时序图，展示了6条信号线（D/C#、R/W#、E、CS#、D[7:0]写、D[7:0]读）之间的时序关系。上方Table 13-2提供了详细的时序参数表，测试条件为V_DD - V_SS = 2.8V，环境温度T_A = 25°C。时序图清晰展示了读写操作的关键阶段：写操作时，D/C#和R/W#先建立，CS#拉低后经过t_DSW建立时间写入数据有效，CS#释放后数据保持t_DHW；读操作时，CS#拉低后经过t_ACC访问时间数据有效输出，数据保持t_DHR，CS#拉高后经过t_OH输出禁用。E信号作为使能信号与CS#配合控制总线周期。信号边沿的上升时间t_R和下降时间t_F最大为40ns。
> - t_cycle：{'value': 300, 'unit': 'ns', 'description': '时钟周期时间', 'min_typ_max': 'Min'}
> - t_AS：{'value': 0, 'unit': 'ns', 'description': '地址建立时间', 'min_typ_max': 'Min'}
> - t_AH：{'value': 0, 'unit': 'ns', 'description': '地址保持时间', 'min_typ_max': 'Min'}
> - t_DSW：{'value': 40, 'unit': 'ns', 'description': '写数据建立时间', 'min_typ_max': 'Min'}
> - t_DHW：{'value': 7, 'unit': 'ns', 'description': '写数据保持时间', 'min_typ_max': 'Min'}
> - t_DHR：{'value': 20, 'unit': 'ns', 'description': '读数据保持时间', 'min_typ_max': 'Min'}
> - t_OH：{'value': 70, 'unit': 'ns', 'description': '输出禁用时间', 'min_typ_max': 'Max'}
> - t_ACC：{'value': 140, 'unit': 'ns', 'description': '访问时间', 'min_typ_max': 'Max'}
> - PW_CSL_read：{'value': 120, 'unit': 'ns', 'description': '片选低电平脉宽(读)', 'min_typ_max': 'Min'}
> - PW_CSL_write：{'value': 60, 'unit': 'ns', 'description': '片选低电平脉宽(写)', 'min_typ_max': 'Min'}
> - PW_CSH_read：{'value': 60, 'unit': 'ns', 'description': '片选高电平脉宽(读)', 'min_typ_max': 'Min'}
> - PW_CSH_write：{'value': 60, 'unit': 'ns', 'description': '片选高电平脉宽(写)', 'min_typ_max': 'Min'}
> - t_R：{'value': 40, 'unit': 'ns', 'description': '上升时间', 'min_typ_max': 'Max'}
> - t_F：{'value': 40, 'unit': 'ns', 'description': '下降时间', 'min_typ_max': 'Max'}

---

<!-- page: 51 -->

## 13 AC CHARACTERISTICS

P 51/59 Sep 2007

Solomon Systech

##### Table 13-3 : 8080-Series MCU Parallel Interface Timing Characteristics

(VDD - VSS = 2.8V, TA = 25°C) Symbol Parameter Min Typ Max Unit tcycle Clock Cycle Time 300 - - ns tAS Address Setup Time 10 - - ns tAH Address Hold Time 0 - - ns tDSW Write Data Setup Time 40 - - ns tDHW Write Data Hold Time 7 - - ns tDHR Read Data Hold Time 20 - - ns tOH Output Disable Time - - 70 ns tACC Access Time - - 140 ns tPWLR Read Low Time 120 - - ns tPWLW Write Low Time 60 - - ns tPWHR Read High Time 60 - - ns tPWHW Write High Time 60 - - ns tR Rise Time - - 40 ns tF Fall Time - - 40 ns tCS Chip select setup time 0 - - ns tCSH Chip select hold time to read signal 0 - - ns tCSF Chip select hold time 20 - - ns

##### Figure 13-2 : 8080-series parallel interface characteristics

Write Cycle

WR# D[7:0] tAS D/C# CS# tCS tAH tPWLW tcycle tDSW tDHW tPWHW tCSF tF tR

Read cycle RD# D[7:0] tAS D/C# CS# tCS tAH tPWLR tcycle tPWHR tCSH tACC tDHR tOH tF tR

![Figure 13-2 : 8080-series parallel interface characteristics](../figures/images/ba2b1cc2fc359451_figure_051_001.png)

**Figure 13-2 : 8080-series parallel interface characteristics**

> 图像语义解析：
> 
> 该图展示了SSD1306 OLED控制器与8080系列MCU并行接口的完整时序特性，包含写周期和读周期两个时序图。写周期中，CS#片选有效后，D/C#选择数据或命令，WR#低电平期间写入数据到D[7:0]总线。读周期中，RD#低电平有效后，经过t_ACC访问延迟，从D[7:0]总线读取数据。时序参数表提供了所有关键时间参数的最小值、典型值和最大值，工作条件为VDD-VSS=2.8V，环境温度TA=25°C。
> - t_cycle：{'value': 300, 'unit': 'ns', 'type': 'min', 'description': '时钟周期时间'}
> - t_AS：{'value': 10, 'unit': 'ns', 'type': 'min', 'description': '地址建立时间'}
> - t_AH：{'value': 0, 'unit': 'ns', 'type': 'min', 'description': '地址保持时间'}
> - t_DSW：{'value': 40, 'unit': 'ns', 'type': 'min', 'description': '写数据建立时间'}
> - t_DHW：{'value': 7, 'unit': 'ns', 'type': 'min', 'description': '写数据保持时间'}
> - t_DHR：{'value': 20, 'unit': 'ns', 'type': 'min', 'description': '读数据保持时间'}
> - t_OH：{'value': 70, 'unit': 'ns', 'type': 'max', 'description': '输出禁止时间'}
> - t_ACC：{'value': 140, 'unit': 'ns', 'type': 'max', 'description': '访问时间'}
> - t_PWLR：{'value': 120, 'unit': 'ns', 'type': 'min', 'description': '读低电平时间'}
> - t_PWLW：{'value': 60, 'unit': 'ns', 'type': 'min', 'description': '写低电平时间'}
> - t_PWHR：{'value': 60, 'unit': 'ns', 'type': 'min', 'description': '读高电平时间'}
> - t_PWHW：{'value': 60, 'unit': 'ns', 'type': 'min', 'description': '写高电平时间'}
> - t_R：{'value': 40, 'unit': 'ns', 'type': 'max', 'description': '上升时间'}
> - t_F：{'value': 40, 'unit': 'ns', 'type': 'max', 'description': '下降时间'}
> - t_CS：{'value': 0, 'unit': 'ns', 'type': 'min', 'description': '片选建立时间'}
> - t_CSH：{'value': 0, 'unit': 'ns', 'type': 'min', 'description': '片选保持时间(相对读信号)'}
> - t_CSF：{'value': 20, 'unit': 'ns', 'type': 'min', 'description': '片选保持时间'}

---

<!-- page: 52 -->

## 13 AC CHARACTERISTICS

Sep 2007 P 52/59 Rev 1.0 SSD1306

Table 13-4 : 4-wire Serial Interface Timing Characteristics

(VDD - VSS = 2.8V, TA = 25°C) Symbol Parameter Min Typ Max Unit tcycle Clock Cycle Time 250 - - ns tAS Address Setup Time 150 - - ns tAH Address Hold Time 150 - - ns tCSS Chip Select Setup Time 120 - - ns tCSH Chip Select Hold Time 60 - - ns tDSW Write Data Setup Time 50 - - ns tDHW Write Data Hold Time 15 - - ns tCLKL Clock Low Time 100 - - ns tCLKH Clock High Time 100 - - ns tR Rise Time - - 15 ns tF Fall Time - - 15 ns

Figure 13-3 : 4-wire Serial interface characteristics

t AH tAS D/C# Valid Data tDHW t CLKL tDSW t CLKH tcycle t CSS tCSH t F tR SDIN(D 1 ) CS# SCLK(D 0 ) D7 SDIN(D1) CS# SCLK(D 0 ) D6 D5 D4 D3 D2 D1 D0

![Figure 13-3 : 4-wire Serial interface characteristics](../figures/images/ba2b1cc2fc359451_figure_052_001.png)

**Figure 13-3 : 4-wire Serial interface characteristics**

> 图像语义解析：
> 
> 该图展示了SSD1306 OLED驱动芯片的4线串行接口时序特性。时序图分为两部分：上半部分为详细的信号时序关系图，展示了D/C#、CS#、SCLK和SDIN四个信号之间的精确时序关系；下半部分为简化的数据传输示意图，展示了8位数据(D7至D0)在CS#有效期间的串行传输过程。数据在SCLK的上升沿被采样，采用MSB优先方式传输。时序参数表(Table 13-4)给出了在VDD-VSS=2.8V、TA=25°C条件下的具体时序要求，包括最小250ns的时钟周期，对应最高4MHz的时钟频率。
> - t_cycle：{'min': 250, 'typ': None, 'max': None, 'unit': 'ns', 'description': '时钟周期时间'}
> - t_AS：{'min': 150, 'typ': None, 'max': None, 'unit': 'ns', 'description': '地址建立时间'}
> - t_AH：{'min': 150, 'typ': None, 'max': None, 'unit': 'ns', 'description': '地址保持时间'}
> - t_CSS：{'min': 120, 'typ': None, 'max': None, 'unit': 'ns', 'description': '片选建立时间'}
> - t_CSH：{'min': 60, 'typ': None, 'max': None, 'unit': 'ns', 'description': '片选保持时间'}
> - t_DSW：{'min': 50, 'typ': None, 'max': None, 'unit': 'ns', 'description': '写数据建立时间'}
> - t_DHW：{'min': 15, 'typ': None, 'max': None, 'unit': 'ns', 'description': '写数据保持时间'}
> - t_CLKL：{'min': 100, 'typ': None, 'max': None, 'unit': 'ns', 'description': '时钟低电平时间'}
> - t_CLKH：{'min': 100, 'typ': None, 'max': None, 'unit': 'ns', 'description': '时钟高电平时间'}
> - t_R：{'min': None, 'typ': None, 'max': 15, 'unit': 'ns', 'description': '上升时间'}
> - t_F：{'min': None, 'typ': None, 'max': 15, 'unit': 'ns', 'description': '下降时间'}

---

<!-- page: 53 -->

## 13 AC CHARACTERISTICS

P 53/59 Sep 2007

Solomon Systech

Table 13-5 : 3-wire Serial Interface Timing Characteristics

(VDD - VSS = 2.8V, TA = 25°C) Symbol Parameter Min Typ Max Unit tcycle Clock Cycle Time (write cycle) 250 - - ns tAS Address Setup Time 15 - - ns tAH Address Hold Time 10 - - ns tDSW Data Setup Time 10 - - ns tDHW Data Hold Time 20 - - ns tACC Data Access Time 15 - 170 ns tOH Output Hold time 20 - 60 ns

Figure 13-4 : 3-wire Serial interface characteristics

SDIN CS# SCLK D7 D6 D5 D4 D3 D2 D1 D0 D/C# Valid Data t t CLKL t DSW tCLKH tCYCLE t CSS tCSH t F tR SDIN CS# SCLK

![Figure 13-4 : 3-wire Serial interface characteristics](../figures/images/ba2b1cc2fc359451_figure_053_001.png)

**Figure 13-4 : 3-wire Serial interface characteristics**

> 图像语义解析：
> 
> 该图展示了SSD1306 OLED驱动芯片的3线串行接口时序特性，包含两个部分：上方为详细的时序参数波形图，下方为完整的数据传输帧格式示意图。上方波形图详细标注了CS#、SCLK、SDIN三个信号之间的时序关系，包括片选建立时间t_CSS、片选保持时间t_CSH、时钟周期t_CYCLE、时钟低电平时间t_CLKL、时钟高电平时间t_CLKH、数据建立时间t_DSW、时钟上升/下降时间t_R/t_F等关键时序参数。下方帧格式图显示了一个完整的9位数据传输序列：首先是D/C#位（数据/命令选择位），随后是D7至D0的8位数据，最高位D7先传输。SCLK在每个数据位的中间产生上升沿进行采样，CS#在整个9位传输期间保持低电平。该接口采用SPI-like的3线模式，无独立的MISO线，仅通过SDIN进行单向数据写入。
> - t_cycle：{'value': '250', 'unit': 'ns', 'type': 'min', 'description': '时钟周期时间（写周期）'}
> - t_AS：{'value': '15', 'unit': 'ns', 'type': 'min', 'description': '地址建立时间'}
> - t_AH：{'value': '10', 'unit': 'ns', 'type': 'min', 'description': '地址保持时间'}
> - t_DSW：{'value': '10', 'unit': 'ns', 'type': 'min', 'description': '数据建立时间'}
> - t_DHW：{'value': '20', 'unit': 'ns', 'type': 'min', 'description': '数据保持时间'}
> - t_ACC：{'value_min': '15', 'value_max': '170', 'unit': 'ns', 'description': '数据访问时间'}
> - t_OH：{'value_min': '20', 'value_max': '60', 'unit': 'ns', 'description': '输出保持时间'}
> - t_CSS：{'description': '片选建立时间'}
> - t_CSH：{'description': '片选保持时间'}
> - t_CLKL：{'description': '时钟低电平时间'}
> - t_CLKH：{'description': '时钟高电平时间'}
> - t_F：{'description': '下降时间'}
> - t_R：{'description': '上升时间'}
> - t：{'description': '数据保持时间（图中标注）'}

---

<!-- page: 54 -->

## 13 AC CHARACTERISTICS

Sep 2007 P 54/59 Rev 1.0 SSD1306

##### Conditions:

VDD - VSS = 2.8V TA = 25°C

Table 13-6 :I2C Interface Timing Characteristics

Symbol Parameter Min Typ Max Unit tcycle Clock Cycle Time 2.5 - - us tHSTART Start condition Hold Time 0.6 - - us Data Hold Time (for “SDAOUT” pin) 0 - - ns tHD Data Hold Time (for “SDAIN” pin) 300 - - ns tSD Data Setup Time 100 - - ns tSSTART Start condition Setup Time (Only relevant for a repeated Start condition) 0.6 - - us tSSTOP Stop condition Setup Time 0.6 - - us tR Rise Time for data and clock pin - - 300 ns tF Fall Time for data and clock pin - - 300 ns tIDLE Idle Time before a new transmission can start 1.3 - - us

Figure 13-5 : I2C interface Timing characteristics

////

SDA SCL tHSTART tCYCLE tHD tR tF tSD tSSTART tSSTOP tIDLE

![Figure 13-5 : I2C interface Timing characteristics](../figures/images/ba2b1cc2fc359451_figure_054_001.png)

**Figure 13-5 : I2C interface Timing characteristics**

> 图像语义解析：
> 
> 本图为 SSD1306 OLED 驱动器 I²C 接口的时序特性图，展示了 SDA（串行数据线）和 SCL（串行时钟线）之间的时序关系。图中标注了完整的 I²C 通信时序参数：起始条件保持时间 t_HSTART、时钟周期 t_CYCLE、数据保持时间 t_HD、数据建立时间 t_SD、上升/下降时间 t_R/t_F、重复起始条件建立时间 t_SSTART、停止条件建立时间 t_SSTOP 以及总线空闲时间 t_IDLE。时序图清晰展示了 I²C 协议中起始位、数据位、重复起始位、停止位的波形关系，其中 SDA 数据在 SCL 低电平期间变化，在 SCL 高电平期间保持稳定有效。表格 13-6 提供了各时序参数的具体数值要求，测试条件为 V_DD - V_SS = 2.8V，环境温度 T_A = 25°C。
> - t_CYCLE：{'description': '时钟周期时间', 'min': '2.5 us', 'typ': '-', 'max': '-'}
> - t_HSTART：{'description': '起始条件保持时间', 'min': '0.6 us', 'typ': '-', 'max': '-'}
> - t_HD_SDAOUT：{'description': 'SDA_OUT 引脚数据保持时间', 'min': '0 ns', 'typ': '-', 'max': '-'}
> - t_HD_SDAIN：{'description': 'SDA_IN 引脚数据保持时间', 'min': '300 ns', 'typ': '-', 'max': '-'}
> - t_SD：{'description': '数据建立时间', 'min': '100 ns', 'typ': '-', 'max': '-'}
> - t_SSTART：{'description': '重复起始条件的起始条件建立时间', 'min': '0.6 us', 'typ': '-', 'max': '-'}
> - t_SSTOP：{'description': '停止条件建立时间', 'min': '0.6 us', 'typ': '-', 'max': '-'}
> - t_R：{'description': '数据和时钟引脚上升时间', 'min': '-', 'typ': '-', 'max': '300 ns'}
> - t_F：{'description': '数据和时钟引脚下降时间', 'min': '-', 'typ': '-', 'max': '300 ns'}
> - t_IDLE：{'description': '新传输开始前空闲时间', 'min': '1.3 us', 'typ': '-', 'max': '-'}

---

<!-- page: 55 -->

## 14 Application Example

P 55/59 Sep 2007

Solomon Systech

The configuration for 8080-parallel interface mode is shown in the following diagram: (VDD=2.8V, VCC =12V, IREF=12.5uA)

Pin connected to MCU interface: D[7:0], E, R/W#, D/C#, CS#, RES# Pin internally connected to VSS: BS0, CL Pin internally connected to VDD: CLS C2P, C2N, C1P, C1N, VBREF, FB should be left open.

C1: 1.0uF (1) C2: 2.2uF (1) C3: 2.2uF (1)

Voltage at IREF = VCC – 2.5V. For VCC = 12V, IREF = 12.5uA: R1 = (Voltage at IREF - VSS) / IREF = (12-2.5) / 12.5u =760KΩ

Note (1) The capacitor value is recommended value. Select appropriate value against module application. 14 Application Example

##### Figure 14-1 : Application Example of SSD1306Z

#### DISPLAY PANEL

128 x 64 COM62 COM60.. COM2 COM0

SEG0............ SEG127

COM1 COM3.. COM61 COM63 SSD1306Z

BGGND VCC VCOMH IREF D[7:0] E (RD#) R/W#(W/R#) D/C# RES# CS# BS1 BS2 VDD VBAT VBREF FR VSS C1N C1P C2N C2P R1 D[7:0] E (RD#) R/W# (W/R#) D/C# RES# CS# VDD VSS C1 C2 VSS [GND] C3 VCC

![Figure 14-1 : Application Example of SSD1306Z](../figures/images/ba2b1cc2fc359451_figure_055_001.png)

**Figure 14-1 : Application Example of SSD1306Z**

> 图像语义解析：
> 
> 本图为SSD1306Z OLED驱动芯片在8080并行接口模式下的典型应用原理图。图中展示了SSD1306Z与128x64 OLED显示面板的连接方式，包括COM行驱动（COM0-COM63共64路）和SEG列驱动（SEG0-SEG127共128路）的连接。电源部分：VDD=2.8V为逻辑电源，VCC=12V为模拟/驱动电源，VSS为地。外围元件包括：C1（1.0uF）连接在VBAT与VSS之间作为电荷泵电容；C2、C3（均为2.2uF）连接在VCC与BGGND之间用于电源去耦；R1（760KΩ）连接在IREF引脚与VSS之间，用于设定参考电流IREF=12.5uA。MCU接口引脚包括D[7:0]数据总线、E（RD#）读使能、R/W#读写选择、D/C#数据命令选择、CS#片选、RES#复位。BS1和BS2用于总线接口模式选择。BS0和CL内部连接至VSS，CLS内部连接至VDD。C2P、C2N、C1P、C1N、VBREF、FR引脚应悬空处理。
> - VDD：2.8V
> - VCC：12V
> - IREF：12.5uA
> - C1：1.0uF
> - C2：2.2uF
> - C3：2.2uF
> - R1：760KΩ
> - IREF引脚电压：VCC - 2.5V = 9.5V
> - 显示分辨率：128 x 64

---

<!-- page: 56 -->

### 15.1 SSD1306TR1 Detail Dimension

Sep 2007 P 56/59 Rev 1.0 SSD1306

#### 15 PACKAGE INFORMATION

15.1 SSD1306TR1 Detail Dimension Figure 15-1 SSD1306TR1 Detail Dimension

SSD1306T

![Figure 15-1 SSD1306TR1 Detail Dimension](../figures/images/ba2b1cc2fc359451_figure_056_001.png)

**Figure 15-1 SSD1306TR1 Detail Dimension**

> 图像语义解析：
> 
> 本图为SSD1306TR1芯片的COF(Chip On Film)封装载带详细尺寸工程图，属于柔性电路板(FPC)封装规格。图中展示了载带的展开平面尺寸，包括：顶部芯片贴装区域（含切割线、对位标记、定位孔、引脚分布），中部芯片焊盘窗口（Soldering Window），底部引脚引出区域。右侧标注了载带卷绕方向(TAPE UN-WINDING DIRECTION)。图中详细标注了各关键尺寸及其公差，包括整体外形尺寸、芯片贴装区域尺寸、176引脚以0.1mm间距排列的引脚尺寸、对位孔和定位标记位置等。规格说明部分列出了材料厚度要求：PI基材75±8um、铜层15±3um、胶粘层12±3um、阻焊层26±14um，以及柔性涂层最小10um、镀锡层0.20±0.05um，载带规格为4 SPH（每孔4颗）、19mm带宽。
> - 整体宽度：34.975±0.1 mm
> - 整体长度：31.820±0.05 mm
> - 芯片焊盘区域宽度：29.000 mm
> - 芯片焊盘区域长度：[unclear]
> - 切割线宽度：19.200±0.2 mm
> - 对位标记间距：18.200±0.015 mm
> - 定位孔间距：18.200±0.2 mm
> - 引脚间距：P0.1x(176-1)x0.997=17.448±0.02 mm
> - 引脚宽度：W0.050±0.010 mm
> - 焊盘窗口长度：22.200±0.2 mm
> - 焊盘窗口宽度：17.600±0.1 mm
> - SR间距：11.400±0.2 mm
> - PI厚度：75±8 um
> - CU厚度：15±3 um
> - ADHESIVE厚度：12±3 um
> - SR厚度：26±14 um
> - FLEX COATING最小厚度：10 um
> - 镀层Sn厚度：0.20±0.05 um
> - TAPE规格：4 SPH, 19 mm
> - 通用公差：±0.05 mm
> - SR公差：±0.200 mm

---

<!-- page: 57 -->

### 15.1 SSD1306TR1 Detail Dimension

P 57/59 Sep 2007

Solomon Systech

---

<!-- page: 58 -->

### 15.2 SSD1306Z Die Tray Information

Sep 2007 P 58/59 Rev 1.0 SSD1306

#### 15.2 SSD1306Z Die Tray Information

Figure 15-2 : SSD1306Z die tray information

![Figure 15-2 : SSD1306Z die tray information](../figures/images/ba2b1cc2fc359451_figure_058_001.png)

**Figure 15-2 : SSD1306Z die tray information**

> 图像语义解析：
> 
> 该图为 SSD1306Z 芯片的晶圆托盘（Die Tray）机械尺寸与规格图。图中包含托盘的俯视图、B-B 截面图、A-A 截面图及其局部放大细节。托盘采用矩形阵列布局，共 8 列 × 30 行 = 240 个芯片放置位。每个放置位具有特定尺寸的凹槽结构用于固定晶圆，凹槽呈一定倾斜角度（标注 10°）。托盘边缘具有倒角特征，标注型号为 NH30-272X39-16。右侧规格表列出了所有关键尺寸的公差要求，单位为毫米。
> - 托盘型号：NH30-272X39-16
> - 总容量：240
> - 阵列规格_X方向：8
> - 阵列规格_Y方向：30
> - 尺寸_L1_毫米：76.00±0.10
> - 尺寸_L2_毫米：68.10±0.10
> - 尺寸_L3_毫米：68.20±0.10
> - 厚度_T_毫米：4.20±0.05
> - 步距_SX_毫米：8.95
> - 步距_SY_毫米：6.10
> - 对角步距_S_毫米：10.83
> - 凹槽尺寸_X_毫米：6.91±0.05
> - 凹槽尺寸_Y_毫米：1.00±0.05
> - 凹槽深度_Z_毫米：0.41±0.05
> - 凹槽间距_Px_毫米：8.30±0.05
> - 凹槽间距_Py_毫米：2.20±0.05
> - X方向凹槽数量_Nx：8
> - Y方向凹槽数量_Ny：30
> - 总凹槽数量_N：240
> - 边缘距离_P1_毫米：1.60
> - 边缘距离_P2_毫米：1.40
> - 边缘距离_P3_毫米：0.65

---

<!-- page: 59 -->

### 15.2 SSD1306Z Die Tray Information

P 59/59 Sep 2007

Solomon Systech

Solomon Systech reserves the right to make changes without notice to any products herein. Solomon Systech makes no warranty, representation or guarantee regarding the suitability of its products for any particular purpose, nor does Solomon Systech assume any liability arising out of the application or use of any product or circuit, and specifically disclaims any, and all, liability, including without limitation consequential or incidental damages. “Typical” parameters can and do vary in different applications. All operating parameters, including “Typical” must be validated for each customer application by the customer’s technical experts. Solomon Systech does not con- vey any license under its patent rights nor the rights of others. Solomon Systech products are not designed, intended, or authorized for use as components in systems intended for surgical implant into the body, or other applications intended to support or sustain life, or for any other application in which the failure of the Solomon Systech product could create a situation where personal injury or death may occur. Should Buyer purchase or use Solomon Systech products for any such unintended or unauthorized application, Buyer shall indemnify and hold Solomon Systech and its offices, employees, subsidiaries, affiliates, and distributors harmless against all claims, costs, damages, and expenses, and reasonable attorney fees arising out of, directly or indirectly, any claim of personal injury or death associated with such unintended or unauthorized use, even if such claim alleges that Solomon Systech was negligent regarding the design or manufacture of the part.

All Solomon Systech Products complied with six (6) hazardous substances limitation requirement per European Union (EU) “Restriction of Hazardous Substance (RoHS) Directive (2002/95/EC)” and China standard “电子信息产品污染控制标识要求 (SJ/T11364-2006)” with control Marking Symbol . Hazardous Substances test report is available upon requested.

http://www.solomon-systech.com
