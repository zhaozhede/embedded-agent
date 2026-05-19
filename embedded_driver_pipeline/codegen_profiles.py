from __future__ import annotations

from copy import deepcopy
from typing import Any


def default_power_profile() -> dict[str, Any]:
    return deepcopy(
        {
            "schema_version": 1,
            "power_goal": "normal",
            "supply": "unknown",
            "target_current_run_ma": None,
            "target_current_sleep_ua": None,
            "default_run_clock_hz": None,
            "allowed_low_power_modes": [],
            "forbidden_low_power_modes": ["standby", "shutdown"],
            "wake_sources": [],
            "wake_latency_ms_max": None,
            "state_retention_required": True,
            "unused_gpio_policy": "keep_board_default",
            "debug_log_policy": "normal",
            "clock_restore_required_after_stop": True,
            "measurement_required": False,
            "measurement_tool": "unknown",
        }
    )


def default_resource_budget() -> dict[str, Any]:
    return deepcopy(
        {
            "schema_version": 1,
            "flash_max_bytes": None,
            "ram_max_bytes": None,
            "heap_max_bytes": 0,
            "main_stack_min_bytes": 1024,
            "rtos_task_count_max": None,
            "rtos_total_stack_max_bytes": None,
            "printf_float_allowed": False,
            "scanf_allowed": False,
            "malloc_allowed": False,
            "recursion_allowed": False,
            "vla_allowed": False,
            "compiler_optimize": "-Os",
            "link_gc_sections_required": True,
        }
    )


def default_rtos_profile() -> dict[str, Any]:
    return deepcopy(
        {
            "schema_version": 1,
            "enabled": False,
            "rtos": "none",
            "static_allocation_required": True,
            "dynamic_allocation_allowed": False,
            "tick_rate_hz_max": 1000,
            "tickless_idle_required_for_low_power": False,
            "scheduler_owns_systick": False,
            "hal_timebase": "systick",
            "hal_delay_after_scheduler": "forbidden",
            "isr_api_rule": "only_from_isr_variants",
            "peripheral_ownership": "baremetal_only",
            "watchdog_supervisor_task": False,
            "stack_high_watermark_report": False,
            "config_assert_required": False,
            "stack_overflow_hook_required": False,
            "malloc_failed_hook_required": False,
        }
    )


def default_project_base() -> dict[str, Any]:
    return deepcopy(
        {
            "schema_version": 1,
            "type": "template",
            "source": "embedded-agent",
            "path": "",
            "project_root": "",
            "toolchain": "template",
            "manifest_path": "",
            "ioc_summary_path": "",
            "note": "默认推荐上传 CubeMX Makefile/CMake 工程作为基座；未上传时使用 embedded-agent 内置模板兜底。",
        }
    )


def merged_profile(value: Any, defaults: dict[str, Any]) -> dict[str, Any]:
    profile = deepcopy(defaults)
    if isinstance(value, dict):
        profile.update(value)
    return profile
