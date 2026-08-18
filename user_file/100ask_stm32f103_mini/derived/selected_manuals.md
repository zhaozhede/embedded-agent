# 已选手册索引

这些手册已在全局手册库中解析，并被当前 STM32 项目选用。
本文件只保存手册清单和目录索引，不复制长手册正文；需要正文依据时应使用 manual_search 工具或后端检索结果。
模型默认用中文回答；技术标识符保持原样。

## esp8266_at_instruction_set_cn.pdf

- manual_id: esp8266_at_instruction_set_cn_c8d8397892d6
- status: parsed
- chunks: 85

### 目录索引

- 第 1 页 · www.espressif.com
- 第 1 页 · ESP8266
- 第 2 页 · 关于本⼿手册
- 第 2 页 · ⽇日期
- 第 3 页 · ⽬目录
- 第 4 页 · 3.2.10. AT+WAKEUPGPIO—设置 GPIO 唤醒 Light-sleep 模式
- 第 5 页 · 4.2.13. AT+CWDHCPS_CUR—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，不不保存到 Flash
- 第 6 页 · 5.2.5.
- 第 7 页 · A. 附录 A
- 第 8 页 · 新增自定义 AT 指令
- 第 9 页 · 烧录 AT 固件
- 第 10 页 · 4 Mbit Flash
- 第 11 页 · 32 Mbit Flash, Map: 512 KB + 512 KB
- 第 12 页 · 32 Mbit Flash, Map: 512 KB + 512 KB
- 第 13 页 · 指令说明
- 第 14 页 · 基础 AT 指令一览表
- 第 15 页 · AT+GSLP—进入 Deep-sleep 模式
- 第 16 页 · AT+RESTORE—恢复出厂设置
- 第 17 页 · AT+UART_CUR—设置 UART 当前临时设置，不保存到 Flash
- 第 18 页 · AT+UART_DEF—设置 UART 配置，保存到 Flash
- 第 19 页 · AT+WAKEUPGPIO—设置 GPIO 唤醒 Light-sleep 模式
- 第 20 页 · AT+RFVDD—根据 VDD33 设置 RF TX Power
- 第 21 页 · AT+SYSIOGETCFG—查询 IO 工作模式
- 第 22 页 · AT+SYSGPIOWRITE—设置 GPIO 的输出电平
- 第 23 页 · AT+SYSGPIOREAD—读取 GPIO 的电平状态
- 第 24 页 · AT+SYSMSG_DEF—设置默认系统消息，保存到 flash
- 第 25 页 · 基础 Wi-Fi 功能 AT 指令一览表
- 第 26 页 · 基础 Wi-Fi 功能 AT 指令一览表
- 第 27 页 · AT+CWMODE_DEF—设置当前 Wi-Fi 模式并保存到 Flash
- 第 28 页 · AT+CWJAP_CUR—临时连接 AP
- 第 29 页 · AT+CWJAP_DEF—连接 AP，保存到 Flash
- 第 30 页 · AT+CWLAPOPT—设置 CWLAP 指令的属性
- 第 31 页 · AT+CWLAP—扫描当前可用的 AP
- 第 32 页 · AT+CWQAP—断开与 AP 的连接
- 第 33 页 · AT+CWSAP_DEF—配置 ESP8266 SoftAP 当前参数，保存到 Flash
- 第 34 页 · AT+CWSAP_DEF—配置 ESP8266 SoftAP 当前参数，保存到 Flash
- 第 35 页 · AT+CWDHCP_CUR—设置 DHCP，不保存到 Flash
- 第 36 页 · AT+CWDHCP_DEF—设置 DHCP，保存到 Flash
- 第 37 页 · AT+CWDHCPS_DEF—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，保存到 Flash
- 第 38 页 · AT+CIPSTAMAC_CUR—设置 ESP8266 Station 当前 MAC 地址，不保存到 Flash
- 第 39 页 · AT+CIPAPMAC_DEF—设置 ESP8266 SoftAP 默认 MAC 地址，保存到 Flash
- 第 40 页 · AT+CIPSTA_DEF—设置 ESP8266 Station 的 IP 地址，保存到 Flash
- 第 41 页 · AT+CIPAP_DEF—设置 ESP8266 SoftAP 的 IP 地址，保存到 Flash
- 第 42 页 · AT+CWSTARTSMART—开启 SmartConfig
- 第 43 页 · AT+CWSTARTDISCOVER—开启可被局域网内微信探测模式
- 第 44 页 · AT+MDNS—设置 MDNS 功能
- 第 45 页 · AT+CWCOUNTRY_CUR—设置 ESP8266 WiFi 国家码
- 第 46 页 · AT+CWCOUNTRY_DEF—设置默认的 ESP8266 WiFi 国家码，并保存到 flash
- 第 47 页 · TCP/IP 指令一览表
- 第 48 页 · AT+CIPDOMAIN—域名解析功能
- 第 49 页 · AT+CIPSTART—建立 TCP 连接，UDP 传输或 SSL 连接
- 第 50 页 · AT+CIPSTART—建立 TCP 连接，UDP 传输或 SSL 连接
- 第 51 页 · AT+CIPSSLCCONF—配置 SSL Client
- 第 52 页 · AT+CIPSEND—发送数据
- 第 53 页 · AT+CIPSENDBUF—数据写入 TCP 发包缓存
- 第 54 页 · AT+CIPBUFRESET—重新计数
- 第 55 页 · AT+CIPCHECKSEQ—查询写入 TCP 发包缓存的某包是否发送成功
- 第 56 页 · AT+CIPCLOSE—关闭 TCP/UDP/SSL 传输
- 第 57 页 · AT+CIPSERVER—建立 TCP 服务器
- 第 58 页 · AT+CIPMODE—设置传输模式
- 第 59 页 · AT+SAVETRANSLINK—保存透传到 Flash
- 第 60 页 · AT+CIUPDATE—通过 Wi-Fi 升级软件
- 第 61 页 · +IPD—接收网络数据
- 第 62 页 · AT+CIPRECVDATA—被动接收模式时，读取缓存的 TCP 数据
- 第 63 页 · AT+CIPSNTPTIME—查询 SNTP 时间
- 第 64 页 · AT+CIPDNS_DEF—自定义 DNS 服务器，保存到 Flash
- 第 65 页 · AT+CIPDNS_DEF—自定义 DNS 服务器，保存到 Flash
- 第 66 页 · 附录 A
- 第 67 页 · 附录 B
- 第 68 页 · Q&A
- 第 69 页 · Q&A
