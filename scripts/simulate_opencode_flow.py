#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from embedded_driver_pipeline.config import CodeAgentConfig, CommandConfig, ProjectConfig, SerialDebugConfig
from embedded_driver_pipeline.json_tools import dumps_pretty
from embedded_driver_pipeline.output_layout import analysis_dir, sdk_dir
from embedded_driver_pipeline.runner import SerialDebugReport


DEFAULT_CONFIG = ROOT / "user_file" / "100ask_stm32f103_mini_test1" / "project_config.json"
DEFAULT_SOURCE_OUTPUT = ROOT / "user_file" / "100ask_stm32f103_mini_test1" / "output"


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "fake-opencode":
        return fake_opencode_main(argv[1:])
    return simulate_main(argv)


def simulate_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="模拟 OpenCode STM32 工程生成全流程")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG, help="项目配置文件")
    parser.add_argument("--source-output", type=Path, default=DEFAULT_SOURCE_OUTPUT, help="复用分析/SDK 产物的 output 目录")
    parser.add_argument("--work-dir", type=Path, default=None, help="模拟输出目录；默认使用 /tmp 下新目录")
    parser.add_argument("--skip-build", action="store_true", help="跳过真实 make build，仅验证流水线事件")
    args = parser.parse_args(argv)

    config_path = args.config.resolve()
    source_output = args.source_output.resolve()
    if not config_path.exists():
        raise SystemExit(f"配置文件不存在：{config_path}")
    if not source_output.exists():
        raise SystemExit(f"源 output 目录不存在：{source_output}")

    if args.work_dir:
        work_dir = args.work_dir.resolve()
        work_dir.mkdir(parents=True, exist_ok=True)
    else:
        work_dir = Path(tempfile.mkdtemp(prefix="embedded-agent-opencode-sim-")) / "output"
        work_dir.mkdir(parents=True, exist_ok=True)

    _copy_reusable_artifacts(source_output, work_dir)

    base_config = ProjectConfig.from_json(config_path)
    fake_command = f"{sys.executable} {Path(__file__).resolve()} fake-opencode"
    sim_config = replace(
        base_config,
        output_dir=work_dir,
        code_agent=CodeAgentConfig(
            backend="opencode",
            command=fake_command,
            model="simulation/local",
            agent=base_config.code_agent.agent or "embedded-stm32",
            variant="milestone",
            timeout_seconds=90,
            idle_timeout_seconds=15,
            dangerously_skip_permissions=False,
        ),
        make_build=CommandConfig("true", 30) if args.skip_build else base_config.make_build,
        make_flash=CommandConfig("true", 30),
        make_verify=CommandConfig("true", 30),
        serial_debug=SerialDebugConfig(
            enabled=True,
            port="simulation",
            baud=base_config.serial_debug.baud,
            capture_seconds=0.1,
            max_bytes=base_config.serial_debug.max_bytes,
        ),
        max_repair_rounds=0,
        reuse_schematic_artifacts=True,
        reuse_sdk_index=True,
        reuse_generated_project=False,
    )

    import embedded_driver_pipeline.pipeline as pipeline_module

    pipeline_module.capture_serial_debug = _fake_capture_serial_debug
    events_path = work_dir / "logs" / "simulation_events.jsonl"
    events_path.parent.mkdir(parents=True, exist_ok=True)

    def on_event(event: str, payload: dict[str, Any]) -> None:
        record = {"event": event, "payload": payload, "ts": round(time.time(), 3)}
        with events_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        if event in {
            "stage",
            "llm_batch_start",
            "opencode_event",
            "opencode_files_changed",
            "build_done",
            "static_quality_done",
            "flash_done",
            "serial_debug_done",
            "runtime_log_gate_done",
            "verify_done",
            "generate_done",
        }:
            print(_format_event_line(event, payload), flush=True)

    result = pipeline_module.run_pipeline(sim_config, on_event=on_event)
    summary = {
        "status": result.status,
        "work_dir": str(result.work_dir),
        "generated_project_dir": str(result.generated_project_dir) if result.generated_project_dir else "",
        "events": str(events_path),
        "build_mode": "skipped" if args.skip_build else "real",
    }
    print("\n[模拟结果]")
    print(dumps_pretty(summary))
    if not args.work_dir:
        print(f"[提示] 已保留模拟目录用于检查：{work_dir}")
    return 0 if result.status == "passed" else 1


def _copy_reusable_artifacts(source_output: Path, work_dir: Path) -> None:
    for getter in (analysis_dir, sdk_dir):
        source = getter(source_output)
        target = getter(work_dir)
        if not source.exists():
            raise SystemExit(f"缺少可复用产物目录：{source}")
        shutil.copytree(source, target, dirs_exist_ok=True)


def _fake_capture_serial_debug(config: SerialDebugConfig, cwd: Path, report_path: Path) -> SerialDebugReport:
    stdout = "\n".join(
        [
            "[BOOT] simulated firmware start",
            "[INIT] DEBUG UART",
            "[INIT] ESP8266",
            "[ESP] AT",
            "[ESP] CIPSERVER",
            "[STATE] LED toggle",
        ]
    )
    payload = {
        "target": "serial_debug",
        "cwd": str(cwd),
        "status": "captured",
        "port": config.port,
        "baud": config.baud,
        "capture_seconds": config.capture_seconds,
        "max_bytes": config.max_bytes,
        "elapsed_seconds": 0.01,
        "stdout": stdout,
        "stderr": "",
        "bytes_read": len(stdout.encode("utf-8")),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(dumps_pretty(payload), encoding="utf-8")
    return SerialDebugReport(report_path, "captured", config.port, int(payload["bytes_read"]))


def _format_event_line(event: str, payload: dict[str, Any]) -> str:
    if event == "stage":
        return f"[阶段] {payload.get('index')}/{payload.get('total')} {payload.get('name')}"
    if event == "llm_batch_start":
        return f"[模块] {payload.get('batch_index')}/{payload.get('batch_total')} {payload.get('batch_title')}"
    if event == "opencode_event":
        label = payload.get("label") or payload.get("raw_type") or "event"
        summary = payload.get("summary") or ""
        return f"[OpenCode] {label} {summary}".strip()
    if event == "opencode_files_changed":
        return f"[文件] 变化 {payload.get('count')} 个：{', '.join(payload.get('files') or [])}"
    status = payload.get("status") or payload.get("returncode") or ""
    return f"[{event}] {status}".strip()


def fake_opencode_main(argv: list[str]) -> int:
    project_dir = _arg_value(argv, "--dir")
    root = Path(project_dir).resolve() if project_dir else Path.cwd().resolve()
    prompt = sys.stdin.read()
    task_path = root / ".embedded_agent_codegen" / "context" / "task.md"
    task_text = task_path.read_text(encoding="utf-8", errors="ignore") if task_path.exists() else prompt
    module = _extract_module_name(task_text)
    title = _extract_title(task_text, module)
    session = f"sim-{os.getpid()}"

    _emit({"type": "step_start", "sessionID": session, "part": {"type": "step-start", "sessionID": session, "snapshot": "simulation"}})
    _emit(
        {
            "type": "reasoning",
            "sessionID": session,
            "part": {
                "type": "reasoning",
                "sessionID": session,
                "text": f"模拟 OpenCode 正在处理模块：{title}。先读取任务，再按模块范围写入工程文件并返回事件。",
            },
        }
    )
    _emit_tool("read", task_path, "completed", f"读取任务：{title}")

    changed = _apply_simulated_module(root, module)
    for path in changed:
        _emit_tool("write", path, "completed", f"写入 {path.relative_to(root).as_posix()}")

    _emit(
        {
            "type": "text",
            "sessionID": session,
            "part": {
                "type": "text",
                "sessionID": session,
                "text": f"{title} 已完成。模拟写入 {len(changed)} 个文件，并保留构建入口。",
            },
        }
    )
    _emit(
        {
            "type": "step_finish",
            "sessionID": session,
            "part": {
                "type": "step-finish",
                "sessionID": session,
                "reason": "stop",
                "tokens": {"input": 32, "output": 32, "cache": {"read": 128, "write": 0}},
            },
        }
    )
    return 0


def _arg_value(argv: list[str], name: str) -> str:
    try:
        index = argv.index(name)
    except ValueError:
        return ""
    return argv[index + 1] if index + 1 < len(argv) else ""


def _extract_module_name(task_text: str) -> str:
    match = re.search(r"模块标识：([A-Za-z0-9_-]+)", task_text)
    return match.group(1) if match else "single"


def _extract_title(task_text: str, module: str) -> str:
    match = re.search(r"当前模块：(.+)", task_text)
    return match.group(1).strip() if match else module


def _emit(event: dict[str, Any]) -> None:
    event.setdefault("timestamp", int(time.time() * 1000))
    print(json.dumps(event, ensure_ascii=False), flush=True)


def _emit_tool(tool: str, path: Path, status: str, output: str) -> None:
    _emit(
        {
            "type": "tool_use",
            "sessionID": "simulation",
            "part": {
                "type": "tool",
                "tool": tool,
                "callID": f"sim_{tool}_{abs(hash(str(path))) % 100000}",
                "state": {
                    "status": status,
                    "title": str(path),
                    "input": {"filePath": str(path)},
                    "output": output,
                    "time": {"start": int(time.time() * 1000), "end": int(time.time() * 1000)},
                },
            },
        }
    )


def _apply_simulated_module(root: Path, module: str) -> list[Path]:
    files: dict[str, str] = {
        "Inc/board_config.h": _board_config_h(),
        "Inc/driver_api.h": _driver_api_h(),
        "Src/driver_api.c": _driver_api_c(module),
        "Src/main.c": _main_c(),
        "README.md": _readme_md(module),
    }
    changed: list[Path] = []
    for relative, content in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists() or path.read_text(encoding="utf-8", errors="ignore") != content:
            path.write_text(content, encoding="utf-8")
            changed.append(path)
    return changed


def _board_config_h() -> str:
    return """#ifndef BOARD_CONFIG_H
#define BOARD_CONFIG_H

#include "stm32f1xx_hal.h"

#define BOARD_TARGET_CHIP "STM32F103C8T6"
#define BOARD_TARGET_PACKAGE "LQFP48"

#define BOARD_HAS_STATUS_LED 1
#define BOARD_STATUS_LED_GPIO_PORT GPIOA
#define BOARD_STATUS_LED_PIN GPIO_PIN_1
#define BOARD_STATUS_LED_ACTIVE_LOW 1

#define BOARD_HAS_USER_KEY 1
#define BOARD_USER_KEY_GPIO_PORT GPIOA
#define BOARD_USER_KEY_PIN GPIO_PIN_0
#define BOARD_USER_KEY_ACTIVE_LOW 1

#define BOARD_HAS_DEBUG_UART 1
#define BOARD_DEBUG_UART_INSTANCE USART1
#define BOARD_DEBUG_UART_BAUDRATE 115200U
#define BOARD_DEBUG_UART_TX_PORT GPIOA
#define BOARD_DEBUG_UART_TX_PIN GPIO_PIN_9
#define BOARD_DEBUG_UART_RX_PORT GPIOA
#define BOARD_DEBUG_UART_RX_PIN GPIO_PIN_10

#define BOARD_HAS_ESP8266 1
#define BOARD_ESP8266_UART_INSTANCE USART2
#define BOARD_ESP8266_UART_BAUDRATE 115200U
#define BOARD_ESP8266_TX_PORT GPIOA
#define BOARD_ESP8266_TX_PIN GPIO_PIN_2
#define BOARD_ESP8266_RX_PORT GPIOA
#define BOARD_ESP8266_RX_PIN GPIO_PIN_3

/* 模拟工程同样使用定时器 tick 非阻塞调度。 */
#define BOARD_DRIVER_TICK_PERIOD_MS 10U

#endif
"""


def _driver_api_h() -> str:
    return """#ifndef DRIVER_API_H
#define DRIVER_API_H

#include <stdint.h>

void Driver_Init(void);
void Driver_Tick(void);
const char *Driver_Describe(void);

#endif
"""


def _driver_api_c(module: str) -> str:
    module_text = module.replace("\\", "/").replace('"', "'")
    return f"""#include "driver_api.h"
#include "board_config.h"

static uint32_t g_driver_ticks;
static uint8_t g_led_state;
static const char *g_last_module = "{module_text}";

void Driver_Init(void)
{{
    g_driver_ticks = 0U;
    g_led_state = 0U;

#if BOARD_HAS_STATUS_LED
    __HAL_RCC_GPIOA_CLK_ENABLE();
    GPIO_InitTypeDef gpio = {{0}};
    gpio.Pin = BOARD_STATUS_LED_PIN;
    gpio.Mode = GPIO_MODE_OUTPUT_PP;
    gpio.Pull = GPIO_NOPULL;
    gpio.Speed = GPIO_SPEED_FREQ_LOW;
    HAL_GPIO_Init(BOARD_STATUS_LED_GPIO_PORT, &gpio);
    HAL_GPIO_WritePin(BOARD_STATUS_LED_GPIO_PORT, BOARD_STATUS_LED_PIN, GPIO_PIN_SET);
#endif
}}

void Driver_Tick(void)
{{
    g_driver_ticks++;
#if BOARD_HAS_STATUS_LED
    if ((g_driver_ticks % 10U) == 0U) {{
        g_led_state = (uint8_t)!g_led_state;
        HAL_GPIO_WritePin(
            BOARD_STATUS_LED_GPIO_PORT,
            BOARD_STATUS_LED_PIN,
            g_led_state ? GPIO_PIN_RESET : GPIO_PIN_SET
        );
    }}
#endif
}}

const char *Driver_Describe(void)
{{
    return g_last_module;
}}
"""


def _main_c() -> str:
    return """#include "stm32f1xx_hal.h"

#include "board_config.h"
#include "driver_api.h"

static void SystemClock_Config(void);
static void Error_Handler(void);

int main(void)
{
    /* 使用 SysTick 定时器 tick 做非阻塞调度，避免主循环阻塞。 */
    HAL_Init();
    SystemClock_Config();
    Driver_Init();

    uint32_t last_driver_tick = HAL_GetTick();

    while (1) {
        uint32_t now = HAL_GetTick();

        if ((uint32_t)(now - last_driver_tick) >= BOARD_DRIVER_TICK_PERIOD_MS) {
            last_driver_tick = now;
            Driver_Tick();
        }

        __WFI();
    }
}

static void SystemClock_Config(void)
{
    RCC_OscInitTypeDef osc = {0};
    RCC_ClkInitTypeDef clk = {0};

    osc.OscillatorType = RCC_OSCILLATORTYPE_HSI;
    osc.HSIState = RCC_HSI_ON;
    osc.HSICalibrationValue = RCC_HSICALIBRATION_DEFAULT;
    osc.PLL.PLLState = RCC_PLL_NONE;
    if (HAL_RCC_OscConfig(&osc) != HAL_OK) {
        Error_Handler();
    }

    clk.ClockType = RCC_CLOCKTYPE_HCLK | RCC_CLOCKTYPE_SYSCLK | RCC_CLOCKTYPE_PCLK1 | RCC_CLOCKTYPE_PCLK2;
    clk.SYSCLKSource = RCC_SYSCLKSOURCE_HSI;
    clk.AHBCLKDivider = RCC_SYSCLK_DIV1;
    clk.APB1CLKDivider = RCC_HCLK_DIV1;
    clk.APB2CLKDivider = RCC_HCLK_DIV1;
    if (HAL_RCC_ClockConfig(&clk, FLASH_LATENCY_0) != HAL_OK) {
        Error_Handler();
    }
}

void SysTick_Handler(void)
{
    HAL_IncTick();
}

static void Error_Handler(void)
{
    __disable_irq();
    while (1) {
    }
}
"""


def _readme_md(module: str) -> str:
    return f"""# STM32 工程生成模拟

本目录由本地模拟 OpenCode 流程写入，用于验证嵌入式驱动流水线的生成、事件、构建、烧录和运行验收链路。

- 当前模块：{module}
- 目标芯片：STM32F103C8T6
- 调试日志契约：`[BOOT]`、`[INIT]`、`[INIT] ESP8266`、`[ESP] AT`、`[ESP] CIPSERVER`、`[STATE] LED`
- 构建入口：`make clean build`
"""


if __name__ == "__main__":
    raise SystemExit(main())
