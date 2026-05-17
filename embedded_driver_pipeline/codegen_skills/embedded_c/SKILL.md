---
name: embedded-c-safety
description: 通用嵌入式 C 固件代码生成安全规则，适用于裸机、RTOS 和 MCU 外设驱动项目。
---

# 通用嵌入式 C 规则

本层只约束代码质量和安全边界，不决定业务功能。业务功能、文件树、引脚和外设事实必须来自 requirements、pin_map、hardware_knowledge 和手册资料。

## 权威依据

- ISO/IEC 9899 C language standard: https://www.iso.org/standard/82075.html
- MISRA C 官方资料和合规框架: https://misra.org.uk/ 和 https://www.misra.org.uk/app/uploads/2021/06/MISRA-Compliance-2020.pdf
- SEI CERT C Coding Standard: https://wiki.sei.cmu.edu/confluence/display/c/SEI+CERT+C+Coding+Standard

## 生成规则

- 默认使用 C99/C11 可移植写法，显式包含需要的头文件，不依赖隐式声明、编译器扩展或未声明函数。
- 固定宽度整数使用 `stdint.h` 类型，长度、计数和索引用无符号类型或 `size_t`，跨类型转换必须局部可见且有边界检查。
- 不生成未定义行为、实现定义假设或依赖整数溢出的逻辑；移位、数组访问、指针运算、除法都必须有边界保护。
- MCU 固件默认不使用动态内存、递归、可变长数组、无界字符串函数和无界循环；确需使用时必须在需求或接口中明确说明。
- 所有缓冲区写入必须携带容量参数，所有解析逻辑必须处理长度不足、超长、非法字符、校验失败和状态恢复。
- ISR、DMA、外设寄存器或多线程共享的数据必须使用合适的 `volatile` 和临界区；`volatile` 只解决可见性，不代替原子性。
- 对外模块接口返回明确状态码，不能用静默失败、空函数、只 `(void)param` 或 TODO 占位表示完成。
- 时间相关逻辑优先使用非阻塞状态机和 tick 差值，避免在主循环和外设服务路径中使用长时间忙等。
- 日志、断言和调试代码必须可通过编译开关关闭；关闭后不能改变业务状态机行为。
- 生成代码必须能在 `-Wall -Wextra` 风格检查下保持干净；无法消除的告警要在局部解释原因并最小化范围。

## 审查清单

- 每个公开函数是否有明确输入范围、返回值和错误路径。
- 每个数组和字符串写入是否能证明不会越界。
- 每个状态机是否有默认错误分支和恢复策略。
- 每个跨 ISR/主循环共享变量是否处理了可见性和并发一致性。
- 每个调试日志是否能被统一开关关闭。
