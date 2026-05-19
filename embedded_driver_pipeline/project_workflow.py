from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WorkflowAction:
    id: str
    label: str
    detail: str
    enabled: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "detail": self.detail,
            "enabled": self.enabled,
        }


def project_workflow_state(
    *,
    metadata: dict[str, Any] | None,
    files: list[dict[str, Any]] | None,
    context: dict[str, Any] | None,
    hardware_verification: dict[str, Any] | None,
    requirements: dict[str, Any] | None,
    project_base: dict[str, Any] | None,
    generated_project_dir: str | None,
) -> dict[str, Any]:
    metadata = metadata or {}
    files = files or []
    context = context or {}
    hardware_verification = hardware_verification or {}
    requirements = requirements or {}
    project_base = project_base or {}

    target_chip = str(metadata.get("target_chip") or "").strip()
    target_package = str(metadata.get("target_package") or "").strip()
    template_status = str(metadata.get("template_status") or "").strip()
    cubemx_ready = project_base.get("type") == "cubemx_project" and project_base.get("usable_as_base") is not False
    template_ready = template_status == "ready"
    base_ready = cubemx_ready or template_ready or bool(generated_project_dir)
    has_docs = bool(files) or bool(metadata.get("manual_ids"))
    hardware_ready = bool(hardware_verification.get("ready"))
    hardware_verified = hardware_ready and bool(hardware_verification.get("verified"))
    requirements_ready = bool(requirements.get("ready"))
    generated_ready = bool(generated_project_dir) or template_ready or cubemx_ready
    validation_done = str(metadata.get("status") or "") in {"passed", "build_passed", "verify_passed"}

    steps = [
        _step(
            "project_config",
            "项目配置",
            "done" if target_chip else "current",
            f"{target_chip}{(' · ' + target_package) if target_package else ''}" if target_chip else "先创建或打开项目，并设置目标芯片/封装",
        ),
        _step(
            "project_base",
            "工程基座",
            "done" if cubemx_ready else ("warning" if template_ready else ("pending" if not target_chip else "current")),
            _base_detail(cubemx_ready, template_ready, project_base, template_status),
        ),
        _step(
            "materials",
            "项目资料",
            "done" if has_docs else ("pending" if not base_ready else "current"),
            _materials_detail(files, metadata),
        ),
        _step(
            "parse",
            "资料解析",
            "done" if hardware_ready else ("pending" if not has_docs else "current"),
            "已生成硬件知识、引脚映射和板级画像" if hardware_ready else "解析原理图、手册、协议表格等资料",
        ),
        _step(
            "hardware_review",
            "人工核查",
            "done" if hardware_verified else ("pending" if not hardware_ready else "current"),
            _hardware_review_detail(hardware_verification),
        ),
        _step(
            "requirements",
            "需求文档",
            "done" if requirements_ready else ("pending" if not hardware_verified else "current"),
            "结构化需求和文件树已就绪" if requirements_ready else _requirements_missing_text(requirements),
        ),
        _step(
            "code_agent",
            "代码智能体",
            "current" if requirements_ready else "pending",
            "打开工程目录，运行 /embedded-stm32-generate" if requirements_ready else "等待需求文档完成",
        ),
        _step(
            "validate",
            "编译/烧录/调试",
            "done" if validation_done else "pending",
            "已完成至少一次构建/验证" if validation_done else "代码生成后使用 make all、make flash、make monitor、调试修复验证真实板卡",
        ),
    ]

    action = _next_action(
        target_chip=target_chip,
        template_status=template_status,
        cubemx_ready=cubemx_ready,
        template_ready=template_ready,
        base_ready=base_ready,
        has_docs=has_docs,
        hardware_ready=hardware_ready,
        hardware_verified=hardware_verified,
        requirements_ready=requirements_ready,
        generated_ready=generated_ready,
        requirements=requirements,
    )
    complete_count = sum(1 for step in steps if step["status"] in {"done", "warning"})
    active_index = next((index for index, step in enumerate(steps) if step["status"] == "current"), -1)
    current_index = active_index if active_index >= 0 else min(complete_count, len(steps) - 1)
    current = steps[current_index]
    percent = round((complete_count / len(steps)) * 100)
    if requirements_ready:
        percent = max(percent, 75)

    return {
        "steps": steps,
        "current_step": current,
        "current_index": current_index,
        "step_text": f"{min(current_index + 1, len(steps))}/{len(steps)}",
        "percent": percent,
        "bar_kind": _bar_kind(steps),
        "title": _title_for_step(current),
        "detail": current.get("detail", ""),
        "next_action": action.as_dict(),
    }


def _step(step_id: str, label: str, status: str, detail: str) -> dict[str, str]:
    return {"id": step_id, "label": label, "status": status, "detail": detail}


def _base_detail(cubemx_ready: bool, template_ready: bool, project_base: dict[str, Any], template_status: str) -> str:
    if cubemx_ready:
        toolchain = project_base.get("toolchain") or "未知工具链"
        return f"已使用 CubeMX 工程基座 · {toolchain}"
    if template_ready:
        return "当前使用内置模板兜底；推荐真实开发优先上传 CubeMX 工程压缩包"
    if template_status == "failed":
        return "内置模板初始化失败；建议上传 CubeMX 工程或检查芯片型号"
    return "推荐上传 CubeMX 生成的 Makefile/CMake 工程压缩包"


def _materials_detail(files: list[dict[str, Any]], metadata: dict[str, Any]) -> str:
    manual_count = len(metadata.get("manual_ids") or [])
    if files or manual_count:
        return f"{len(files)} 个上传资料 · {manual_count} 本引用手册"
    return "上传原理图、模块手册、协议表格，或选择手册库资料"


def _hardware_review_detail(status: dict[str, Any]) -> str:
    if status.get("verified"):
        verified_at = str(status.get("verified_at") or "").strip()
        return f"已人工确认{(' · ' + verified_at) if verified_at else ''}"
    if status.get("ready"):
        return "进入需求对话前，需人工核对解析产物与真实原理图一致"
    missing = status.get("missing") or []
    if missing:
        return "等待解析产物：" + "，".join(str(item) for item in missing[:3])
    return "等待资料解析完成"


def _requirements_missing_text(requirements: dict[str, Any]) -> str:
    missing = [str(item) for item in requirements.get("missing") or [] if str(item).strip()]
    if missing:
        return "需要补齐：" + "；".join(missing[:2])
    return "与用户对话后，生成结构化 requirements.md 和文件树"


def _next_action(
    *,
    target_chip: str,
    template_status: str,
    cubemx_ready: bool,
    template_ready: bool,
    base_ready: bool,
    has_docs: bool,
    hardware_ready: bool,
    hardware_verified: bool,
    requirements_ready: bool,
    generated_ready: bool,
    requirements: dict[str, Any],
) -> WorkflowAction:
    if not target_chip:
        return WorkflowAction("project_config", "设置项目配置", "填写目标芯片、封装后保存项目。")
    if template_status == "failed" and not cubemx_ready:
        return WorkflowAction("upload_cubemx", "上传 CubeMX 工程", "内置模板不可用，优先上传 CubeMX Makefile/CMake 工程压缩包。")
    if not cubemx_ready and not template_ready:
        return WorkflowAction("upload_cubemx", "上传 CubeMX 工程", "推荐先上传 CubeMX 生成的 Makefile/CMake 工程压缩包；没有时可继续用内置模板兜底。")
    if not has_docs:
        return WorkflowAction("upload_materials", "上传项目资料", "上传原理图、模块资料、通信协议表格，或选择手册库资料。")
    if not hardware_ready:
        return WorkflowAction("parse_documents", "开始解析资料", "生成 pin_map.json、hardware_knowledge.md、board_profile.json。")
    if not hardware_verified:
        return WorkflowAction("verify_hardware", "人工核查解析结果", "确认解析产物与真实原理图一致后才能进入需求对话。")
    if not requirements_ready:
        return WorkflowAction("requirements_chat", "进入需求对话", _requirements_missing_text(requirements))
    if not generated_ready and base_ready:
        return WorkflowAction("open_code_agent", "打开代码智能体", "恢复工程基座后，在终端运行 /embedded-stm32-generate。")
    return WorkflowAction("open_code_agent", "打开代码智能体", "进入工程目录，运行 /embedded-stm32-generate；后续用 make all/flash/monitor 验证。")


def _bar_kind(steps: list[dict[str, str]]) -> str:
    if any(step["status"] == "failed" for step in steps):
        return "failed"
    if any(step["status"] == "warning" for step in steps):
        return "warning"
    return "current"


def _title_for_step(step: dict[str, str]) -> str:
    if step.get("status") == "failed":
        return f"{step.get('label', '当前步骤')}需要处理"
    return f"当前：{step.get('label', '准备中')}"
