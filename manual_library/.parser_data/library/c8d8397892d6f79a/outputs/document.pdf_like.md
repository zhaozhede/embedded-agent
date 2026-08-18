# 4a-esp8266_at_instruction_set_cn

<!-- page: 1 -->

www.espressif.com

## ESP8266

AT 指令集版本 3.0.1 乐鑫信息科技版权所有 © 2019

---

<!-- page: 2 -->

## 关于本⼿手册

本⽂文档提供 ESP8266_NONOS_SDK 的 AT 指令说明。 发布说明 ⽂文档变更更通知 ⽤用户可通过乐鑫官⽹网订阅⻚页⾯面 https://www.espressif.com/zh-hans/subscribe 订阅技术⽂文档变更更的电 ⼦子邮件通知。 证书下载 ⽤用户可通过乐鑫官⽹网证书下载⻚页⾯面 https://www.espressif.com/zh-hans/certiﬁcates 下载产品证书。

⽇日期版本发布说明
2016.04 V1.5.3 ⾸首次发布。
2016.05 V1.5.4 更更新章节 5.2.16 和 5.2.19。
2016.07 V2.0.0 增加章节 3.2.11，更更新章节 1.2。
2017.05 V2.1.0 更更新章节 3.2，4.1 和 5.2。
2017.08 V2.1.1 增加附录 B
2018.02 V2.2 增加章节 3.2.22，3.2.23，4.2.39，4.2.40 和 5.2.15。 更更新章节 4.2.7，4.2.8 和附录 B。
2018.05 V2.2.1 更更新章节 4.2.10，4.2.11 和 4.2.12。
2018.05 V2.2.2 增加章节 5.2.11，5.2.23，5.2.24。 更更新章节 3.2.10。
2018.08 V3.0 增加章节 5.2.5，5.2.25，5.2.26，5.2.27。 更更新第 1 章，章节 4.2.3，4.2.4，4.2.11，4.2.12，附录 A。 删除 AT+RFAUTOTRACE 指令。 V3.0.1 更更新章节 5.2.5，5.2.30，5.2.31。

---

<!-- page: 3 -->

## ⽬目录

1. 前⾔言
........................................................................................................................................................
1.1. 客制化 AT 固件 1............................................................................................................................................
1.1.1. 编译 AT ⼯工程 1..................................................................................................................................
1.1.2. 客制化功能 1.....................................................................................................................................
1.1.3. 新增⾃自定义 AT 指令 1.......................................................................................................................
1.2. 烧录 AT 固件 2................................................................................................................................................
1.2.1. 16 Mbit Flash, Map: 1024 KB + 1024 KB 3......................................................................................
1.2.2. 32 Mbit Flash, Map: 1024 KB + 1024 KB 3......................................................................................
1.2.3. 4 Mbit Flash 3...................................................................................................................................
1.2.4. 8 Mbit Flash 4...................................................................................................................................
1.2.5. 16 Mbit Flash, Map: 512 KB + 512 KB 4..........................................................................................
1.2.6. 32 Mbit Flash, Map: 512 KB + 512 KB 4..........................................................................................
2. 指令说明
6.................................................................................................................................................
3. 基础 AT 指令
7...........................................................................................................................................
3.1. 基础 AT 指令⼀一览表 7.....................................................................................................................................
3.2. 基础 AT 指令描述 8........................................................................................................................................
3.2.1. AT—测试 AT 启动 8..........................................................................................................................
3.2.2. AT+RST—重启模块 8........................................................................................................................
3.2.3. AT+GMR—查询版本信息 8...............................................................................................................
3.2.4. AT+GSLP—进⼊入 Deep-sleep 模式 8................................................................................................
3.2.5. ATE—开关回显功能 9.......................................................................................................................
3.2.6. AT+RESTORE—恢复出⼚厂设置 9.......................................................................................................
3.2.7. AT+UART_CUR—设置 UART 当前临时设置，不不保存到 Flash 10....................................................
3.2.8. AT+UART_DEF—设置 UART 配置，保存到 Flash 11.......................................................................
3.2.9. AT+SLEEP—设置 sleep 模式.......................................................................................................

---

<!-- page: 4 -->

3.2.10. AT+WAKEUPGPIO—设置 GPIO 唤醒 Light-sleep 模式...............................................................
3.2.11. AT+RFPOWER—设置 RF TX Power 上限 13....................................................................................
3.2.12. AT+RFVDD—根据 VDD33 设置 RF TX Power 13.............................................................................
3.2.13. AT+SYSRAM—查询系统当前剩余内存 14........................................................................................
3.2.14. AT+SYSADC—查询 ADC 值 14........................................................................................................
3.2.15. AT+SYSIOSETCFG—设置 IO ⼯工作模式 14.......................................................................................
3.2.16. AT+SYSIOGETCFG—查询 IO ⼯工作模式 14......................................................................................
3.2.17. AT+SYSGPIODIR—设置 GPIO ⼯工作为输⼊入或输出 15......................................................................
3.2.18. AT+SYSGPIOWRITE—设置 GPIO 的输出电平 15............................................................................
3.2.19. AT+SYSGPIOREAD—读取 GPIO 的电平状态 16..............................................................................
3.2.20. AT+SYSMSG_CUR—设置当前系统消息，不不保存到 ﬂash 17...........................................................
3.2.21. AT+SYSMSG_DEF—设置默认系统消息，保存到 ﬂash 17...............................................................
4. 基础 AT 指令
18.........................................................................................................................................
4.1. 基础 Wi-Fi 功能 AT 指令⼀一览表 18.................................................................................................................
4.2. 基础 Wi-Fi 功能 AT 指令描述 20.....................................................................................................................
4.2.1. AT+CWMODE_CUR—设置当前 Wi-Fi 模式，不不保存到 Flash 20.....................................................
4.2.2. AT+CWMODE_DEF—设置当前 Wi-Fi 模式并保存到 Flash 20..........................................................
4.2.3. AT+CWJAP_CUR—临时连接 AP 21.................................................................................................
4.2.4. AT+CWJAP_DEF—连接 AP，保存到 Flash 22.................................................................................
4.2.5. AT+CWLAPOPT—设置 CWLAP 指令的属性 23...............................................................................
4.2.6. AT+CWLAP—扫描当前可⽤用的 AP 24...............................................................................................
4.2.7. AT+CWQAP—断开与 AP 的连接 25.................................................................................................
4.2.8. AT+CWSAP_CUR—配置 ESP8266 SoftAP 当前参数 26..................................................................
4.2.9. AT+CWSAP_DEF—配置 ESP8266 SoftAP 当前参数，保存到 Flash 26...........................................
4.2.10. AT+CWLIF—查询连接到 ESP8266 SoftAP 的 Station 信息 28.........................................................
4.2.11. AT+CWDHCP_CUR—设置 DHCP，不不保存到 Flash 28...................................................................
4.2.12. AT+CWDHCP_DEF—设置 DHCP，保存到 Flash........................................................................

---

<!-- page: 5 -->

4.2.13. AT+CWDHCPS_CUR—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，不不保存到 Flash.............
4.2.14. AT+CWDHCPS_DEF—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，保存到 Flash 30.................
4.2.15. AT+CWAUTOCONN—上电是否⾃自动连接 AP 31..............................................................................
4.2.16. AT+CIPSTAMAC_CUR—设置 ESP8266 Station 当前 MAC 地址，不不保存到 Flash 31.....................
4.2.17. AT+CIPSTAMAC_DEF—设置 ESP8266 Station 当前 MAC 地址，保存到 Flash 32.........................
4.2.18. AT+CIPAPMAC_CUR—设置 ESP8266 SoftAP 当前 MAC 地址，不不保存到 Flash 32.......................
4.2.19. AT+CIPAPMAC_DEF—设置 ESP8266 SoftAP 默认 MAC 地址，保存到 Flash 32...........................
4.2.20. AT+CIPSTA_CUR—设置 ESP8266 Station 的 IP 地址，不不保存到 Flash 33.....................................
4.2.21. AT+CIPSTA_DEF—设置 ESP8266 Station 的 IP 地址，保存到 Flash 33.........................................
4.2.22. AT+CIPAP_CUR—设置 ESP8266 SoftAP 的 IP 地址，不不保存到 Flash 34.......................................
4.2.23. AT+CIPAP_DEF—设置 ESP8266 SoftAP 的 IP 地址，保存到 Flash 34............................................
4.2.24. AT+CWSTARTSMART—开启 SmartConﬁg 35.................................................................................
4.2.25. AT+CWSTOPSMART—停⽌止 SmartConﬁg 36...................................................................................
4.2.26. AT+CWSTARTDISCOVER—开启可被局域⽹网内微信探测模式 36.....................................................
4.2.27. AT+CWSTOPDISCOVER—关闭可被局域⽹网内微信探测模式 37.......................................................
4.2.28. AT+WPS—设置 WPS 功能 37..........................................................................................................
4.2.29. AT+MDNS—设置 MDNS 功能 37.....................................................................................................
4.2.30. AT+CWHOSTNAME—设置 ESP8266 Station 的主机名称 38..........................................................
4.2.31. AT+CWCOUNTRY_CUR—设置 ESP8266 WiFi 国家码 38...............................................................
4.2.32. AT+CWCOUNTRY_DEF—设置默认的 ESP8266 WiFi 国家码，并保存到 ﬂash 39...........................
5. TCP/IP 功能 AT 指令
40............................................................................................................................
5.1. TCP/IP 指令⼀一览表 40....................................................................................................................................
5.2. TCP/IP 指令描述 41.......................................................................................................................................
5.2.1. AT+CIPSTATUS—查询⽹网络连接信息 41...........................................................................................
5.2.2. AT+CIPDOMAIN—域名解析功能 41.................................................................................................
5.2.3. AT+CIPSTART—建⽴立 TCP 连接，UDP 传输或 SSL 连接 42............................................................
5.2.4. AT+CIPSSLSIZE—设置 SSL Buﬀer 容量量.....................................................................................

---

<!-- page: 6 -->

5.2.5. AT+CIPSSLCCONF—配置 SSL Client........................................................................................
5.2.6. AT+CIPSEND—发送数据 45.............................................................................................................
5.2.7. AT+CIPSENDEX—发送数据 46........................................................................................................
5.2.8. AT+CIPSENDBUF—数据写⼊入 TCP 发包缓存 46..............................................................................
5.2.9. AT+CIPBUFRESET—重新计数 47....................................................................................................
5.2.10. AT+CIPBUFSTATUS—查询 TCP 发包缓存的状态 48.......................................................................
5.2.11. AT+CIPCHECKSEQ—查询写⼊入 TCP 发包缓存的某包是否发送成功 48...........................................
5.2.12. AT+CIPCLOSEMODE—设置 TCP 连接的断开⽅方式 49....................................................................
5.2.13. AT+CIPCLOSE—关闭 TCP/UDP/SSL 传输 49.................................................................................
5.2.14. AT+CIFSR—查询本地 IP 地址 50......................................................................................................
5.2.15. AT+CIPMUX—设置多连接 50...........................................................................................................
5.2.16. AT+CIPSERVER—建⽴立 TCP 服务器器 50............................................................................................
5.2.17. AT+CIPSERVERMAXCONN—设置服务器器允许建⽴立的最⼤大连接数 * 51.............................................
5.2.18. AT+CIPMODE—设置传输模式 51.....................................................................................................
5.2.19. AT+SAVETRANSLINK—保存透传到 Flash 52...................................................................................
5.2.20. AT+CIPSTO—设置 TCP 服务器器超时时间 53....................................................................................
5.2.21. AT+PING—Ping 功能 53...................................................................................................................
5.2.22. AT+CIUPDATE—通过 Wi-Fi 升级软件 53..........................................................................................
5.2.23. AT+CIPDINFO—接收⽹网络数据时是否提示对端 IP 和端⼝口 54...........................................................
5.2.24. +IPD—接收⽹网络数据 54...................................................................................................................
5.2.25. AT+CIPRECVMODE—设置 TCP 连接的数据接收⽅方式 55................................................................
5.2.26. AT+CIPRECVDATA—被动接收模式时，读取缓存的 TCP 数据 55....................................................
5.2.27. AT+CIPRECVLEN—被动接收模式时，查询缓存 TCP 数据的⻓长度 56...............................................
5.2.28. AT+CIPSNTPCFG—设置时域和 SNTP 服务器器 56............................................................................
5.2.29. AT+CIPSNTPTIME—查询 SNTP 时间 56..........................................................................................
5.2.30. AT+CIPDNS_CUR—⾃自定义 DNS 服务器器，不不保存到 Flash 57.........................................................
5.2.31. AT+CIPDNS_DEF—⾃自定义 DNS 服务器器，保存到 Flash..............................................................

---

<!-- page: 7 -->

A. 附录 A................................................................................................................................................... B. 附录 B 60.................................................................................................................................................. C. Q&A......................................................................................................................................................

---

<!-- page: 8 -->

## 新增自定义 AT 指令

1. 前⾔言
前⾔言乐鑫官⽅方发布 ESP8266 AT 固件，供⽤用户直接下载使⽤用。同时，乐鑫也提供 AT ⼯工程供⽤用户在乐鑫 AT 的基础上，⾃自⾏行行开发客制化 AT 固件。 本⽂文包含客制化 AT 固件的⽅方法，AT 固件的烧录，以及乐鑫已有的 AT 指令集说明。
1.1. 客制化 AT 固件
1.1.1. 编译 AT ⼯工程 ⽤用户如需编译客制化 AT 源代码，新增⾃自定义的 AT 指令，请将 example 中的⽂文件夹 at 拷⻉贝到对应版本的 ESP8266_NONOS_SDK 根⽬目录下，再进⼊入 at ⽂文件夹进⾏行行开发及编译。详细编译说明，可参考 ESP8266 ⼊入⻔门指南。
1.1.2. 客制化功能 • OTA 功能： - 乐鑫发布的官⽅方 AT 固件，默认⽀支持使⽤用 AT+CIUPDATE 指令，从乐鑫云下载升级到新版本的 AT 固件。 - 如果⽤用户⾃自⾏行行客制化 AT 固件，则需要⾃自⾏行行实现 OTA 升级功能，从⽤用户⾃自⼰己的云端下载升级⾃自定义的新版本固件。乐鑫在 at_upgrade.c 中提供了了 OTA 示例例，以供参考 。 • SmartConﬁg 功能： - 乐鑫发布的官⽅方 AT 固件，默认⽀支持 AT+CWSTARTSMART 和 AT+CWSTOPSMART 指令. - 如果⽤用户⽆无需 SmartConﬁg 功能，可以⾃自⾏行行重新编译 at，在 user_conﬁg.h 中关闭 CONFIG_AT_SMARTCONFIG_COMMAND_ENABLE，从⽽而减⼩小 bin size，节省内存。
1.1.3. 新增⾃自定义 AT 指令 ⾃自定义 AT 指令命名时，使⽤用英⽂文字符，请勿使⽤用其他特殊字符或数字。 ⚠ 注意： • 请确保正确的 BIN (/ESP8266_NONOS_SDK/bin/at) 已经参考 ESP8266_NONOS_SDK/bin/at 中 readme.txt 烧录到 ESP8266 模块，再执⾏行行⽂文档中的 AT 指令。 • AT 底层已占⽤用 system_os_task 优先级 0 和 1，如果⽤用户基于 AT 开发，仅⽀支持建⽴立⼀一个优先级为 2 的任务。 Espressif! /!

---

<!-- page: 9 -->

## 烧录 AT 固件

1. 前⾔言
AT 基于 ESP8266_NONOS_SDK 编译，ESP8266_NONOS_SDK/example/at 中提供了了开发者⾃自定义 AT 指令的示例例。乐鑫原本提供的 AT 指令以库⽂文件 libat.a 的形式提供，将包含在编译⽣生成的 AT BIN 固件中。 /ESP8266_NONOS_SDK/examples/at/user/user_main.c 中提供了了实现⾃自定义 AT 指令的示例例，可参考实现。结构体 at_funcationType ⽤用于定义⼀一条指令的四种类型，类型定义如下表所示。
1.2. 烧录 AT 固件参考 ESP8266_NONOS_SDK/bin/at/readme.txt 进⾏行行烧录，请使⽤用乐鑫官⽅方烧录⼯工具，烧录时注意选择对应的 Flash ⼤大⼩小。 乐鑫官⽅方烧录⼯工具链接：

http://espressif.com/zh-hans/support/download/other-tools?keys=&ﬁeld_type_tid%5B%5D=14。 从 ESP8266_NONOS_SDK_V3.0.0，AT_V1.7 起，由于 AT bin size 增⼤大，AT 默认只⽀支持 1024 KB + 1024 KB 的 ﬂash map。 类型定义类型描述说明 at_testCmd 测试指令对应指令 AT+TEST=？ AT 示例例中注册的实现回调 at_testCmdTest 建议指令功能返回参数的取值范围若此参数注册为 NULL，则⽆无测试指令 at_queryCmd 查询指令对应指令 AT+TEST？ AT 示例例中注册的实现回调 at_queryCmdTest 建议指令功能返回当前值若此参数注册为 NULL，则⽆无查询指令 at_setupCmd 设置指令对应指令格式 AT+TEST=parameter1,parameter2,… AT 示例例中注册的实现回调 at_setupCmdTest 建议指令功能设置参数值若此参数注册为 NULL，则⽆无设置指令 at_exeCmd 执⾏行行指令对应指令 AT+TEST AT 示例例中注册的实现回调 at_exeCmdTest 建议指令功能执⾏行行某项操作若此参数注册为 NULL，则⽆无执⾏行行指令 Espressif! /!

---

<!-- page: 10 -->

## 4 Mbit Flash

1. 前⾔言
1.2.1. 16 Mbit Flash, Map: 1024 KB + 1024 KB 使⽤用 Espressif 官⽅方烧录⼯工具，烧录时选择 Flash size : 16 Mbit-C1。
1.2.2. 32 Mbit Flash, Map: 1024 KB + 1024 KB 使⽤用 Espressif 官⽅方烧录⼯工具，烧录时选择 Flash size：32 Mbit-C1。
1.2.3. 4 Mbit Flash 从 ESP8266_NONOS_SDK_V2.0.0，AT_V1.3 起，AT 固件可以使⽤用 4 Mbit Flash，但不不⽀支持升级功能。 BIN 烧录地址说明 blank.bin 0x1FB000 初始化 RF_CAL 参数区 esp_init_data_default.bin 0x1FC000 初始化其他射频参数区，⾄至少烧录⼀一次。 当 RF_CAL 参数区初始化烧录时，本区域也需烧录。 blank.bin 0xFE000 初始化⽤用户参数区，详⻅见附录 blank.bin 0x1FE000 初始化系统参数区，详⻅见附录 boot.bin 0x00000 主程序，位于 /bin/at user1.2048.new.5.bin 0x01000 主程序，位于 /bin/at/1024+1024 BIN 烧录地址说明 blank.bin 0x3FB000 初始化 RF_CAL 参数区 esp_init_data_default.bin 0x3FC000 初始化其他射频参数区，⾄至少烧录⼀一次。 当 RF_CAL 参数区初始化烧录时，本区域也需烧录。 blank.bin 0xFE000 初始化⽤用户参数区，详⻅见附录 blank.bin 0x3FE000 初始化系统参数区，详⻅见附录 boot.bin 0x00000 主程序，位于 /bin/at user1.2048.new.5.bin 0x01000 主程序，位于 /bin/at/1024+1024 BIN 烧录地址说明 blank.bin 0x78000 初始化 RF_CAL 参数区。 esp_init_data_default.bin 0x7C000 初始化其他射频参数区，⾄至少烧录⼀一次。 当 RF_CAL 参数区初始化烧录时，本区域也需烧录。 blank.bin 0x7A000 初始化⽤用户参数区，详⻅见附录。 BIN Espressif! /!

---

<!-- page: 11 -->

## 32 Mbit Flash, Map: 512 KB + 512 KB

1. 前⾔言
1.2.4. 8 Mbit Flash 固件升级功能（对应指令 AT+CIUPDATE）要求 Flash 容量量为 8 Mbit 或以上，采⽤用 boot mode 的烧录 ⽅方式。使⽤用 Espressif 官⽅方烧录⼯工具，烧录时选择 Flash size：8 Mbit。
1.2.5. 16 Mbit Flash, Map: 512 KB + 512 KB 使⽤用 Espressif 官⽅方烧录⼯工具，烧录时选择 Flash size：16 Mbit。
1.2.6. 32 Mbit Flash, Map: 512 KB + 512 KB 使⽤用 Espressif 官⽅方烧录⼯工具，烧录时选择 Flash size：32 Mbit。 blank.bin 0x7E000 初始化系统参数区，详⻅见附录。 eagle.ﬂash.bin 0x00000 主程序，位于 /bin/at/noboot。 eagle.irom0text.bin 0x10000 主程序，位于 /bin/at/noboot。 烧录地址说明 BIN BIN 烧录地址说明 blank.bin 0xFB000 初始化 RF_CAL 参数区 esp_init_data_default.bin 0xFC000 初始化其他射频参数区，⾄至少烧录⼀一次。 当 RF_CAL 参数区初始化烧录时，本区域也需烧录。 blank.bin 0x7E000 初始化⽤用户参数区，详⻅见附录 blank.bin 0xFE000 初始化系统参数区，详⻅见附录 boot.bin 0x00000 主程序，位于 /bin/at user1.1024.new.2.bin 0x01000 主程序，位于 /bin/at/512+512 BIN 烧录地址说明 blank.bin 0x1FB000 初始化 RF_CAL 参数区 esp_init_data_default.bin 0x1FC000 初始化其他射频参数区，⾄至少烧录⼀一次。 当 RF_CAL 参数区初始化烧录时，本区域也需烧录。 blank.bin 0x7E000 初始化⽤用户参数区，详⻅见附录 blank.bin 0x1FE000 初始化系统参数区，详⻅见附录 boot.bin 0x00000 主程序，位于 /bin/at user1.1024.new.2.bin 0x01000 主程序，位于 /bin/at/512+512 Espressif! /!

---

<!-- page: 12 -->

## 32 Mbit Flash, Map: 512 KB + 512 KB

1. 前⾔言
BIN 烧录地址说明 blank.bin 0x3FB000 初始化 RF_CAL 参数区 esp_init_data_default.bin 0x3FC000 初始化其他射频参数区，⾄至少烧录⼀一次。 当 RF_CAL 参数区初始化烧录时，本区域也需烧录。 blank.bin 0x7E000 初始化⽤用户参数区，详⻅见附录 blank.bin 0x3FE000 初始化系统参数区，详⻅见附录 boot.bin 0x00000 主程序，位于 /bin/at user1.1024.new.2.bin 0x01000 主程序，位于 /bin/at/512+512 Espressif! /!

---

<!-- page: 13 -->

## 指令说明

2. 指令说明
指令说明 AT 指令可以细分为四种类型： 类型指令格式描述测试指令 AT+<x>=? 该命令⽤用于该命令⽤用于查询设置指令的参数以及取值范围。 查询指令 AT+<x>? 该命令⽤用于返回参数的当前值。 设置指令 AT+<x>=<…> 该命令⽤用于设置⽤用户⾃自定义的参数值。 执⾏行行指令 AT+<x> 该命令⽤用于执⾏行行受模块内部程序控制的变参数不不可变的功能。 ⚠ 注意： • 不不是每条 AT 指令都具备上述 4 种类型的命令。 • [ ] 括号内为缺省值，不不必填写或者可能不不显示。 • 使⽤用双引号表示字符串串数据 ”string”，例例如：AT+CWSAP="ESP756290","21030826",1,4 • 默认波特率为 115200。 • AT 指令必须⼤大写，并且以回⻋车换⾏行行符结尾（CR LF）。 Espressif! /!

---

<!-- page: 14 -->

## 基础 AT 指令一览表

3. 基础 AT 指令
基础 AT 指令
3.1. 基础 AT 指令⼀一览表指令描述 AT 测试 AT 启动 AT+RST 重启模块 AT+GMR 查看版本信息 AT+GSLP 进⼊入 Deep-sleep 模式 ATE 开关回显功能 AT+RESTORE 恢复出⼚厂设置 AT+UART_CUR UART 当前临时配置 AT+UART_DEF UART 默认配置，保存到 Flash AT+SLEEP 设置 sleep 模式 AT+WAKEUPGPIO 设置 GPIO 唤醒 Light-sleep 模式 AT+RFPOWER 设置 RF TX Power 上限 AT+RFVDD 根据 VDD33 设置 RF TX Power AT+SYSRAM 查询系统当前剩余内存 AT+SYSADC 查询 ADC 值 AT+SYSIOSETCFG 设置 IO ⼯工作模式 AT+SYSIOGETCFG 查询 IO ⼯工作模式 AT+SYSGPIODIR 设置 GPIO ⼯工作为输⼊入或输出 AT+SYSGPIOWRITE 设置 GPIO 的输出电平 AT+SYSGPIOREAD 读取 GPIO 的电平状态 AT+SYSMSG_CUR 设置当前系统消息 AT+SYSMSG_DEF 设置默认系统消息 Espressif! /!

---

<!-- page: 15 -->

## AT+GSLP—进入 Deep-sleep 模式

3. 基础 AT 指令
基础 AT 指令描述
3.2.1. AT—测试 AT 启动
3.2.2. AT+RST—重启模块
3.2.3. AT+GMR—查询版本信息
3.2.4. AT+GSLP—进⼊入 Deep-sleep 模式执⾏行行指令 AT 响应 OK 参数说明 - 执⾏行行指令 AT+RST 响应 OK 参数说明 - 执⾏行行指令 AT+GMR 响应 <AT version info> <SDK version info> <compile time> OK 参数说明 • <AT version info>：AT 版本信息 • <SDK version info>：SDK 版本信息 • <compile time>：编译⽣生成时间设置指令 AT+GSLP=<time> 响应 <time> OK 参数说明 <time>：设置 ESP8266 的睡眠时⻓长，单位：毫秒。ESP8266 会在休眠设定时⻓长后⾃自动唤醒。 注意 Deep-sleep 功能需要硬件⽀支持，将 XPD_DCDC 通过 0 欧姆电阻连接到 EXT_RSTB，⽤用作 Deep-sleep 唤醒。 Espressif! /!

---

<!-- page: 16 -->

## AT+RESTORE—恢复出厂设置

## 3. 基础 AT 指令
### 3.2.5. ATE—开关回显功能
| | |
|:---|:---|
| 执行指令 | `ATE` |
| 响应 | `OK` |
| 参数说明 | • `ATE0`：关闭回显<br>• `ATE1`：开启回显 |
### 3.2.6. AT+RESTORE—恢复出厂设置
| | |
|:---|:---|
| 执行指令 | `AT+RESTORE` |
| 响应 | `OK` |
| 说明 | 恢复出厂设置，将擦除所有保存到 Flash 的参数，恢复为默认参数。<br>恢复出厂设置会导致机器重启。 |

---

<!-- page: 17 -->

## AT+UART_CUR—设置 UART 当前临时设置，不保存到 Flash

3. 基础 AT 指令
3.2.7. AT+UART_CUR—设置 UART 当前临时设置，不不保存到 Flash 指令查询指令： AT+UART_CUR? 设置指令： AT+UART_CUR=<baudrate>,<databits>,<stopbits>,<parity>,<flow control> 响应 +UART_CUR:<baudrate>,<databits>,< stopbits>,<parity>,<flow control> OK OK 注意查询返回的响应是 UART 实际参数值，由于时钟分频的原因，UART 实际参数值与设置值有⼀一定误差，是正常情况。 例例如，设置 UART 波特率为 115200 时，查询实际波特率值为 115273。 参数说明 • <baudrate>：UART 波特率 • <databits>：数据位 ‣ 5：5 bit 数据位 ‣ 6：6 bit 数据位 ‣ 7：7 bit 数据位 ‣ 8：8 bit 数据位 • <stopbits>：停⽌止位 ‣ 1：1 bit 停⽌止位 ‣ 2：1.5 bit 停⽌止位 ‣ 3：2 bit 停⽌止位 • <parity>：校验位 ‣ 0：None ‣ 1：Odd ‣ 2：Even • <flow control>：流控 ‣ 0：不不使能流控 ‣ 1：使能 RTS ‣ 2：使能 CTS ‣ 3：同时使能 RTS 和 CTS 注意
1. 本设置不不保存在 Flash。
2. 使⽤用流控需要硬件⽀支持流控：
‣ MTCK 为 UART0 CTS ‣ MTDO 为 UART0 RTS
3. 波特率⽀支持范围：110~115200*40。
示例例 AT+UART_CUR=115200,8,1,0,3 Espressif /!

---

<!-- page: 18 -->

## AT+UART_DEF—设置 UART 配置，保存到 Flash

3. 基础 AT 指令
3.2.8. AT+UART_DEF—设置 UART 配置，保存到 Flash 指令查询指令： AT+UART_DEF? 设置指令： AT+UART_DEF=<baudrate>,<databits>,<stopbits>,<parity>,<flow control> 响应 +UART_DEF:<baudrate>,<databits>,<s topbits>,<parity>,<flow control> OK OK 参数说明 • <baudrate>：UART 波特率 • <databits>：数据位 ‣ 5：5 bit 数据位 ‣ 6：6 bit 数据位 ‣ 7：7 bit 数据位 ‣ 8：8 bit 数据位 • <stopbits>：停⽌止位 ‣ 1：1 bit 停⽌止位 ‣ 2：1.5 bit 停⽌止位 ‣ 3：2 bit 停⽌止位 • <parity>：校验位 ‣ 0：None ‣ 1：Odd ‣ 2：Even • <flow control>：流控 ‣ 0：不不使能流控 ‣ 1：使能 RTS ‣ 2：使能 CTS ‣ 3：同时使能 RTS 和 CTS 注意
1. 本设置将保存在 Flash user parameter 区，重新上电后仍⽣生效。
2. 使⽤用流控需要硬件⽀支持流控：
‣ MTCK 为 UART0 CTS ‣ MTDO 为 UART0 RTS
3. 波特率⽀支持范围：110~115200*40。
示例例 AT+UART_DEF=115200,8,1,0,3 Espressif /!

---

<!-- page: 19 -->

## AT+WAKEUPGPIO—设置 GPIO 唤醒 Light-sleep 模式

3. 基础 AT 指令
3.2.9. AT+SLEEP—设置 sleep 模式
3.2.10. AT+WAKEUPGPIO—设置 GPIO 唤醒 Light-sleep 模式指令查询指令： AT+SLEEP? 设置指令： AT+SLEEP=<sleep mode> 响应当前 sleep 模式 OK OK 或 ERROR 参数说明 <sleep mode>: ‣ 0：禁⽤用休眠模式 ‣ 1：Light-sleep 模式 ‣ 2：Modem-sleep 模式注意 Sleep 模式仅在单 Station 模式下⽣生效。默认为 Modem-sleep 模式。 示例例 AT+SLEEP=0 设置指令 AT+WAKEUPGPIO=<enable>,<trigger_GPIO>,<trigger_level>[,<awake_GPIO>,<awake_level>] 响应 OK 参数说明 • <enable> ‣ 0：禁⽤用 GPIO 唤醒 Light-sleep 功能 ‣ 1：使能 GPIO 唤醒 Light-sleep 功能 • <trigger_GPIO> ‣ 设置⽤用于唤醒 Light-sleep 的 GPIO，有效范围：[0, 15] • <trigger_level> ‣ 0：低电平唤醒 ‣ 1：⾼高电平唤醒 • [<awake_GPIO>] ‣ 选填参数，设置 Light-sleep 唤醒后的标志 GPIO，有效范围：[0, 15] • [<awake_level>] ‣ 选填参数 ‣ 0：Light-sleep 唤醒后置为低电平 ‣ 1：Light-sleep 唤醒后置为⾼高电平 Espressif /!

---

<!-- page: 20 -->

## AT+RFVDD—根据 VDD33 设置 RF TX Power

3. 基础 AT 指令
3.2.11. AT+RFPOWER—设置 RF TX Power 上限
3.2.12. AT+RFVDD—根据 VDD33 设置 RF TX Power 注意 • Light sleep 唤醒过程约 5 ms，请等待⾄至少 5ms 后再发送 AT 指令。 • <trigger_GPIO> 与 <awake_GPIO> 不不能相同 • 由 <trigger_GPIO> 触发 ESP8266 从 Light-sleep 唤醒之后，如需再次进⼊入休眠时， ESP8266 将判断 <trigger_GPIO> 的状态： ‣ 如果 <trigger_GPIO> 仍然处于唤醒状态，则进⼊入 Modem-sleep 休眠； ‣ 如果 <trigger_GPIO> 不不处于唤醒状态，则进⼊入 Light-sleep 休眠。 示例例 • 设置 GPIO0 低电平唤醒 Light-sleep 模式： AT+WAKEUPGPIO=1,0,0 • 设置 GPIO0 ⾼高电平唤醒 Light-sleep 模式，唤醒后，将 GPIO13 设置为⾼高电平： AT+WAKEUPGPIO=1,0,1,13,1 • 取消 GPIO 唤醒 Light-sleep 模式的功能： AT+WAKEUPGPIO=0 设置指令 AT+RFPOWER=<TX Power> 响应 OK 参数说明 <TX Power>：RF TX Power 值，参数范围：[0, 82]，单位：0.25 dBm 注意 RF TX Power 的设置并不不精准，此时设置的是 RF TX Power 的最⼤大值，实际值可能⼩小于设置值。 示例例 AT+RFPOWER=50 指令查询指令： AT+RFVDD? 功能：查询 ESP8266 VDD33 的值。 设置指令： AT+RFVDD=<VDD33> 功能：ESP8266 根据传⼊入的 <VDD33> 调整 RF TX Power。 执⾏行行指令： AT+RFVDD 功能：ESP8266 ⾃自动根据实际的 VDD33 调整 RF TX Power。 响应 +RFVDD:<VDD33> OK OK OK 参数说明 <VDD33>：VDD33 电压值， 单位：1/1024 V <VDD33>：VDD33 电压值，取值范围：[1900, 3300] - 注意本查询指令必须在 TOUT 管脚悬空的情况下使⽤用， 否则，查询返回⽆无效值。 - 本查询指令必须在 TOUT 管脚悬空的情况下使⽤用。 Espressif /!

---

<!-- page: 21 -->

## AT+SYSIOGETCFG—查询 IO 工作模式

3. 基础 AT 指令
3.2.13. AT+SYSRAM—查询系统当前剩余内存
3.2.14. AT+SYSADC—查询 ADC 值
3.2.15. AT+SYSIOSETCFG—设置 IO ⼯工作模式
3.2.16. AT+SYSIOGETCFG—查询 IO ⼯工作模式示例例 AT+RFVDD=2800 查询指令 AT+SYSRAM? 响应 +SYSRAM:<RAM> OK 参数说明 <RAM>：系统当前剩余内存，单位：byte 查询指令 AT+SYSADC? 响应 +SYSADC:<ADC> OK 参数说明 <ADC>：查询到的 ADC 值，单位：1/1024V 设置指令 AT+SYSIOSETCFG=<pin>,<mode>,<pull-up> 响应 OK 参数说明 • <pin>：IO 管脚号 • <mode>：IO ⼯工作模式 • <pull-up> ‣ 0：不不使能上拉 ‣ 1：使能上拉注意 AT+SYSIO 系列列指令的使⽤用，请参考 ESP8266 管脚清单。 示例例 AT+SYSIOSETCFG=12,3,1 //设置 GPIO12 工作为 GPIO 模式设置指令 AT+SYSIOGETCFG=<pin> 响应 +SYSIOGETCFG:<pin>,<mode>,<pull-up> OK Espressif /!

---

<!-- page: 22 -->

## AT+SYSGPIOWRITE—设置 GPIO 的输出电平

3. 基础 AT 指令
3.2.17. AT+SYSGPIODIR—设置 GPIO ⼯工作为输⼊入或输出
3.2.18. AT+SYSGPIOWRITE—设置 GPIO 的输出电平参数说明 • <pin>：IO 管脚号 • <mode>：IO ⼯工作模式 • <pull-up> ‣ 0：不不使能上拉 ‣ 1：使能上拉注意 AT+SYSIO 系列列指令的使⽤用，请参考 ESP8266 管脚清单。 设置指令 AT+SYSGPIODIR=<pin>,<dir> 响应 • 如果成功，提示 OK • 如果 IO 管脚不不处于 GPIO 模式，则提示 NOT GPIO MODE！ ERROR 参数说明 • <pin>：GPIO 号 • <dir>： ‣ 0：设置 GPIO 为输⼊入 ‣ 1：设置 GPIO 为输出注意 AT+SYSGPIO 系列列指令的使⽤用，请参考 ESP8266 管脚清单。 示例例

设置指令 AT+SYSGPIOWRITE=<pin>,<level> 响应 • 如果成功，提示 OK • 如果 IO 管脚不不处于输出模式，则提示 NOT OUTPUT！ ERROR Espressif /!

| AT+SYSIOSETCFG=12,3,1 | //设置 GPIO12 工作为 GPIO 模式 |
| --- | --- |
| AT+SYSGPIODIR=12,0 | //设置 GPIO12 为输入 |

---

<!-- page: 23 -->

## AT+SYSGPIOREAD—读取 GPIO 的电平状态

3. 基础 AT 指令
3.2.19. AT+SYSGPIOREAD—读取 GPIO 的电平状态参数说明 • <pin>：GPIO 号 • <level>： ‣ 0：低电平 ‣ 1：⾼高电平注意 AT+SYSGPIO 系列列指令的使⽤用，请参考 ESP8266 管脚清单。 示例例

设置指令 AT+SYSGPIOREAD=<pin> 响应 • 如果成功，返回 +SYSGPIOREAD:<pin>,<dir>,<level> OK • 如果 IO 管脚不不处于输出模式，则提示 NOT GPIO MODE！ ERROR 参数说明 • <pin>：GPIO 号 • <dir>： ‣ 0：设置 GPIO 为输⼊入 ‣ 1：设置 GPIO 为输出 • <level>： ‣ 0：低电平 ‣ 1：⾼高电平注意 AT+SYSGPIO 系列列指令的使⽤用，请参考 ESP8266 管脚清单。 示例例

AT+SYSGPIOREAD=12 Espressif /!

| AT+SYSIOSETCFG=12,3,1 | //设置 GPIO12 工作为 GPIO 模式 |
| --- | --- |
| AT+SYSGPIODIR=12,1 | //设置 GPIO12 为输出 |
| AT+SYSGPIOWRITE=12,1 | //设置 GPIO12 输出高电平 |

| AT+SYSIOSETCFG=12,3,1 | //设置 GPIO12 工作为 GPIO 模式 |
| --- | --- |
| AT+SYSGPIODIR=12,0 | //设置 GPIO12 为输入 |

---

<!-- page: 24 -->

## AT+SYSMSG_DEF—设置默认系统消息，保存到 flash

3. 基础 AT 指令
3.2.20. AT+SYSMSG_CUR—设置当前系统消息，不不保存到 ﬂash
3.2.21. AT+SYSMSG_DEF—设置默认系统消息，保存到 ﬂash 设置指令 AT+SYSMSG_CUR=<n> 响应 OK 参数说明 <n>： • bit0：控制退出透传的消息 ‣ 若 bit0 为 0，退出透传时，⽆无提示消息；默认为 0 ‣ 若 bit0 为 1，退出透传时，提示消息 +QUITT // Quit transparent transmission • bit1：控制建⽴立⽹网络连接的消息 ‣ 若 bit1 为 0，⽹网络连接建⽴立时，提示消息 <Link_ID>,CONNECT；默认为 0 ‣ 若 bit1 为 1，⽹网络连接建⽴立时，提示消息 +LINK_CONN:<status_type>,<link_id>,"UDP/TCP/SSL",<c/s>,<remote_ip>,<remote_port>,<local_port>；
- <status_type> 为 0 表示连接成功，为 1 表示连接失败；
- <c/s> 为 0 表示 ESP 作为 client，为 1 表示 ESP 作为 server。
注意本设置不不保存到 ﬂash 中，重新上电后失效。 示例例 AT+SYSMSG_CUR=3 设置指令 AT+SYSMSG_DEF=<n> 响应 OK 参数说明 <n>： • bit0：控制退出透传的消息 ‣ 若 bit0 为 0，退出透传时，⽆无提示消息；默认为 0 ‣ 若 bit0 为 1，退出透传时，提示消息 +QUITT // Quit transparent transmission • bit1：控制建⽴立⽹网络连接的消息 ‣ 若 bit1 为 0，⽹网络连接建⽴立时，提示消息 <Link_ID>, CONNECT；默认为 0 ‣ 若 bit1 为 1，⽹网络连接建⽴立时，提示消息 +LINK_CONN:<status_type>,<link_id>,"UDP/TCP/SSL",<c/s>,<remote_ip>,<remote_port>,<local_port>；
- <status_type> 为 0 表示连接成功，为 1 表示连接失败；
- <c/s> 为 0 表示 ESP 作为 client，为 1 表示 ESP 作为 server。
注意本设置保存到 ﬂash ⽤用户参数区，重新上电后仍然有效。 示例例 AT+SYSMSG_DEF=3 Espressif /!

---

<!-- page: 25 -->

## 基础 Wi-Fi 功能 AT 指令一览表

4. Wi-Fi 功能 AT 指令
基础 AT 指令
4.1. 基础 Wi-Fi 功能 AT 指令⼀一览表指令说明 AT+CWMODE_CUR 设置 Wi-Fi 模式 (STA/AP/STA+AP)，不不保存到 Flash AT+CWMODE_DEF 设置 Wi-Fi 模式 (STA/AP/STA+AP)，保存到 Flash AT+CWJAP_CUR 连接 AP，不不保存到 Flash AT+CWJAP_DEF 连接 AP，保存到 Flash AT+CWLAPOPT 设置 AT+CWLAP 指令扫描结果的属性 AT+CWLAP 扫描附近的 AP 信息 AT+CWQAP 与 AP 断开连接 AT+CWSAP_CUR 设置 ESP8266 SoftAP 配置，不不保存到 Flash AT+CWSAP_DEF 设置 ESP8266 SoftAP 配置，保存到 Flash AT+CWLIF 获取连接到 ESP8266 SoftAP 的 station 的信息 AT+CWDHCP_CUR 设置 DHCP，不不保存到 Flash AT+CWDHCP_DEF 设置 DHCP，保存到 Flash AT+CWDHCPS_CUR 设置 ESP8266 SoftAP DHCP 分配的 IP 范围，不不保存到 Flash AT+CWDHCPS_DEF 设置 ESP8266 SoftAP DHCP 分配的 IP 范围，保存到 Flash AT+CWAUTOCONN 设置上电时是否⾃自动连接 AP AT+CIPSTAMAC_CUR 设置 ESP8266 Station 的 MAC 地址，不不保存到 Flash AT+CIPSTAMAC_DEF 设置 ESP8266 Station 的 MAC 地址，保存到 Flash AT+CIPAPMAC_CUR 设置 ESP8266 SoftAP 的 MAC 地址，不不保存到 Flash AT+CIPAPMAC_DEF 设置 ESP8266 SoftAP 的 MAC 地址，保存到 Flash AT+CIPSTA_CUR 设置 ESP8266 Station 的 IP 地址，不不保存到 Flash AT+CIPSTA_DEF 设置 ESP8266 Station 的 IP 地址，保存到 Flash AT+CIPAP_CUR 设置 ESP8266 SoftAP 的 IP 地址，不不保存到 Flash Espressif /!

---

<!-- page: 26 -->

## 基础 Wi-Fi 功能 AT 指令一览表

4. Wi-Fi 功能 AT 指令
AT+CIPAP_DEF 设置 ESP8266 SoftAP 的 IP 地址，保存到 Flash AT+CWSTARTSMART 开始 SmartConﬁg AT+CWSTOPSMART 停⽌止 SmartConﬁg AT+CWSTARTDISCOVER 开启可被局域⽹网内的微信探测的模式 AT+CWSTOPDISCOVER 关闭可被局域⽹网内的微信探测的模式 AT+WPS 设置 WPS 功能 AT+MDNS 设置 MDNS 功能 AT+CWHOSTNAME 设置 ESP8266 Station 的主机名称 AT+CWCOUNTRY_CUR 设置 ESP8266 当前 WiFi 国家码 AT+CWCOUNTRY_DEF 设置 ESP8266 默认 WiFi 国家码 Espressif /!

---

<!-- page: 27 -->

## AT+CWMODE_DEF—设置当前 Wi-Fi 模式并保存到 Flash

4. Wi-Fi 功能 AT 指令
基础 Wi-Fi 功能 AT 指令描述
4.2.1. AT+CWMODE_CUR—设置当前 Wi-Fi 模式，不不保存到 Flash
4.2.2. AT+CWMODE_DEF—设置当前 Wi-Fi 模式并保存到 Flash 指令测试指令： AT+CWMODE_CUR=? 查询指令： AT+CWMODE_CUR? 功能：查询 ESP8266 当前 Wi-Fi 模式。 设置指令： AT+CWMODE_CUR=<mode> 功能：设置 ESP8266 当前 Wi-Fi 模式。 响应 +CWMODE_CUR:<mode> 取值列表 OK +CWMODE_CUR:<mode> OK OK 参数说明 <mode>： ‣ 1：Station 模式 ‣ 2：SoftAP 模式 ‣ 3：SoftAP+Station 模式注意本设置不不保存到 Flash。 示例例 AT+CWMODE_CUR=3 指令测试指令： AT+CWMODE_DEF=? 查询指令： AT+CWMODE_DEF? 功能：查询 ESP8266 当前 Wi-Fi 模式。 设置指令： AT+CWMODE_DEF=<mode> 功能：设置 ESP8266 当前 Wi-Fi 模式。 响应 +CWMODE_DEF:<mode> 取值列表 OK +CWMODE_DEF:<mode> OK OK 参数说明 <mode>： ‣ 1：Station 模式 ‣ 2：SoftAP 模式 ‣ 3：SoftAP+Station 模式注意本设置保存到 Flash system parameter 区域。 示例例 AT+CWMODE_DEF=3 Espressif /!

---

<!-- page: 28 -->

## AT+CWJAP_CUR—临时连接 AP

4. Wi-Fi 功能 AT 指令
4.2.3. AT+CWJAP_CUR—临时连接 AP 指令查询指令： AT+CWJAP_CUR? 功能：查询 ESP8266 Station 已连接的 AP 信息。 设置指令： AT+CWJAP_CUR=<ssid>,<pwd>,[<bssid>][,<pci_en>] 功能：设置 ESP8266 Station 需连接的 AP。 响应 +CWJAP_CUR:<ssid>,<bssid>,<channel>,<rssi
>
OK OK 或者 +CWJAP_CUR:<error code> FAIL 参数说明 • <ssid>：字符串串参数，AP 的 SSID • <bssid>：AP 的 MAC 地址 • <channel>：信道号 • <rssi>：信号强度 • <ssid>：⽬目标 AP 的 SSID • <pwd>：密码最⻓长 64 字节 ASCII • [<bssid>]：选填参数，⽬目标 AP 的 MAC 地址，⼀一般⽤用于有多个 SSID 相同的 AP 的情况 • [<pci_en>]：选填参数，不不允许连接 WEP 和 open 的路路由器器，可⽤用于 PCI 认证 • <error code>：（仅供参考，并不不可靠） ‣ 1：连接超时 ‣ 2：密码错误 ‣ 3：找不不到⽬目标 AP ‣ 4：连接失败参数设置需要开启 Station 模式，若 SSID 或者 password 中含有特殊符号，例例如 , 或者 “ 或者 \ 时， 需要进⾏行行转义，其它字符转义⽆无效。 注意本设置不不保存到 Flash。 示例例 AT+CWJAP_CUR="abc","0123456789" 例例如，⽬目标 AP 的 SSID 为 "ab\,c"，password 为 "0123456789"\"，则指令如下： AT+CWJAP_CUR="ab\\\,c","0123456789\"\\" 如果有多个 AP 的 SSID 均为 "abc"，可通过 BSSID 确定⽬目标 AP： AT+CWJAP_CUR="abc","0123456789","ca:d7:19:d8:a6:44" Espressif /!

---

<!-- page: 29 -->

## AT+CWJAP_DEF—连接 AP，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.4. AT+CWJAP_DEF—连接 AP，保存到 Flash 指令查询指令： AT+CWJAP_DEF? 功能：查询 ESP8266 Station 已连接的 AP 信息。 设置指令： AT+CWJAP_DEF=<ssid>,<pwd>[,<bssid>][,<pci_en>] 功能：设置 ESP8266 Station 需连接的 AP。 响应 +CWJAP_DEF:<ssid>,<bssid>,<channel>,<rss i> OK OK 或者 +CWJAP_DEF:<error code> FAIL 参数说明 • <ssid>：字符串串参数，AP 的 SSID • <bssid>：AP 的 MAC 地址 • <channel>：信道号 • <rssi>：信号强度 • <ssid>：⽬目标 AP 的 SSID • <pwd>：密码最⻓长 64 字节 ASCII • [<bssid>]：⽬目标 AP 的 MAC 地址，⼀一般⽤用于有多个 SSID 相同的 AP 的情况 • [<pci_en>]：选填参数，不不允许连接 WEP 和 open 的路路由器器，可⽤用于 PCI 认证 • <error code>：（仅供参考，并不不可靠） ‣ 1：连接超时 ‣ 2：密码错误 ‣ 3：找不不到⽬目标 AP ‣ 4：连接失败参数设置需要开启 Station 模式，若 SSID 或者 password 中含有特殊符号，例例如 , 或者 “ 或者 \ 时， 需要进⾏行行转义，其它字符转义⽆无效。 注意本设置保存到 Flash 系统参数区。 示例例 AT+CWJAP_DEF="abc","0123456789" 例例如，⽬目标 AP 的 SSID 为 "ab\,c"，password 为 "0123456789"\"，则指令如下： AT+CWJAP_DEF="ab\\\,c","0123456789\"\\" 如果有多个 AP 的 SSID 均为 "abc"，可通过 BSSID 确定⽬目标 AP： AT+CWJAP_DEF="abc","0123456789","ca:d7:19:d8:a6:44" Espressif /!

---

<!-- page: 30 -->

## AT+CWLAPOPT—设置 CWLAP 指令的属性

4. Wi-Fi 功能 AT 指令
4.2.5. AT+CWLAPOPT—设置 CWLAP 指令的属性设置指令 AT+CWLAPOPT=<sort_enable>,<mask> 响应 OK 参数说明 • <sort_enable>：指令 AT+CWLAP 的扫描结果是否按照信号强度 RSSI 值排序： ‣ 0：不不排序 ‣ 1：为根据 RSSI 排序 • <mask>：对应 bit 若为 1，则指令 AT+CWLAP 的扫描结果显示相关属性，对应 bit 若为 0，则不不显示。具体如下： ‣ bit 0：设置 AT+CWLAP 的扫描结果是否显示 <ecn> ‣ bit 1：设置 AT+CWLAP 的扫描结果是否显示 <ssid> ‣ bit 2：设置 AT+CWLAP 的扫描结果是否显示 <rssi> ‣ bit 3：设置 AT+CWLAP 的扫描结果是否显示 <mac> ‣ bit 4：设置 AT+CWLAP 的扫描结果是否显示 <channel> ‣ bit 5：设置 AT+CWLAP 的扫描结果是否显示 <freq offset> ‣ bit 6：设置 AT+CWLAP 的扫描结果是否显示 <freq calibration> ‣ bit 7：设置 AT+CWLAP 的扫描结果是否显示 <pairwise_cipher> ‣ bit 8：设置 AT+CWLAP 的扫描结果是否显示 <group_cipher> ‣ bit 9：设置 AT+CWLAP 的扫描结果是否显示 <bgn> ‣ bit 10：设置 AT+CWLAP 的扫描结果是否显示 <wps> 示例例 AT+CWLAPOPT=1,2047 第⼀一个参数为 1，表示后续如果使⽤用 AT+CWLAP 指令，扫描结果将按照信号强度 RSSI 值排序； 第⼆二个参数为 2047，即 0x7FF，表示 <mask> 的相关 bit 全部置为 1，后续如果使⽤用 AT+CWLAP 指令，扫描结果将显示所有参数。 Espressif /!

---

<!-- page: 31 -->

## AT+CWLAP—扫描当前可用的 AP

4. Wi-Fi 功能 AT 指令
4.2.6. AT+CWLAP—扫描当前可⽤用的 AP 指令设置指令： AT+CWLAP=<ssid>[,<mac>,<channel>,<scan_ type>,<scan_time_min>,<scan_time_max>] 功能：列列出符合特定条件的 AP。 执⾏行行指令： AT+CWLAP 功能：列列出当前可⽤用的 AP。 响应 +CWLAP:<ecn>,<ssid>,<rssi>,<mac>,<chann el>,<freq offset>,<freq cali>,<pairwise_cipher>, <group_cipher>,<bgn>,<wps> OK +CWLAP:<ecn>,<ssid>,<rssi>,<mac>,<channel>,<fre q offset>, <freq cali>,<pairwise_cipher>, <group_cipher>,<bgn>,<wps> OK 参数说明 • [<scan_type>] : 选填参数 ‣ 0: active scan ‣ 1: passive scan • [<scan_time_min>] : 选填参数，单位 ms，范围 [0,1500] ‣ 对于 active scan，此参数为每个信道的最⼩小扫描时间；默认值为 0； ‣ 对于 passive scan，此参数⽆无效 • [<scan_time_max>] : 选填参数，单位 ms，范围 [0,1500] ‣ 对于 active scan，此参数为每个信道的最⼤大扫描时间；当设置为 0 时，采⽤用默认值 120ms; ‣ 对于 passive scan，此参数为每个信道扫描的时间；默认值为 360ms • <ecn>：加密⽅方式 ‣ 0：OPEN ‣ 1：WEP ‣ 2：WPA_PSK ‣ 3：WPA2_PSK ‣ 4：WPA_WPA2_PSK ‣ 5：WPA2_Enterprise（⽬目前 AT 不不⽀支持连接这种加密 AP） • <ssid>：字符串串参数，AP 的 SSID • <rssi>：信号强度 • <mac>：字符串串参数，AP 的 MAC 地址 • <channel>：信道号 • <freq offset>：AP 频偏，单位：kHz。此数值除以 2.4，可得到 ppm 值 • <freq cali>：频偏校准值 • <pairwise_cipher>: ‣ 0：CIPHER_NONE ‣ 1：CIPHER_WEP40 ‣ 2：CIPHER_WEP104 ‣ 3：CIPHER_TKIP ‣ 4：CIPHER_CCMP ‣ 5：CIPHER_TKIP_CCMP ‣ 6：CIPHER_UNKNOWN • <group_cipher>: 定义与 <pairwise_cipher> 相同 • <bgn>: ‣ bit0 代表 b 模式; bit1 代表 g 模式; bit2 代表 n 模式 ‣ 若对应 bit 为 1，表示该模式使能；若对应 bit 为 0，则该模式未使能。 • <wps>：0，WPS 未使能；1，WPS 使能 Espressif /!

---

<!-- page: 32 -->

## AT+CWQAP—断开与 AP 的连接

4. Wi-Fi 功能 AT 指令
4.2.7. AT+CWQAP—断开与 AP 的连接注意 • scan_time_min 不不能⼤大于 scan_time_max，即要求 scan_time_max >= scan_time_min。 • 若 scan_time_min 和 scan_time_max 设置均为 0，则采⽤用默认值，默认值具体如下： ‣ 对于 active scan，每个信道的最⼩小扫描时间是 0，最⼤大扫描时间是 120ms ‣ 对于 passive scan，每个信道扫描的时间是 360ms 示例例 AT+CWLAP="WiFi","ca:d7:19:d8:a6:44",6,0,50,120, 或者查找指定 SSID 的 AP： AT+CWLAP="WiFi" 或者使能 passive scan 模式： AT+CWLAP=,,,1,, 执⾏行行指令 AT+CWQAP 响应 OK 参数说明 - Espressif /!

---

<!-- page: 33 -->

## AT+CWSAP_DEF—配置 ESP8266 SoftAP 当前参数，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.8. AT+CWSAP_CUR—配置 ESP8266 SoftAP 当前参数
4.2.9. AT+CWSAP_DEF—配置 ESP8266 SoftAP 当前参数，保存到 Flash 指令查询指令： AT+CWSAP_CUR? 功能：查询 ESP8266 SoftAP 的配置参数。 设置指令： AT+CWSAP_CUR=<ssid>,<pwd>,<chl>,<ecn>[, <max conn>][,<ssid hidden>] 功能：设置 ESP8266 SoftAP 的配置参数。 响应 +CWSAP_CUR:<ssid>,<pwd>,<chl>,<ecn>,<max conn>,<ssid hidden> OK 或 ERROR 参数说明 • <ssid>：字符串串参数，接⼊入点名称 • <pwd>：字符串串参数，密码⻓长度范围：8 ~ 64 字节 ASCII • <chl>：通道号 • <ecn>：加密⽅方式，不不⽀支持 WEP ‣ 0：OPEN ‣ 2：WPA_PSK ‣ 3：WPA2_PSK ‣ 4：WPA_WPA2_PSK • [<max conn>]（选填参数）：允许连⼊入 ESP8266 SoftAP 的最多 Station 数⽬目，取值范围 [1, 8]。 • [<ssid hidden>]（选填参数）：默认为 0，开启 ⼴广播 ESP8266 SoftAP SSID。 ‣ 0：⼴广播 SSID ‣ 1：不不⼴广播 SSID 同左。 ⚠ 注意： 指令只有在 SoftAP 模式开启后有效。 注意本设置不不保存到 Flash。 示例例 AT+CWSAP_CUR="ESP8266","1234567890",5,3 指令查询指令： AT+CWSAP_DEF? 功能：查询 ESP8266 SoftAP 的配置参数。 设置指令： AT+CWSAP_DEF=<ssid>,<pwd>,<chl>,<ecn>[, <max conn>][,<ssid hidden>] 功能：设置 ESP8266 SoftAP 的配置参数。 响应 +CWSAP_DEF:<ssid>,<pwd>,<chl>,<ecn>,<max conn>,<ssid hidden> OK 或 ERROR Espressif /!

---

<!-- page: 34 -->

## AT+CWSAP_DEF—配置 ESP8266 SoftAP 当前参数，保存到 Flash

4. Wi-Fi 功能 AT 指令
参数说明 • <ssid>：字符串串参数，接⼊入点名称 • <pwd>：字符串串参数，密码⻓长度范围：8 ~ 64 字节 ASCII • <chl>：通道号 • <ecn>：加密⽅方式，不不⽀支持 WEP ‣ 0：OPEN ‣ 2：WPA_PSK ‣ 3：WPA2_PSK ‣ 4：WPA_WPA2_PSK • [<max conn>]（选填参数）：允许连⼊入 ESP8266 SoftAP 的最多 Station 数⽬目，取值范围 [1, 8]。 • [<ssid hidden>]（选填参数）：默认为 0，开启 ⼴广播 ESP8266 SoftAP SSID。 ‣ 0：⼴广播 SSID ‣ 1：不不⼴广播 SSID 同左。 ⚠ 注意： 指令只有在 SoftAP 模式开启后有效。 注意本设置保存到 Flash system parameter 区域。 示例例 AT+CWSAP_DEF="ESP8266","1234567890",5,3 Espressif /!

---

<!-- page: 35 -->

## AT+CWDHCP_CUR—设置 DHCP，不保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.10. AT+CWLIF—查询连接到 ESP8266 SoftAP 的 Station 信息
4.2.11. AT+CWDHCP_CUR—设置 DHCP，不不保存到 Flash 执⾏行行指令 AT+CWLIF 响应 +CWLIF:<ip addr>,<mac> OK 参数说明 • <ip addr>：连接到 ESP8266 SoftAP 的 Station IP 地址 • <mac>：连接到 ESP8266 SoftAP 的 Station MAC 地址注意本指令⽆无法查询静态 IP，仅⽀支持在 ESP8266 SoftAP 和连⼊入的 Station DHCP 均使能的情况下有效。 指令查询指令： AT+CWDHCP_CUR? 设置指令： AT+CWDHCP_CUR=<mode>,<en> 功能：设置 DHCP。 响应 DHCP 是否使能 OK 参数说明 • Bit0： ‣ 0：SoftAP DHCP 关闭 ‣ 1：SoftAP DHCP 开启 • Bit1： ‣ 0：Station DHCP 关闭 ‣ 1：Station DHCP 开启 • <mode>： ‣ 0：设置 ESP8266 SoftAP ‣ 1：设置 ESP8266 Station ‣ 2：设置 ESP8266 SoftAP 和 Station • <en>： ‣ 0：关闭 DHCP ‣ 1：开启 DHCP 注意 • 本设置不不保存到 Flash。 • 本设置指令与设置静态 IP 的指令（AT+CIPSTA 系列列和 AT+CIPAP 系列列）互相影响： ‣ 设置使能 DHCP，则静态 IP ⽆无效； ‣ 设置静态 IP，则 DHCP 关闭； ‣ 以最后的设置为准。 示例例 AT+CWDHCP_CUR=0,1 Espressif

---

<!-- page: 36 -->

## AT+CWDHCP_DEF—设置 DHCP，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.12. AT+CWDHCP_DEF—设置 DHCP，保存到 Flash 指令查询指令： AT+CWDHCP_DEF? 设置指令： AT+CWDHCP_DEF=<mode>,<en> 功能：设置 DHCP。 响应 DHCP 是否使能 OK 参数说明 • Bit0： ‣ 0：SoftAP DHCP 关闭 ‣ 1：SoftAP DHCP 开启 • Bit1： ‣ 0：Station DHCP 关闭 ‣ 1：Station DHCP 开启 • <mode>： ‣ 0：设置 ESP8266 SoftAP ‣ 1：设置 ESP8266 Station ‣ 2：设置 ESP8266 SoftAP 和 Station • <en>： ‣ 0：关闭 DHCP ‣ 1：开启 DHCP 注意 • 本设置保存到 Flash ⽤用户参数区。 • 本设置指令与设置静态 IP 的指令（AT+CIPSTA 系列列和 AT+CIPAP 系列列）互相影响： ‣ 设置使能 DHCP，则静态 IP ⽆无效； ‣ 设置静态 IP，则 DHCP 关闭； ‣ 以最后的设置为准。 示例例 AT+CWDHCP_DEF=0,1 Espressif

---

<!-- page: 37 -->

## AT+CWDHCPS_DEF—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.13. AT+CWDHCPS_CUR—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，不不保存到 Flash
4.2.14. AT+CWDHCPS_DEF—设置 ESP8266 SoftAP DHCP 分配的 IP 范围，保存到 Flash 指令查询指令： AT+CWDHCPS_CUR? 设置指令： AT+CWDHCPS_CUR=<enable>,<lease time>,<start IP>,<end IP> 功能：设置 ESP8266 SoftAP DHCP 服务器器分配的 IP 范围。 响应 +CWDHCPS_CUR=<lease time>,<start IP>,<end IP> OK 参数说明 • <enable>： ‣ 0：清除设置 IP 范围，恢复默认值，后续参数⽆无需填写 ‣ 1：使能设置 IP 范围，后续参数必须填写 • <lease time>：租约时间，单位：分钟，取值范围 [1, 2880] • <start IP>：DHCP 服务器器 IP 池的起始 IP • <end IP>：DHCP 服务器器 IP 池的结束 IP 注意 • 本设置不不保存到 Flash。 • 本指令必须在 ESP8266 SoftAP 模式使能，且开启 DHCP 的情况下使⽤用，设置的 IP 范围必须与 ESP8266 SoftAP 在同⼀一⽹网段。 示例例 AT+CWDHCPS_CUR=1,3,"192.168.4.10","192.168.4.15" 或者 AT+CWDHCPS_CUR=0 //清除设置，恢复默认值指令查询指令： AT+CWDHCPS_DEF? 设置指令： AT+CWDHCPS_DEF=<enable>,<lease time>,<start IP>,<end IP> 功能：设置 ESP8266 SoftAP DHCP 服务器器分配的 IP 范围。 响应 +CWDHCPS_DEF=<lease time>,<start IP>,<end IP> OK 参数说明 • <enable>： ‣ 0：清除设置 IP 范围，恢复默认值，后续参数⽆无需填写 ‣ 1：使能设置 IP 范围，后续参数必须填写 • <lease time>：租约时间，单位：分钟，取值范围 [1, 2880] • <start IP>：DHCP 服务器器 IP 池的起始 IP • <end IP>：DHCP 服务器器 IP 池的结束 IP Espressif

---

<!-- page: 38 -->

## AT+CIPSTAMAC_CUR—设置 ESP8266 Station 当前 MAC 地址，不保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.15. AT+CWAUTOCONN—上电是否⾃自动连接 AP
4.2.16. AT+CIPSTAMAC_CUR—设置 ESP8266 Station 当前 MAC 地址，不不保存到 Flash 注意 • 本设置保存到 Flash ⽤用户参数区。 • 本指令必须在 ESP8266 SoftAP 模式使能，且开启 DHCP 的情况下使⽤用，设置的 IP 范围必须与 ESP8266 SoftAP 在同⼀一⽹网段。 示例例 AT+CWDHCPS_DEF=1,3,"192.168.4.10","192.168.4.15" 或者 AT+CWDHCPS_DEF=0 //清除设置，恢复默认值设置指令 AT+CWAUTOCONN=<enable> 响应 OK 参数说明 <enable>： ‣ 0：上电不不⾃自动连接 AP ‣ 1： 上电⾃自动连接 AP ESP8266 Station 默认上电⾃自动连接 AP。 注意本设置保存到 Flash 系统参数区。 示例例 AT+CWAUTOCONN=1 指令查询指令： AT+CIPSTAMAC_CUR? 设置指令： AT+CIPSTAMAC_CUR=<mac> 功能：设置 ESP8266 Station 的 MAC 地址。 响应 +CIPSTAMAC_CUR:<mac> OK OK 参数说明 <mac>：字符串串参数，ESP8266 Station 的 MAC 地址注意 • 本设置不不保存到 Flash。 • ESP8266 SoftAP 和 Station 的 MAC 地址并不不相同，请勿将其设置为同⼀一 MAC 地址。 • ESP8266 MAC 地址第⼀一个字节的 bit 0 不不能为 1，例例如，MAC 地址可以为 "18:…" 但不不 能为 "15:…"。 示例例 AT+CIPSTAMAC_CUR="18:fe:35:98:d3:7b" Espressif

---

<!-- page: 39 -->

## AT+CIPAPMAC_DEF—设置 ESP8266 SoftAP 默认 MAC 地址，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.17. AT+CIPSTAMAC_DEF—设置 ESP8266 Station 当前 MAC 地址，保存到 Flash
4.2.18. AT+CIPAPMAC_CUR—设置 ESP8266 SoftAP 当前 MAC 地址，不不保存到 Flash
4.2.19. AT+CIPAPMAC_DEF—设置 ESP8266 SoftAP 默认 MAC 地址，保存到 Flash 指令查询指令： AT+CIPSTAMAC_DEF? 设置指令： AT+CIPSTAMAC_DEF=<mac> 功能：设置 ESP8266 Station 的 MAC 地址。 响应 +CIPSTAMAC_DEF:<mac> OK OK 参数说明 <mac>：字符串串参数，ESP8266 Station 的 MAC 地址注意 • 本设置保存到 Flash ⽤用户参数区。 • ESP8266 SoftAP 和 Station 的 MAC 地址并不不相同，请勿将其设置为同⼀一 MAC 地址。 • ESP8266 MAC 地址第⼀一个字节的 bit 0 不不能为 1，例例如，MAC 地址可以为 "18:…" 但不不 能为 "15:…"。 示例例 AT+CIPSTAMAC_DEF="18:fe:35:98:d3:7b" 指令查询指令： AT+CIPAPMAC_CUR? 功能：查询 ESP8266 SoftAP 的 MAC 地址。 设置指令： AT+CIPAPMAC_CUR=<mac> 功能：设置 ESP8266 SoftAP 的 MAC 地址。 响应 +CIPAPMAC_CUR:<mac> OK OK 参数说明 <mac>：字符串串参数，ESP8266 SoftAP 的 MAC 地址注意 • 本设置不不保存到 Flash。 • ESP8266 SoftAP 和 Station 的 MAC 地址并不不相同，请勿将其设置为同⼀一 MAC 地址。 • ESP8266 MAC 地址第⼀一个字节的 bit 0 不不能为 1，例例如，MAC 地址可以为 "18:…" 但不不 能为 "15:…"。 示例例 AT+CIPAPMAC_CUR="1a:fe:36:97:d5:7b" 指令查询指令： AT+CIPAPMAC_DEF? 功能：查询 ESP8266 SoftAP 的 MAC 地址。 设置指令： AT+CIPAPMAC_DEF=<mac> 功能：设置 ESP8266 SoftAP 的 MAC 地址。 响应 +CIPAPMAC_DEF:<mac> OK OK Espressif

---

<!-- page: 40 -->

## AT+CIPSTA_DEF—设置 ESP8266 Station 的 IP 地址，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.20. AT+CIPSTA_CUR—设置 ESP8266 Station 的 IP 地址，不不保存到 Flash
4.2.21. AT+CIPSTA_DEF—设置 ESP8266 Station 的 IP 地址，保存到 Flash 参数说明 <mac>：字符串串参数，ESP8266 SoftAP 的 MAC 地址注意 • 本设置保存到 Flash ⽤用户参数区。 • ESP8266 SoftAP 和 Station 的 MAC 地址并不不相同，请勿将其设置为同⼀一 MAC 地址。 • ESP8266 MAC 地址第⼀一个字节的 bit 0 不不能为 1，例例如，MAC 地址可以为 "18:…" 但不不能为 "15:…"。 示例例 AT+CIPAPMAC_DEF="1a:fe:36:97:d5:7b" 指令查询指令： AT+CIPSTA_CUR? 功能：查询 ESP8266 Station 的 IP 地址。 设置指令： AT+CIPSTA_CUR=<ip>[,<gateway>,<netmask>] 功能：设置 ESP8266 Station 的 IP 地址。 响应 +CIPSTA_CUR:<ip> +CIPSTA_CUR:<gateway> +CIPSTA_CUR:<netmask> OK OK 参数说明 ⚠ 注意： ESP8266 Station IP 需连上 AP 后，才可以查询。 • <ip>：字符串串，ESP8266 Station 的 IP 地址 • [<gateway>]：⽹网关 • [<netmask>]：⼦子⽹网掩码注意 • 本设置不不保存到 Flash。 • 本设置指令与设置 DHCP 的指令（AT+CWDHCP 系列列）互相影响： ‣ 设置静态 IP，则 DHCP 关闭； ‣ 设置使能 DHCP，则静态 IP ⽆无效； ‣ 以最后的设置为准。 示例例 AT+CIPSTA_CUR="192.168.6.100","192.168.6.1","255.255.255.0" 指令查询指令： AT+CIPSTA_DEF? 功能：查询 ESP8266 Station 的 IP 地址。 设置指令： AT+CIPSTA_DEF=<ip>[,<gateway>,<netmask>] 功能：设置 ESP8266 Station 的 IP 地址。 响应 +CIPSTA_DEF:<ip> +CIPSTA_DEF:<gateway> +CIPSTA_DEF:<netmask> OK OK Espressif

---

<!-- page: 41 -->

## AT+CIPAP_DEF—设置 ESP8266 SoftAP 的 IP 地址，保存到 Flash

4. Wi-Fi 功能 AT 指令
4.2.22. AT+CIPAP_CUR—设置 ESP8266 SoftAP 的 IP 地址，不不保存到 Flash
4.2.23. AT+CIPAP_DEF—设置 ESP8266 SoftAP 的 IP 地址，保存到 Flash 参数说明 ⚠ 注意： ESP8266 Station IP 需连上 AP 后，才可以查询。 • <ip>：字符串串，ESP8266 Station 的 IP 地址 • [<gateway>]：⽹网关 • [<netmask>]：⼦子⽹网掩码注意 • 本设置保存到 Flash ⽤用户参数区。 • 本设置指令与设置 DHCP 的指令（AT+CWDHCP 系列列）互相影响： ‣ 设置静态 IP，则 DHCP 关闭； ‣ 设置使能 DHCP，则静态 IP ⽆无效； ‣ 以最后的设置为准。 示例例 AT+CIPSTA_DEF="192.168.6.100","192.168.6.1","255.255.255.0" 指令查询指令： AT+CIPAP_CUR? 功能：查询 ESP8266 SoftAP 的 IP 地址。 设置指令： AT+CIPAP_CUR=<ip>[,<gateway>,<netmask>] 功能：设置 ESP8266 SoftAP 的 IP 地址。 响应 +CIPAP_CUR:<ip> +CIPAP_CUR:<gateway> +CIPAP_CUR:<netmask> OK OK 参数说明 • <ip>：字符串串，ESP8266 SoftAP 的 IP 地址 • [<gateway>]：⽹网关 • [<netmask>]：⼦子⽹网掩码注意 • 本设置不不保存到 Flash。 • ⽬目前仅⽀支持 C 类 IP 地址。 • 本设置指令与设置 DHCP 的指令（AT+CWDHCP 系列列）互相影响： ‣ 设置静态 IP，则 DHCP 关闭； ‣ 设置使能 DHCP，则静态 IP ⽆无效； ‣ 以最后的设置为准。 示例例 AT+CIPAP_CUR="192.168.5.1","192.168.5.1","255.255.255.0" 指令查询指令： AT+CIPAP_DEF? 功能：查询 ESP8266 SoftAP 的 IP 地址。 设置指令： AT+CIPAP_DEF=<ip>[,<gateway>,<netmask>] 功能：设置 ESP8266 SoftAP 的 IP 地址。 Espressif

---

<!-- page: 42 -->

## AT+CWSTARTSMART—开启 SmartConfig

4. Wi-Fi 功能 AT 指令
4.2.24. AT+CWSTARTSMART—开启 SmartConﬁg 响应 +CIPAP_DEF:<ip> +CIPAP_DEF:<gateway> +CIPAP_DEF:<netmask> OK OK 参数说明 • <ip>：字符串串，ESP8266 SoftAP 的 IP 地址 • [<gateway>]：⽹网关 • [<netmask>]：⼦子⽹网掩码注意 • 本设置保存到 Flash ⽤用户参数区。 • ⽬目前仅⽀支持 C 类 IP 地址。 • 本设置指令与设置 DHCP 的指令（AT+CWDHCP 系列列）互相影响： ‣ 设置静态 IP，则 DHCP 关闭； ‣ 设置使能 DHCP，则静态 IP ⽆无效； ‣ 以最后的设置为准。 示例例 AT+CIPAP_DEF="192.168.5.1","192.168.5.1","255.255.255.0" 指令执⾏行行指令： AT+CWSTARTSMART 功能：开启 SmartConﬁg。 （SmartConﬁg 类型为 ESP- TOUCH+AirKiss） 设置指令： AT+CWSTARTSMART=<type> 功能：开启某指定类型的 SmartConﬁg。 响应 OK 参数说明 <type>： ‣ 1：ESP-TOUCH ‣ 2：AirKiss ‣ 3：ESP-TOUCH+AirKiss 说明 SmartConﬁg 连接过程中的提示信息如下：

ssid:<AP's SSID> password:<AP's password> // ESP8266 will try to connect to the AP WIFI CONNECTED WIFI GOT IP smartconﬁg connected wiﬁ // if the connection failed, it will prompt "smartconﬁg connect fail" Espressif

| smartconﬁg type: <type> | // AIRKISS, ESPTOUCH or UNKNOWN |
| --- | --- |
| smart get wiﬁ info | // got SSID and password |

---

<!-- page: 43 -->

## AT+CWSTARTDISCOVER—开启可被局域网内微信探测模式

4. Wi-Fi 功能 AT 指令
4.2.25. AT+CWSTOPSMART—停⽌止 SmartConﬁg
4.2.26. AT+CWSTARTDISCOVER—开启可被局域⽹网内微信探测模式注意 • ⽤用户可以参考 ESP-TOUCH ⽤用户指南 来了了解 SmartConﬁg 的详细介绍。 • 仅⽀支持在 ESP8266 单 Station 模式下调⽤用。 • 消息 smart get wifi info 表示 SmartConﬁg 成功获取到 AP 信息，之后 ESP8266 尝试连接 AP，打印连接过程。 • 消息 smartconfig connected wifi 表示成功连接到 AP，此时可以调⽤用 AT+CWSTOPSMART 停⽌止 SmartConﬁg 再执⾏行行其他指令。注意，在 SmartConﬁg 过程中请勿执⾏行行其他指令。 • 从 AT_v1.0 开始，SmartConﬁg 可以⾃自动获取协议类型，AirKiss 或者 ESP-TOUCH。 • ⽤用户如果⽆无需 SmartConﬁg 功能，可以参考章节 1.1 ⾃自⾏行行重新编译 at，在 user_conﬁg.h 中关闭 CONFIG_AT_SMARTCONFIG_COMMAND_ENABLE，从⽽而减⼩小 bin size，节省内存。 示例例 AT+CWMODE=1 AT+CWSTARTSMART 执⾏行行指令 AT+CWSTOPSMART 响应 OK 参数说明 - 注意 ⽆无论 SmartConﬁg 成功与否，都请调⽤用 AT+CWSTOPSMART 释放快连占⽤用的内存。 示例例 AT+CWSTOPSMART 设置指令 AT+CWSTARTDISCOVER= <WeChat number>,<dev_type>,<time> 响应 OK 参数说明 • <WeChat number>：微信公众号，必须从微信获取。 • <dev_type>：设备类型，必须从微信获取。 • <time>：主动发包时间间隔，取值范围：0 ~ 24x3600，单位：秒。 ‣ 0：ESP8266 不不主动向外发包，需要⼿手机微信查询时才回复。 ‣ 其他值：ESP8266 主动发包的时间间隔，以便便于局域⽹网中的⼿手机微信发现本设备。 注意 • 可参考微信官⽹网内⽹网发现功能的介绍 http://iot.weixin.qq.com。 • 本指令需在 ESP8266 Station 连⼊入局域⽹网，获得 IP 地址后⽣生效。 示例例 AT+CWSTARTDISCOVER="gh_9e2cff3dfa51","122475",10 Espressif

---

<!-- page: 44 -->

## AT+MDNS—设置 MDNS 功能

4. Wi-Fi 功能 AT 指令
4.2.27. AT+CWSTOPDISCOVER—关闭可被局域⽹网内微信探测模式
4.2.28. AT+WPS—设置 WPS 功能
4.2.29. AT+MDNS—设置 MDNS 功能执⾏行行指令 AT+CWSTOPDISCOVER 响应 OK 示例例 AT+CWSTOPDISCOVER 设置指令 AT+WPS=<enable> 响应 OK 参数说明 <enable>： ‣ 1：开启 WPS ‣ 0：关闭 WPS 注意 • WPS 功能必须在 ESP8266 Station 使能的情况下调⽤用。 • WPS 不不⽀支持 WEP 加密⽅方式。 示例例 AT+CWMODE=1 AT+WPS=1 设置指令 AT+MDNS=<enable>,<hostname>,<server_name>,<server_port> 响应 OK 或 opmode mismatch when mdns ERROR 参数说明 • <enable>： ‣ 1：开启 MDNS 功能，后续参数需要填写 ‣ 0：关闭 MDNS 功能，后续参数⽆无需填写 • <hostname>：MDNS 主机名称 • <server_name>：MDNS 服务器器名称 • <server_port>：MDNS 服务器器端⼝口注意 • <hostname> 和 <server_name> 不不能包含特殊字符（例例如 . 符号），或者设置为协议名称 （例例如不不能定义为 http）。 • ESP8266 SoftAP 模式暂时不不⽀支持 MDNS 功能。 Espressif

---

<!-- page: 45 -->

## AT+CWCOUNTRY_CUR—设置 ESP8266 WiFi 国家码

4. Wi-Fi 功能 AT 指令
4.2.30. AT+CWHOSTNAME—设置 ESP8266 Station 的主机名称
4.2.31. AT+CWCOUNTRY_CUR—设置 ESP8266 WiFi 国家码示例例 AT+MDNS=1,"espressif","iot",8080 指令查询指令： AT+CWHOSTNAME? 功能：查询 ESP8266 Station 的主机名称。 设置指令： AT+CWHOSTNAME=<hostname> 功能：设置 ESP8266 Station 的主机名称。 响应 +CWHOSTNAME:<host name> OK 如果未使能 ESP8266 Station 模式，则返回 +CWHOSTNAME:<null> OK 如果成功，返回 OK 如果未使能 ESP8266 station 模式，则提示 ERROR 参数说明 <hostname>：主机名称，最⻓长 32 字节注意 • 本设置不不保存到 Flash，重启后将恢复默认值。 • ESP8266 Station 默认的主机名称为 “ESP_MAC 地址低 3 个字节”。例例如， +CWHOSTNAME:<ESP_A378DA>。 示例例 AT+CWMODE=3 AT+CWHOSTNAME="my_test" 指令查询指令： AT+CWCOUNTRY_CUR? 功能：查询 ESP8266 WiFi 国家码。 设置指令： AT+CWCOUNTRY_CUR=<country_policy>,<country _code>,<start_channel>,<total_channel_numb er> 功能：设置 ESP8266 WiFi 国家码。 响应 +CWCOUNTRY_CUR:<country_policy>,<cou ntry_code>,<start_channel>,<total_ch annel_number> OK 注意： 查询返回值为实际的国家码信息。 如果设置为跟随 AP 切换，则查询值可能与之前的设置值不不同。 OK Espressif

---

<!-- page: 46 -->

## AT+CWCOUNTRY_DEF—设置默认的 ESP8266 WiFi 国家码，并保存到 flash

4. Wi-Fi 功能 AT 指令
4.2.32. AT+CWCOUNTRY_DEF—设置默认的 ESP8266 WiFi 国家码，并保存到 ﬂash 参数说明 <country_policy>: • 0：根据 AP ⾃自动切换国家信息； • 1：使⽤用设置的国家信息 <country_code>: 国家码字符串串，⻓长度最多⽀支持三个字符；第三个为特殊字符，在查询时不不 显示。 <start_channel> : 起始信道号 <total_channel_number> : 总信道个数注意 • 本设置不不保存到 Flash，重启后将恢复默认值。 示例例 AT+CWMODE=3 AT+CWCOUNTRY_CUR=1,"CN",1,5 指令查询指令： AT+CWCOUNTRY_DEF? 功能：查询 ESP8266 WiFi 国家码。 设置指令： AT+CWCOUNTRY_DEF=<country_policy>,<country _code>,<start_channel>,<total_channel_numb er> 功能：设置 ESP8266 WiFi 国家码。 响应 +CWCOUNTRY_DEF:<country_policy>,<cou ntry_code>,<start_channel>,<total_ch annel_number> OK 注意： 查询返回值为保存在 ﬂash 的默认国家码信息。 即使设置为跟随 AP 切换，查询值仍然与之前的设置值⼀一致。 OK 参数说明 <country_policy>: • 0：根据 AP ⾃自动切换国家信息； • 1：使⽤用设置的国家信息 <country_code>: 国家码字符串串，⻓长度最多⽀支持三个字符；第三个为特殊字符，在查询时不不 显示。 <start_channel> : 起始信道号 <total_channel_number> : 总信道个数注意 • 本设置将保存到 Flash ⽤用户参数区。 示例例 AT+CWMODE=3 AT+CWCOUNTRY_DEF=1,"CN",1,13 Espressif

---

<!-- page: 47 -->

## TCP/IP 指令一览表

5. TCP/IP 功能 AT 指令
TCP/IP 功能 AT 指令
5.1. TCP/IP 指令⼀一览表指令描述 AT+CIPSTATUS 查询⽹网络连接信息 AT+CIPDOMAIN 域名解析功能 AT+CIPSTART 建⽴立 TCP 连接，UDP 传输或者 SSL 连接 AT+CIPSSLSIZE 设置 SSL buffer ⼤大⼩小 AT+CIPSSLCCONF 配置 ESP SSL client AT+CIPSEND 发送数据 AT+CIPSENDEX 发送数据，达到设置⻓长度，或者遇到字符 \0，则发送数据 AT+CIPSENDBUF 数据写⼊入 TCP 发包缓存 AT+CIPBUFRESET 重置计数（TCP 发包缓存） AT+CIPBUFSTATUS 查询 TCP 发包缓存的状态 AT+CIPCHECKSEQ 查询写⼊入 TCP 发包缓存的某包是否成功发送 AT+CIPCLOSE 关闭 TCP/UDP/SSL 传输 AT+CIFSR 查询本地 IP 地址 AT+CIPMUX 设置多连接模式 AT+CIPSERVER 设置 TCP 服务器器 AT+CIPSERVERMAXCONN 设置服务器器允许建⽴立的最⼤大连接数。 AT+CIPMODE 设置透传模式 AT+SAVETRANSLINK 保存透传连接到 Flash AT+CIPSTO 设置 ESP8266 作为 TCP 服务器器时的超时时间 AT+PING Ping 功能 AT+CIUPDATE 通过 Wi-Fi 升级软件 AT+CIPDINFO 接收⽹网络数据时，+IPD 是否提示对端 IP 和端⼝口 AT+CIPRECVMODE 设置 TCP 接收模式 AT+CIPRECVDATA TCP 被动接收模式下，读取缓存的 TCP 数据 AT+CIPRECVLEN TCP 被动接收模式下，查询缓存 TCP 数据的⻓长度 Espressif

---

<!-- page: 48 -->

## AT+CIPDOMAIN—域名解析功能

5. TCP/IP 功能 AT 指令
TCP/IP 指令描述
5.2.1. AT+CIPSTATUS—查询⽹网络连接信息
5.2.2. AT+CIPDOMAIN—域名解析功能 AT+CIPSNTPCFG 设置时域和 SNTP 服务器器 AT+CIPSNTPTIME 查询 SNTP 时间 AT+CIPDNS_CUR ⾃自定义 DNS 服务器器，设置不不保存到 ﬂash AT+CIPDNS_DEF ⾃自定义 DNS 服务器器，设置保存到 ﬂash 执⾏行行指令 AT+CIPSTATUS 响应 STATUS:<stat> +CIPSTATUS:<link ID>,<type>,<remote IP>,<remote port>,<local port>,<tetype> 参数说明 • <stat>：ESP8266 Station 接⼝口的状态 ‣ 2：ESP8266 Station 已连接 AP，获得 IP 地址 ‣ 3：ESP8266 Station 已建⽴立 TCP 或 UDP 传输 ‣ 4：ESP8266 Station 断开⽹网络连接 ‣ 5：ESP8266 Station 未连接 AP • <link ID>：⽹网络连接 ID (0 ~ 4)，⽤用于多连接的情况 • <type>：字符串串参数，"TCP" 或者 "UDP" • <remote IP>：字符串串，远端 IP 地址 • <remote port>：远端端⼝口值 • <local port>：ESP8266 本地端⼝口值 • <tetype>： ‣ 0：ESP8266 作为客户端 ‣ 1：ESP8266 作为服务器器 执⾏行行指令 AT+CIPDOMAIN=<domain name> 响应 +CIPDOMAIN:<IP address> OK 或者 DNS Fail ERROR 参数说明 <domain name>：待解析的域名，可⽀支持⻓长度⼩小于 64 的域名 Espressif

---

<!-- page: 49 -->

## AT+CIPSTART—建立 TCP 连接，UDP 传输或 SSL 连接

5. TCP/IP 功能 AT 指令
5.2.3. AT+CIPSTART—建⽴立 TCP 连接，UDP 传输或 SSL 连接示例例

建⽴立 TCP 连接设置指令 TCP 单连接 (AT+CIPMUX=0) 时： AT+CIPSTART=<type>,<remote IP>,<remote port>[,<TCP keep alive>] TCP 多连接 (AT+CIPMUX=1) 时： AT+CIPSTART=<link ID>,<type>,<remote IP>,<remote port>[,<TCP keep alive>] 响应 OK 或 ERROR 如果连接已经存在，则返回 ALREADY CONNECTED 参数说明 • <link ID>：⽹网络连接 ID (0 ~ 4)，⽤用于多连接的情况 • <type>：字符串串参数，连接类型，"TCP"，"UDP"或"SSL" • <remote IP>：字符串串参数，远端 IP 地址 • <remote port>：远端端⼝口号 • [<TCP keep alive>]：TCP keep-alive 侦测时间，默认关闭此功能 ‣ 0：关闭 TCP keep-alive 功能 ‣ 1 ~ 7200：侦测时间，单位为 1s 示例例 AT+CIPSTART="TCP","iot.espressif.cn",8000 AT+CIPSTART="TCP","192.168.101.110",1000 详细请参考 ESP8266 AT 指令使⽤用示例例。 建⽴立 UDP 传输设置指令单连接模式 (AT+CIPMUX=0) 时： AT+CIPSTART=<type>,<remote IP>,<remote port>[,(<UDP local port>),(<UDP mode>)] 多连接模式 (AT+CIPMUX=1) 时： AT+CIPSTART=<link ID>,<type>,<remote IP>,<remote port>[,(<UDP local port>), (<UDP mode>)] 响应 OK 或 ERROR 如果连接已经存在，则返回： ALREADY CONNECTED Espressif

| AT+CWMODE=1 | // set Station mode |
| --- | --- |
| AT+CWJAP="SSID","password" | // access to the internet |
| AT+CIPDOMAIN="iot.espressif.cn" | // DNS function |

---

<!-- page: 50 -->

## AT+CIPSTART—建立 TCP 连接，UDP 传输或 SSL 连接

5. TCP/IP 功能 AT 指令
参数说明 • <link ID>：⽹网络连接 ID (0 ~ 4)，⽤用于多连接的情况 • <type>：字符串串参数，连接类型，"TCP"，"UDP"或"SSL" • <remote IP>：字符串串参数，远端 IP 地址 • <remote port>：远端端⼝口号 • [<UDP local port>]：UDP 传输时，设置本地端⼝口 • [<UDP mode>]：UDP 传输的属性，若透传，则必须为 0 ‣ 0：收到数据后，不不更更改远端⽬目标，默认值为 0 ‣ 1：收到数据后，改变⼀一次远端⽬目标 ‣ 2：收到数据后，改变远端⽬目标 ⚠ 注意： 使⽤用 <UDP mode> 必须先填写 <UDP local port>。 示例例 AT+CIPSTART="UDP","192.168.101.110",1000,1002,2 详细请参考 ESP8266 AT 指令使⽤用示例例。 建⽴立 SSL 连接设置指令 AT+CIPSTART=[<link ID>,]<type>,<remote IP>,<remote port>[,<TCP keep alive>] 响应 OK 或 ERROR 如果连接已经存在，则返回： ALREADY CONNECTED 参数说明 • <link ID>：⽹网络连接 ID (0 ~ 4)，⽤用于多连接的情况 • <type>：字符串串参数，连接类型，"TCP"，"UDP"或"SSL" • <remote IP>：字符串串参数，远端 IP 地址 • <remote port>：远端端⼝口号 • [<TCP keep alive>]：TCP keep-alive 侦测时间，默认关闭此功能 ‣ 0：关闭 TCP keep-alive 功能 ‣ 1 ~ 7200：侦测时间，单位为 1s 注意 • ESP8266 最多仅⽀支持建⽴立 1 个 SSL 连接。 • SSL 连接不不⽀支持透传。 • SSL 需要占⽤用较多空间，如果空间不不⾜足，会导致系统重启。⽤用户可以使⽤用指令 AT+CIPSSLSIZE=<size> 增⼤大 SSL 缓存。 示例例 AT+CIPSSLSIZE=4096 AT+CIPSTART="SSL","iot.espressif.cn",8443 Espressif

---

<!-- page: 51 -->

## AT+CIPSSLCCONF—配置 SSL Client

5. TCP/IP 功能 AT 指令
5.2.4. AT+CIPSSLSIZE—设置 SSL Buffer 容量量
5.2.5. AT+CIPSSLCCONF—配置 SSL Client 设置指令 AT+CIPSSLSIZE=<size> 响应 OK 参数说明 <size>：SSL buffer ⼤大⼩小，取值范围：[2048, 4096]。 示例例 AT+CIPSSLSIZE=4096 指令查询指令： AT+CIPSSLCCONF? 功能：查询 ESP8266 作为 SSL client 时的认证⽅方式。 设置指令： AT+CIPSSLCCONF=<SSL mode> 功能：配置 ESP8266 作为 SSL client 时的认证 ⽅方式。 响应 +CIPSSLCCONF:<SSL mode> OK OK 参数说明 • <SSL mode>：SSL 认证⽅方式 ‣ bit0：是否加载 cert 和 private key，以供 server 认证 ‣ bit1：是否加载 CA，认证 server 的 cert 和 private key 注意 • 如需设置本指令，请在建⽴立 SSL 连接之前调⽤用。本设置对所有 SSL 连接均⽣生效。 • 如需证书认证，请参考⽂文档 ESP8266 SSL 指南 第 4 章 ESP8266 作为 SSL Client，⽣生成 SSL 所需证书。 - esp_cert_private_key.bin 默认烧录到地址 0xFC000 - esp_ca_cert.bin 默认烧录到地址 0xFB000

- ⽤用户可以⾃自⾏行行修改 user_main.c 中的 SYSTEM_PARTITION_SSL_CLIENT_CERT_PRIVKEY_ADDR 和 SYSTEM_PARTITION_SSL_CLIENT_CA_ADDR 地址，重新编译指定位置。 • 本设置将保存到 ﬂash ⽤用户参数区。 示例例 AT+CWMODE=1 // 设置 sta 模式 AT+CWJAP="SSID","PASSWORD" // 连接路路由器器，连接⽹网络

AT+CIPSSLCCONF=2 AT+CIPSTART="SSL","192.168.3.38",8443 Espressif

| AT+CIPSNTPCFG=1,8 | // 设置时区 |
| --- | --- |
| AT+CIPSNTPTIME? | // 查询当前时间 |

---

<!-- page: 52 -->

## AT+CIPSEND—发送数据

5. TCP/IP 功能 AT 指令
5.2.6. AT+CIPSEND—发送数据指令设置指令：
1. 单连接时：(+CIPMUX=0)
AT+CIPSEND=<length>
2. 多连接时：(+CIPMUX=1)
AT+CIPSEND=<link ID>,<length>
3. 如果是 UDP 传输，可以设置远端 IP 和端
⼝口： AT+CIPSEND=[<link ID>,]<length> [,<remote IP>,<remote port>] 功能：在普通传输模式时，设置发送数据的⻓长度。 执⾏行行指令： AT+CIPSEND 功能：在透传模式时，开始发送数据。 响应发送指定⻓长度的数据。 收到此命令后先换⾏行行返回 >，然后开始接收串串 ⼝口数据，当数据⻓长度满 <length> 时发送数据，回到普通指令模式，等待下⼀一条 AT 指令。 如果未建⽴立连接或连接被断开，返回： ERROR 如果数据发送成功，返回： SEND OK 如果数据发送失败，返回： SEND FAIL 收到此命令后先换⾏行行返回 >。 进⼊入透传模式发送数据，每包最⼤大 2048 字节，或者每包数据以 20 ms 间隔区分。 当输⼊入单独⼀一包 +++ 时，返回普通 AT 指令模式。发送 +++ 退出透传时，请⾄至少间隔 1 秒再发下⼀一条 AT 指令。 本指令必须在开启透传模式以及单连接下使 ⽤用。 若为 UDP 透传，指令 AT+CIPSTART 参数 <UDP mode> 必须为 0。 参数说明 • <link ID>：⽹网络连接 ID 号 (0 ~ 4)，⽤用于多连接的情况 • <length>：数字参数，表明发送数据的⻓长度，最⼤大⻓长度为 2048 • [<remote IP>]：UDP 传输可以设置对端 IP • [<remote port>]：UDP 传输可以设置对端端⼝口 - 示例例 详细请参考 ESP8266 AT 指令使⽤用示例例。 Espressif

---

<!-- page: 53 -->

## AT+CIPSENDBUF—数据写入 TCP 发包缓存

5. TCP/IP 功能 AT 指令
5.2.7. AT+CIPSENDEX—发送数据
5.2.8. AT+CIPSENDBUF—数据写⼊入 TCP 发包缓存设置指令
1. 单连接时：(+CIPMUX=0)
AT+CIPSENDEX=<length>
2. 多连接时：(+CIPMUX=1)
AT+CIPSENDEX=<link ID>,<length>
3. 如果是 UDP 传输，可以设置远端 IP 和端⼝口：
AT+CIPSENDEX=[<link ID>,]<length>[,<remote IP>,<remote port>] 指令功能：在普通传输模式时，设置发送数据的⻓长度。 响应发送指定⻓长度的数据。 收到此命令后先换⾏行行返回 >，然后开始接收串串⼝口数据，当数据⻓长度满 length 或者遇到字符 \0 时，发送数据。 如果未建⽴立连接或连接被断开，返回： ERROR 如果数据发送成功，返回： SEND OK 如果数据发送失败，返回： SEND FAIL 参数说明 • <link ID>：⽹网络连接 ID 号 (0 ~ 4)，⽤用于多连接的情况 • <length>：数字参数，表明发送数据的⻓长度，最⼤大⻓长度为 2048 • 当接收数据⻓长度满 length 或者遇到字符 \0 时，发送数据，回到普通指令模式，等待下⼀一条 AT 指令。 • ⽤用户如需发送 \0，请转义为 \\0。 设置指令
1. 单连接时：(+CIPMUX=0)
AT+CIPSENDBUF=<length>
2. 多连接时：(+CIPMUX=1)
AT+CIPSENDBUF=<link ID>,<length> Espressif

---

<!-- page: 54 -->

## AT+CIPBUFRESET—重新计数

5. TCP/IP 功能 AT 指令
5.2.9. AT+CIPBUFRESET—重新计数响应 <本次 segment ID>,<已成功发送的 segment ID> OK
>
• 收到此命令后先返回 packet ID，再换⾏行行返回 >，然后开始接收串串⼝口数据，当数据⻓长度满 length 或者遇到字符 \0 时，发送数据；超过 length 的数据丢弃，并提示 busy。 • 如果未建⽴立连接或并⾮非 TCP 连接或 buffer 满等出错，返回： ERROR • 如果某包数据发送成功 ‣ 单连接时，返回： <segment ID>,SEND OK ‣ 多连接时，返回： <link ID>,<segment ID>,SEND OK • 如果数据发送失败，返回： SEND FAIL 参数说明 • <link ID>：⽹网络连接 ID 号 (0 ~ 4)，⽤用于多连接的情况； • <segment ID>：uint32，给每包写⼊入数据分配的 ID，从 1 开始计数，每写⼊入⼀一包则⾃自加 ⼀一，计数满则重新从 1 计数； • <length>：数据⻓长度，超过⻓长度的数据则丢弃。 说明本指令将数据写⼊入 TCP 发包缓存，⽆无需等待 SEND OK，可连续调⽤用；发送成功后，会返回数据包 ID 及 SEND OK。 在数据没有传⼊入完成时，传⼊入 +++ 可退出发送，之前传⼊入的数据将直接丢弃。 SSL 连接不不⽀支持使⽤用本指令。 设置指令
1. 单连接时：(+CIPMUX=0)
AT+CIPBUFRESET
2. 多连接时：(+CIPMUX=1)
AT+CIPBUFRESET=<link ID> 响应 OK 如果有数据包未发送完毕，或者连接不不存在，则返回： ERROR 参数说明 <link ID>：⽹网络连接 ID 号 (0 ~ 4)，⽤用于多连接的情况。 注意本指令基于 AT+CIPSENDBUF 实现功能。 Espressif

---

<!-- page: 55 -->

## AT+CIPCHECKSEQ—查询写入 TCP 发包缓存的某包是否发送成功

5. TCP/IP 功能 AT 指令
5.2.10. AT+CIPBUFSTATUS—查询 TCP 发包缓存的状态
5.2.11. AT+CIPCHECKSEQ—查询写⼊入 TCP 发包缓存的某包是否发送成功设置指令
1. 单连接时：(+CIPMUX=0)
AT+CIPBUFSTATUS
2. 多连接时：(+CIPMUX=1)
AT+CIPBUFSTATUS=<link ID> 响应 <下次的 segment ID>,<已发送的 segment ID>,<成功发送的segment ID>,<remain buffer size>,<queue number> OK 参数说明 • <下次的 segment ID>: 下次调⽤用 AT+CIPSENDBUF 将分配的 ID； • <已发送的 segment ID>：已发送的 TCP 数据包 ID； • 仅当 <下次的 segment ID> - <已发送的 segment ID> = 1 的情况下，可调⽤用 AT+CIPBUFRESET 重置计数。 • <成功发送的segment ID>：成功发送的 TCP 数据包 ID； • <remain buffer size>：TCP 发包缓存剩余的空间； • <queue number>: 底层可⽤用的 queue 数⽬目，并不不可靠，仅供参考。 注意本指令不不⽀支持对 SSL 连接使⽤用。 示例例 例例如，单连接时 AT+CIPBUFSTATUS 的返回值为： 20,15,10,200,7 说明： • 20：表示当前数据包序号已经分配到了了 19，下次调⽤用 AT+CIPSENDBUF 将为数据包分配序号 20； • 15：表示当前已发送了了序号为 15 的数据包，但并不不⼀一定发送成功了了； • 10：表示成功发送到了了序号为 10 的数据包； • 200：表示⽹网络层 TCP 发包缓存剩余的空间为 200 bytes； • 7：表示当前⽹网络层还剩余 7 个 queue 供数据传输，仅供参考，并不不可靠；当 queue 为 0 时，不不允许数据发送。 设置指令
1. 单连接时：(+CIPMUX=0)
AT+CIPCHECKSEQ=<segment ID>
2. 多连接时：(+CIPMUX=1)
AT+CIPCHECKSEQ=<link ID>,<segment ID> 响应 [<link ID>,]<segment ID>,<status> OK Espressif

---

<!-- page: 56 -->

## AT+CIPCLOSE—关闭 TCP/UDP/SSL 传输

5. TCP/IP 功能 AT 指令
5.2.12. AT+CIPCLOSEMODE—设置 TCP 连接的断开⽅方式
5.2.13. AT+CIPCLOSE—关闭 TCP/UDP/SSL 传输参数说明 • 最多记录最后的 32 个 segment ID 数据包的状态。 • [<link ID>]：⽹网络连接 ID (0~4)，⽤用于多连接的情况； • <segment ID>：调⽤用 AT+CIPSENDBUF 写⼊入数据时分配的 ID; • <status>： ‣ FALSE：发送失败； ‣ TRUE：发送成功。 注意本指令基于 AT+CIPSENDBUF 实现功能。 指令
1. 单连接时：(+CIPMUX=0)
AT+CIPCLOSEMODE=<enable_abort>
2. 多连接时：(+CIPMUX=1)
AT+CIPCLOSEMODE=<link ID>,<enable_abort> 响应 OK 参数说明 <link ID>：连接 ID 号 <enable_abort>：断开⽅方式；0，正常断开；1，abort 强制断开。 注意 • 默认 TCP 连接为正常断开模式。⼀一般不不建议使⽤用 abort 强制断开模式。 • 如需设置为 abort 强制断开模式： - 需在 TCP 连接建⽴立之后设置； - 设置仅对当次连接有效；如果当前 TCP 连接断开，重新建⽴立连接后，需要重新设置； • 设置仅对普通 TCP 连接有效，对 SSL 连接⽆无效。 示例例 AT+CIPSTART=0,"TCP","192.168.3.60",3400 AT+CIPCLOSEMODE=0,1 AT+CIPCLOSE=0 指令设置指令（⽤用于多连接的情况）： AT+CIPCLOSE=<link ID> 功能：关闭 TCP/UDP 传输。 执⾏行行指令（⽤用于单连接的情况）： AT+CIPCLOSE 响应 OK 参数说明 <link ID>：需要关闭的连接 ID 号。当 ID 为 5 时，关闭所有连接。（开启 server 后 ID 为 5 ⽆无效） - Espressif

---

<!-- page: 57 -->

## AT+CIPSERVER—建立 TCP 服务器

5. TCP/IP 功能 AT 指令
5.2.14. AT+CIFSR—查询本地 IP 地址
5.2.15. AT+CIPMUX—设置多连接
5.2.16. AT+CIPSERVER—建⽴立 TCP 服务器器 执⾏行行指令 AT+CIFSR 响应 +CIFSR:APIP,<SoftAP IP address> +CIFSR:APMAC,<SoftAP MAC address> +CIFSR:STAIP,<Station IP address> +CIFSR:STAMAC,<Station MAC address> OK 参数说明 <IP address>： ESP8266 SoftAP 的 IP 地址 ESP8266 Station 的 IP 地址 <MAC address>： ESP8266 SoftAP 的 MAC 地址 ESP8266 Station 的 MAC 地址注意 ESP8266 Station IP 需连上 AP 后，才可以查询。 指令查询指令： AT+CIPMUX? 设置指令： AT+CIPMUX=<mode> 功能：设置连接类型。 响应 +CIPMUX:<mode> OK OK 参数说明 <mode>： ‣ 0：单连接模式 ‣ 1：多连接模式注意 • 默认为单连接； • 只有⾮非透传模式 (AT+CIPMODE=0)，才能设置为多连接； • 必须在没有连接建⽴立的情况下，设置连接模式； • 如果建⽴立了了 TCP 服务器器，想切换为单连接，必须关闭服务器器 (AT+CIPSERVER=0)，服务器器仅⽀支持多连接。 示例例 AT+CIPMUX=1 设置指令 AT+CIPSERVER=<mode>[,<port>] 响应 OK Espressif

---

<!-- page: 58 -->

## AT+CIPMODE—设置传输模式

5. TCP/IP 功能 AT 指令
5.2.17. AT+CIPSERVERMAXCONN—设置服务器器允许建⽴立的最⼤大连接数 *
5.2.18. AT+CIPMODE—设置传输模式参数说明 • <mode>： ‣ 0：关闭服务器器 ‣ 1：建⽴立服务器器 • <port>：端⼝口号，默认为 333。 注意 • 多连接情况下 (AT+CIPMUX=1)，才能开启 TCP 服务器器。 • 创建 TCP 服务器器后，⾃自动建⽴立 TCP 服务器器监听。 • 当有 TCP 客户端接⼊入，会⾃自动占⽤用⼀一个连接 ID。 示例例 AT+CIPMUX=1 AT+CIPSERVER=1,1001 指令查询指令： AT+CIPSERVERMAXCONN? 功能：查询服务器器允许建⽴立的最⼤大连接数。 设置指令： AT+CIPSERVERMAXCONN=<num> 功能：设置服务器器允许建⽴立的最⼤大连接数。 响应 +CIPSERVERMAXCONN:<num> OK OK 参数说明 <num>：服务器器允许建⽴立的最⼤大连接数，取值范围：[1, 5]。 注意如需设置最⼤大连接数，请在创建服务器器之前设置。 示例例 AT+CIPMUX=1 AT+CIPSERVERMAXCONN=2 AT+CIPSERVER=1,80 指令查询指令： AT+CIPMODE? 功能：查询传输模式。 设置指令： AT+CIPMODE=<mode> 功能：设置传输模式。 响应 +CIPMODE:<mode> OK OK 参数说明 <mode>： ‣ 0：普通传输模式 ‣ 1：透传模式，仅⽀支持 TCP 单连接和 UDP 固定通信对端的情况注意 • 本设置不不保存到 Flash。 • 透传模式传输时，如果连接断开，ESP8266 会不不停尝试重连，此时单独输⼊入 +++ 退出透传，则停⽌止重连；普通传输模式则不不会重连，提示连接断开。 示例例 AT+CIPMODE=1 Espressif

---

<!-- page: 59 -->

## AT+SAVETRANSLINK—保存透传到 Flash

5. TCP/IP 功能 AT 指令
5.2.19. AT+SAVETRANSLINK—保存透传到 Flash 保存透传（TCP 单连接）到 Flash 设置指令 AT+SAVETRANSLINK=<mode>,<remote IP or domain name>,<remote port>[,<type>,<TCP keep alive>] 响应 OK 参数说明 • <mode>： ‣ 0：取消开机透传 ‣ 1：保存开机进⼊入透传模式 • <remote IP>：远端 IP 或者域名 • <remote port>：远端端⼝口 • [<type>]（选填参数）：TCP 或者 UDP，缺省默认为 TCP • [<TCP keep alive>]（选填参数）：TCP keep-alive 侦测，缺省默认关闭此功能 ‣ 0：关闭 TCP keep-alive 功能 ‣ 1 ~ 7200：侦测时间，单位为秒注意 • 本设置将透传模式及建⽴立的 TCP 连接均保存在 Flash system parameter 区域，下次上电⾃自动建⽴立 TCP 连接并进⼊入透传。 • 只要远端 IP，端⼝口的值符合规范，本设置就会被保存到 Flash。 示例例 AT+SAVETRANSLINK=1,"192.168.6.110",1002,"TCP" 保存透传（UDP 传输）到 Flash 设置指令 AT+SAVETRANSLINK=<mode>,<remote IP>,<remote port>,<type>[,<UDP local port>] 响应 OK 参数说明 • <mode>： ‣ 0：取消开机透传 ‣ 1：保存开机进⼊入透传模式 • <remote IP>：远端 IP • <remote port>：远端端⼝口 • <type>：UDP，缺省默认为 TCP • [<UDP local port>]（选填参数）：开机进⼊入 UDP 传输时，使⽤用的本地端⼝口注意 • 本设置将透传模式及建⽴立的 UDP 传输均保存在 Flash ⽤用户参数区，下次上电⾃自动建⽴立 UDP 传输并进⼊入透传。 • 只要远端 IP，端⼝口的数值符合规范，本设置就会被保存到 Flash。 示例例 AT+SAVETRANSLINK=1,"192.168.6.110",1002,"UDP",1005 Espressif

---

<!-- page: 60 -->

## AT+CIUPDATE—通过 Wi-Fi 升级软件

5. TCP/IP 功能 AT 指令
5.2.20. AT+CIPSTO—设置 TCP 服务器器超时时间
5.2.21. AT+PING—Ping 功能
5.2.22. AT+CIUPDATE—通过 Wi-Fi 升级软件指令查询指令： AT+CIPSTO? 功能：查询 TCP 服务器器超时时间。 设置指令： AT+CIPSTO=<time> 功能：设置 TCP 服务器器超时时间。 响应 +CIPSTO:<time> OK OK 参数说明 <time>：TCP 服务器器超时时间，取值范围 0 ~ 7200s。 注意 • ESP8266 作为 TCP 服务器器，会断开⼀一直不不通信直⾄至超时了了的 TCP 客户端连接。 • 如果设置 AT+CIPSTO=0，则永远不不会超时，不不建议这样设置。 示例例 AT+CIPMUX=1 AT+CIPSERVER=1,1001 AT+CIPSTO=10 设置指令 AT+PING=<IP> 功能：ping 功能。 响应 +<time> OK 或 +timeout ERROR 参数说明 • <IP>：字符串串参数，IP 地址 • <time>：ping 响应时间示例例 AT+PING="192.168.1.1" AT+PING="www.baidu.com" 执⾏行行指令 AT+ CIUPDATE 功能：软件升级。 响应 +CIPUPDATE:<n> OK Espressif

---

<!-- page: 61 -->

## +IPD—接收网络数据

5. TCP/IP 功能 AT 指令
5.2.23. AT+CIPDINFO—接收⽹网络数据时是否提示对端 IP 和端⼝口
5.2.24. +IPD—接收⽹网络数据参数说明 <n>： • 1：找到服务器器 • 2：连接到服务器器 • 3：获得软件版本 • 4：开始升级说明 • 升级过程由于⽹网络条件的好坏，有快慢差异； • 升级失败会提示 ERROR，请耐⼼心等待。 注意 • 若直接使⽤用乐鑫提供的 AT BIN (/ESP8266_NONOS_SDK/bin/at)，本指令将从 Espressif Cloud 下载 AT 固件升级。 • 若⽤用户⾃自⾏行行编译 AT 源代码，则请⾃自⾏行行实现 AT+CIUPDATE 指令的升级功能，乐鑫提供本地升级的 Demo 作为参考（/ESP8266_NONOS_SDK/example/at）。 • 建议升级 AT 固件后，调⽤用 AT+RESTORE 恢复出⼚厂设置，重新初始化。 设置指令 AT+CIPDINFO=<mode> 功能：接收⽹网络数据时，+IPD 是否提示对端 IP 和端⼝口。 响应 OK 参数说明 <mode>：字符串串参数，IP 地址 • 0：不不显示对端 IP 和端⼝口 • 1：显示对端 IP 和端⼝口示例例 AT+CIPDINFO=1 指令单连接时： (+CIPMUX=0)+IPD,<len>[,<remote IP>,<remote port>]:<data> 多连接时： (+CIPMUX=1)+IPD,<link ID>,<len>[,<remote IP>,<remote port>]:<data> 参数说明此指令在普通指令模式下有效，ESP8266 接收到⽹网络数据时向串串⼝口发送 +IPD 和数据。 • [<remote IP>]：⽹网络通信对端 IP，由指令 AT+CIPDINFO=1 使能显示 • [<remote port>]：⽹网络通信对端端⼝口，由指令 AT+CIPDINFO=1 使能 • <link ID>：收到⽹网络连接的 ID 号 • <len>：数据⻓长度 • <data>：收到的数据 Espressif

---

<!-- page: 62 -->

## AT+CIPRECVDATA—被动接收模式时，读取缓存的 TCP 数据

5. TCP/IP 功能 AT 指令
5.2.25. AT+CIPRECVMODE—设置 TCP 连接的数据接收⽅方式
5.2.26. AT+CIPRECVDATA—被动接收模式时，读取缓存的 TCP 数据指令设置指令： AT+CIPRECVMODE=<mode> 查询指令： AT+CIPRECVMODE? 响应 +CIPRECVMODE:<mode> OK OK 参数说明 <mode>：TCP 连接的数据接收⽅方式，默认为主动模式 • 0：主动模式；收到 TCP 数据时，ESP8266 通过 +IPD 主动将数据通过串串⼝口发给 MCU； • 1：被动模式；ESP8266 默认使⽤用 2920 bytes 的 buffer ⽤用于缓存接收到的 TCP 数据，被动等待 MCU 读取；接收 buffer 满后，将阻塞对端 TCP 发送数据。 注意 • 本设置仅针对 TCP 连接的普通传输模式有效，对 UDP、SSL 连接和透传模式⽆无效。 • 被动模式开启后，收到 TCP 数据时: - 多连接（AT+CIPMUX=1）将提示：+IPD,<link ID>,<len> - 单连接（AT+CIPMUX=0）将提示：+IPD,<len> - 其中 <len> 表示 buffer 中缓存的总数据⻓长度示例例 AT+CIPRECVMODE=1 设置指令 • 对于单连接模式（AT+CIPMUX=0）： AT+CIPRECVDATA=<len> • 对于多连接模式（AT+CIPMUX=1）： AT+CIPRECVDATA=<link_id>,<len> 响应 +CIPRECVDATA,<actual_len>:<data> OK 参数说明 <link_id>：多连接的连接 ID 号 <len>：读取的数据⻓长度，每次最多可读取 2048 字节 <actual_len>：实际读到的数据⻓长度 <data>：读到的 TCP 数据注意 • 如果在缓存了了 TCP 数据的情况下，当前连接断开，缓存的数据仍然保留留，允许 MCU 读取， 直⾄至创建新的连接；如果新的同 ID 连接创建，则前⼀一次连接缓存的数据将被丢弃。 示例例 AT+CIPRECVMODE=1 //例例如，收到提示 +IPD,0,100 第 0 号连接接收到 100 字节数据 AT+CIPRECVDATA=0,100 // 从 0 号连接读取 100 字节数据 Espressif

---

<!-- page: 63 -->

## AT+CIPSNTPTIME—查询 SNTP 时间

5. TCP/IP 功能 AT 指令
5.2.27. AT+CIPRECVLEN—被动接收模式时，查询缓存 TCP 数据的⻓长度
5.2.28. AT+CIPSNTPCFG—设置时域和 SNTP 服务器器
5.2.29. AT+CIPSNTPTIME—查询 SNTP 时间查询指令 AT+CIPRECVLEN? 响应 +CIPRECVLEN:<data length of link0>,<data length of link1>,<data length of link2>,<data length of link3>,<data length of link4> OK 参数说明 <data length of link>：被动接收模式时，该连接缓存的 TCP 数据⻓长度示例例 AT+CIPRECVLEN? +CIPRECVLEN:100,,,,, OK 指令查询指令： AT+CIPSNTPCFG? 设置指令： AT+CIPSNTPCFG=<enable>[,<timezone>][,<SNTP server0>,<SNTP server1>,<SNTP server2>] 响应 +CIPSNTPCFG:<enable>,<timezone>,<SN TP server0>[,<SNTP server1>,<SNTP server2>] OK OK 参数说明 • <enable>： ‣ 0：SNTP 未使能； ‣ 1：SNTP 使能。 • <timezone>：时域，范围：[-11,13]；若 SNTP 使能，此参数必填；否则，⽆无需填写； • <SNTP server0>：第⼀一个 SNTP 服务器器，可不不填； • <SNTP server1>：第⼆二个 SNTP 服务器器，可不不填； • <SNTP server2>：第三个 SNTP 服务器器，可不不填。 说明设置指令若未填写 SNTP server，则默认使⽤用 "cn.ntp.org.cn","ntp.sjtu.edu.cn","us.pool.ntp.org" 示例例 AT+CIPSNTPCFG=1,8,"cn.ntp.org.cn","ntp.sjtu.edu.cn","us.pool.ntp.org" 查询指令 AT+CIPSNTPTIME? 响应 +CIPSNTPTIME:<time> OK Espressif

---

<!-- page: 64 -->

## AT+CIPDNS_DEF—自定义 DNS 服务器，保存到 Flash

5. TCP/IP 功能 AT 指令
5.2.30. AT+CIPDNS_CUR—⾃自定义 DNS 服务器器，不不保存到 Flash
5.2.31. AT+CIPDNS_DEF—⾃自定义 DNS 服务器器，保存到 Flash 参数说明 <time>：通过 SNTP 查询到的时间。 例例如，查询返回时间格式如下： +CIPSNTPTIME:Thu Aug 04 14:48:05 2016 示例例 AT+CWMODE=1 //设置为 station 模式 AT+CWJAP="DemoAP","password" //连接到路由器，连接网络 AT+CIPSNTPCFG=1,8 //设置时区 AT+CIPSNTPTIME? //查询时间指令功能：查询当前使⽤用的 DNS 服务器器 查询指令： AT+CIPDNS_CUR? 功能：设置⾃自定义 DNS 服务器器 设置指令： AT+CIPDNS_CUR=<enable>[,<DNS server0>,<DNS server1>] 响应 [+CIPDNS_CUR:<DNS server0>] [+CIPDNS_CUR:<DNS server1>] OK OK 参数说明 • <enable>： ‣ 0：不不使能⾃自定义 DNS 服务器器； ‣ 1：使能⾃自定义 DNS 服务器器。 • <DNS server0>：第⼀一个 DNS 服务器器，可不不填； • <DNS server1>：第⼆二个 DNS 服务器器，可不不填。 说明 • 对于指令 AT+CIPDNS_CUR=1（即设置使能⾃自定义 DNS 服务器器，但未填写 <DNS server> 参数），则默认使⽤用 "208.67.222.222" 作为 DNS 服务器器。 • 对于指令 AT+CIPDNS_CUR=0 （即不不使能⾃自定义 DNS 服务器器)，则默认使⽤用 "208.67.222.222" 作为 DNS 服务器器。并且，在与路路由器器交互的过程中，DNS 服务器器可能随着路路由器器的配置更更改。 • <DNS server0> 和 <DNS server1> 不不能设置为同⼀一服务器器。 示例例 AT+CIPDNS_CUR=1,"208.67.220.220" 指令功能：查询保存到 ﬂash 的 DNS 服务器器 查询指令： AT+CIPDNS_DEF? 功能：设置⾃自定义 DNS 服务器器 设置指令： AT+CIPDNS_DEF=<enable>[,<DNS server0>,<DNS server1>] Espressif

---

<!-- page: 65 -->

## AT+CIPDNS_DEF—自定义 DNS 服务器，保存到 Flash

5. TCP/IP 功能 AT 指令
响应 [+CIPDNS_DEF:<DNS server0>] [+CIPDNS_DEF:<DNS server1>] OK OK 参数说明 • <enable>： ‣ 0：不不使能⾃自定义 DNS 服务器器； ‣ 1：使能⾃自定义 DNS 服务器器。 • <DNS server0>：第⼀一个 DNS 服务器器，可不不填； • <DNS server1>：第⼆二个 DNS 服务器器，可不不填。 说明 • 本设置将保存到 Flash ⽤用户参数区。 • 对于指令 AT+CIPDNS_DEF=1（即设置使能⾃自定义 DNS 服务器器，但未填写 <DNS server> 参数），则默认使⽤用 "208.67.222.222" 作为 DNS 服务器器。 • 对于指令 AT+CIPDNS_DEF=0 （即不不使能⾃自定义 DNS 服务器器)，则默认使⽤用 "208.67.222.222" 作为 DNS 服务器器。并且，在与路路由器器交互的过程中，DNS 服务器器可能随着路路由器器的配置更更改。 • <DNS server0> 和 <DNS server1> 不不能设置为同⼀一服务器器。 示例例 AT+CIPDNS_DEF=1,"208.67.220.220" Espressif

---

<!-- page: 66 -->

## 附录 A

## 附录 A

A. 附录 A 以下 ESP8266 AT 指令会保存设置到 Flash: 指令示例例 保存在 Flash ⽤用户参数区 AT+UART_DEF AT+UART_DEF=115200,8,1,0,3 AT+CWDHCP_DEF AT+CWDHCP_DEF=1,1 AT+CIPSTAMAC_DEF AT+CIPSTAMAC_DEF="18:fe:35:98:d3:7b" AT+CIPAPMAC_DEF AT+CIPAPMAC_DEF="1a:fe:36:97:d5:7b" AT+CIPSTA_DEF AT+CIPSTA_DEF="192.168.6.100" AT+CIPAP_DEF AT+CIPAP_DEF="192.168.5.1" AT+CWDHCPS_DEF AT+CWDHCPS_DEF=1,3,"192.168.4.10","192.168.4.15" AT+SAVETRANSLINK AT+SAVETRANSLINK_DEF=1,"192.168.6.10",1001 AT+CIPDNS_DEF AT+CIPDNS_DEF=1,"208.67.220.220" AT+SYSMSG_DEF AT+SYSMSG_DEF=3 AT+CWCOUNTRY_DEF AT+CWCOUNTRY_DEF=1,"CN",1,5 AT+CIPSSLCCONF AT+CIPSSLCCONF=2 保存在 Flash 系统参数区 AT+CWMODE_DEF AT+CWMODE_DEF=3 AT+CWJAP_DEF AT+CWJAP_DEF="abc","0123456789" AT+CWSAP_DEF AT+CWSAP_DEF="ESP8266","12345678",5,3 AT+CWAUTOCONN AT+CWAUTOCONN=1 ⚠ 注意： • 以上指令设置时，会先读取 Flash 中的原配置，仅新配置与原配置不不同时，才写 Flash 保存新配置。 • 对于 512 KB + 512 KB Flash Map，⽤用户参数区为 0x7C000 ~ 0x80000，16 KB； • 对于1024 KB + 1024 KB Flash Map：⽤用户参数区为 0xFC000 ~ 0x100000，16 KB； • 系统参数区始终为 Flash 的最后 16 KB。 Espressif /!

---

<!-- page: 67 -->

## 附录 B

## 附录 B

B. 附录 B ESP8266 AT 指令中的提示信息说明如下： 提示信息说明 ready AT 固件成功启动 ERROR 指令输⼊入错误，或者指令执⾏行行出错 WIFI CONNECTED ESP8266 station 连接到 AP WIFI GOT IP ESP8266 station 获取到 IP 地址 WIFI DISCONNECT ESP8266 station 的 WiFi 连接断开 busy s... busy sending，表示系统正在发送数据的过程中，⽆无法响应当前输⼊入 busy p... busy processing，表示系统正在处理理前⼀一条指令，⽆无法响应当前输⼊入 <conn_id>,CONNECT 建⽴立了了 <conn_id> 号⽹网络连接 <conn_id>,CLOSED <conn_id> 号⽹网络连接断开 +IPD 接收到⽹网络数据 +STA_CONNECTED:<sta_mac> 有 station 连⼊入 ESP8266 softAP +DIST_STA_IP:<sta_mac>,<sta_ip> ESP8266 softAP 给连⼊入的 station 分配 IP 地址 +STA_DISCONNECTED:<sta_mac> station 从 ESP8266 softAP 断开连接 Espressif /!

---

<!-- page: 68 -->

## Q&A

附录 C C. Q&A 如遇到 AT 使⽤用异常，请发邮件⾄至乐鑫技术⽀支持，附上如下信息： • AT 软件的版本号，指令 AT+GMR 可获取版本信息； • 硬件模块的信息，例例如：ESP-WROOM-02； • 详细的测试步骤说明，例例如： AT+CWMODE_CUR=1 OK AT+GMR AT version:0.23.0.0(Apr 24 2015 21:11:01) SDK version:1.0.1 compile time:Apr 24 2015 21:19:31 OK AT+CIPSTAMAC_DEF="14:CF:11:22:33:05" OK • 如能提供 log 打印信息，请附上异常 log 信息，例例如以下截屏： ets Jan 8 2013,rst cause: 1, boot mode: (3,3) load 0x40100000, len 26336, room 16 tail 0 chksum 0xde load 0x3ffe8000, len 5672, room 8 tail 0 chksum 0x69 load 0x3ffe9630, len 8348, room 8 tail 4 chksum 0xcb csum 0xcb SDK version: 0.9.1 addr not ack when tx write cmd mode : sta(18: fe: 34: 97: d5: 7b) + softAP(1a: fe: 34: 97: d5: 7b) Espressif /!

---

<!-- page: 69 -->

## Q&A

免责申明和版权公告本⽂文中的信息，包括供参考的 URL 地址，如有变更更，恕不不另⾏行行通知。 ⽂文档“按现状”提供，不不负任何担保责任，包括对适销性、适⽤用于特定⽤用途或⾮非侵权性的任何担保，和任何提案、规格或样品在他处提到的任何担保。本⽂文档不不 负任何责任，包括使⽤用本⽂文档内信息产⽣生的侵犯任何专利利权⾏行行为的责任。本⽂文档在此未以禁⽌止反⾔言或其他⽅方式授予任何知识产权使⽤用许可，不不管是明示许可还是暗示许可。 Wi-Fi 联盟成员标志归 Wi-Fi 联盟所有。蓝⽛牙标志是 Bluetooth SIG 的注册商标。 ⽂文中提到的所有商标名称、商标和注册商标均属其各⾃自所有者的财产，特此声明。 版权归© 2019 乐鑫所有。保留留所有权利利。 乐鑫 IOT 团队 www.espressif.com
