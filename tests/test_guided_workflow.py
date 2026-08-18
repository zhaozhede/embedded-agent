import tempfile
import unittest
import json
from pathlib import Path

from embedded_driver_pipeline.guided_workflow import (
    confirm_guided_requirements,
    confirm_guided_upload_step,
    guided_workflow_state,
    record_guided_stage,
    rollback_guided_to_step,
)
from embedded_driver_pipeline.project_workspace import create_project, list_project_files, read_metadata, refresh_project_context, update_metadata


class GuidedWorkflowTest(unittest.TestCase):
    def test_selected_manuals_do_not_advance_without_project_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp), "manual_only")
            state = {
                "metadata": {"template_status": "ready", "manual_ids": ["manual-a"]},
                "project_base": {"type": "cubemx_project", "toolchain": "Makefile"},
                "files": [{"path": "derived/selected_manuals.md", "kind": "text", "bytes": 32}],
                "selected_manuals": [{"manual_id": "manual-a", "status": "parsed"}],
                "context": {"parsed_artifacts": []},
                "requirements": {},
                "reports": {},
            }

            guided = guided_workflow_state(workspace, state)

        self.assertEqual(guided["state"], "MATERIALS_REQUIRED")
        self.assertEqual(guided["viewState"], "MATERIALS_REQUIRED")

    def test_uploaded_cubemx_base_requires_user_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp), "base_confirm")
            raw_dir = workspace.root / "uploads" / "cubemx_project"
            raw_dir.mkdir(parents=True)
            (raw_dir / "base.zip").write_bytes(b"cubemx-base")
            state = {
                "metadata": {"template_status": "ready"},
                "project_base": {
                    "type": "cubemx_project",
                    "source": "cubemx",
                    "toolchain": "Makefile",
                    "project_root": "output/base_project/cubemx",
                },
                "files": [],
                "selected_manuals": [],
                "context": {"parsed_artifacts": []},
                "requirements": {},
                "reports": {},
            }

            guided = guided_workflow_state(workspace, state)
            self.assertEqual(guided["state"], "BASE_REQUIRED")
            self.assertFalse(guided["uploadConfirmations"]["base"]["confirmed"])

            confirm_guided_upload_step(workspace, state, "BASE_REQUIRED", confirm="yes")
            guided = guided_workflow_state(workspace, state)

        self.assertEqual(guided["state"], "MATERIALS_REQUIRED")
        self.assertTrue(guided["uploadConfirmations"]["base"]["confirmed"])

    def test_uploaded_materials_require_user_confirmation_before_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp), "materials_confirm")
            update_metadata(workspace, {"template_status": "ready"})
            state = {
                "metadata": {"template_status": "ready"},
                "project_base": {},
                "files": [
                    {
                        "path": "uploads/schematic.pdf",
                        "bytes": 8,
                        "sha256": "abc",
                        "kind": "visual_doc",
                        "updated_at": 1,
                    }
                ],
                "selected_manuals": [{"manual_id": "manual-a", "filename": "手册.pdf", "status": "parsed"}],
                "context": {"parsed_artifacts": []},
                "requirements": {},
                "reports": {},
            }

            guided = guided_workflow_state(workspace, state)
            self.assertEqual(guided["state"], "MATERIALS_REQUIRED")
            self.assertFalse(guided["uploadConfirmations"]["materials"]["confirmed"])

            confirm_guided_upload_step(workspace, state, "MATERIALS_REQUIRED", confirm="yes")
            guided = guided_workflow_state(workspace, state)

        self.assertEqual(guided["state"], "PARSE_REQUIRED")
        self.assertTrue(guided["uploadConfirmations"]["materials"]["confirmed"])

    def test_rollback_to_parse_clears_parse_outputs_and_returns_to_parse_frontier(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp), "rollback_parse")
            update_metadata(workspace, {"template_status": "ready"})
            uploads = workspace.root / "uploads"
            uploads.mkdir(parents=True, exist_ok=True)
            (uploads / "schematic.pdf").write_bytes(b"pdf")

            context = refresh_project_context(workspace)
            state = {
                "metadata": read_metadata(workspace),
                "project_base": context.get("project_base", {}),
                "files": list_project_files(workspace),
                "selected_manuals": [],
                "context": {"parsed_artifacts": []},
                "requirements": {},
                "reports": {},
            }
            confirm_guided_upload_step(workspace, state, "MATERIALS_REQUIRED", confirm="yes")

            analysis = workspace.root / "output" / "analysis"
            analysis.mkdir(parents=True, exist_ok=True)
            (analysis / "hardware_knowledge.md").write_text("# hardware", encoding="utf-8")
            (analysis / "pin_map.json").write_text(json.dumps({"pins": []}), encoding="utf-8")
            (analysis / "board_profile.json").write_text(json.dumps({"pins": []}), encoding="utf-8")
            derived = workspace.root / "derived"
            (derived / "protocol_spreadsheets" / "demo.xlsx").mkdir(parents=True)
            (derived / "protocol_spreadsheets" / "demo.xlsx" / "protocol_spreadsheet.protocol.md").write_text(
                "# protocol",
                encoding="utf-8",
            )
            (derived / "document_index.json").write_text("{}", encoding="utf-8")
            (derived / "module_knowledge.md").write_text("# module", encoding="utf-8")

            context = refresh_project_context(workspace)
            parsed_state = {
                "metadata": read_metadata(workspace),
                "project_base": context.get("project_base", {}),
                "files": list_project_files(workspace),
                "selected_manuals": [],
                "context": {"parsed_artifacts": context.get("parsed_artifacts", [])},
                "requirements": {},
                "reports": {},
            }
            self.assertEqual(guided_workflow_state(workspace, parsed_state)["state"], "HARDWARE_REVIEW_REQUIRED")

            rollback_guided_to_step(workspace, parsed_state, "PARSE_REQUIRED", confirm="yes")
            context = refresh_project_context(workspace)
            rolled_back_state = {
                "metadata": read_metadata(workspace),
                "project_base": context.get("project_base", {}),
                "files": list_project_files(workspace),
                "selected_manuals": [],
                "context": {"parsed_artifacts": context.get("parsed_artifacts", [])},
                "requirements": {},
                "reports": {},
            }
            guided = guided_workflow_state(workspace, rolled_back_state)

            self.assertEqual(guided["state"], "PARSE_REQUIRED")
            self.assertEqual(guided["viewState"], "PARSE_REQUIRED")
            self.assertFalse((workspace.root / "output" / "analysis").exists())
            self.assertFalse((workspace.root / "derived" / "protocol_spreadsheets").exists())
            self.assertEqual(guided["artifacts"], [])

    def test_requirements_ready_waits_for_user_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp), "requirements_confirm")
            update_metadata(workspace, {"template_status": "ready", "hardware_verified": True})
            uploads = workspace.root / "uploads"
            uploads.mkdir(parents=True, exist_ok=True)
            (uploads / "schematic.pdf").write_bytes(b"pdf")

            context = refresh_project_context(workspace)
            material_state = {
                "metadata": read_metadata(workspace),
                "project_base": context.get("project_base", {}),
                "files": list_project_files(workspace),
                "selected_manuals": [],
                "context": {"parsed_artifacts": []},
                "requirements": {},
                "reports": {},
            }
            confirm_guided_upload_step(workspace, material_state, "MATERIALS_REQUIRED", confirm="yes")
            requirements_path = workspace.root / "requirements.md"
            requirements_path.write_text("# 需求\n\n## 生成文件树\n\n- Core/Inc/main.h\n\n## 验收标准\n\n- make all 通过\n", encoding="utf-8")
            parsed_context = {
                "parsed_artifacts": [
                    {"path": "output/analysis/hardware_knowledge.md"},
                    {"path": "output/analysis/pin_map.json"},
                    {"path": "output/analysis/board_profile.json"},
                ]
            }
            ready_state = {
                "metadata": read_metadata(workspace),
                "project_base": context.get("project_base", {}),
                "files": list_project_files(workspace),
                "selected_manuals": [],
                "context": parsed_context,
                "hardware_verification": {"verified": True},
                "requirements": {"ready": True, "missing": []},
                "reports": {},
            }

            guided = guided_workflow_state(workspace, ready_state)
            self.assertEqual(guided["state"], "REQUIREMENTS_REQUIRED")
            self.assertFalse(guided["requirements"]["confirmed"])

            confirm_guided_requirements(workspace, ready_state, confirm="yes")
            confirmed_state = {**ready_state, "metadata": read_metadata(workspace)}
            guided = guided_workflow_state(workspace, confirmed_state)

            self.assertEqual(guided["state"], "CODE_AGENT_READY")
            self.assertTrue(guided["requirements"]["confirmed"])

            workflow_dir = workspace.root / "workflow"
            workflow_dir.mkdir(parents=True, exist_ok=True)
            (workflow_dir / "state.json").write_text(
                json.dumps({"state": "HARDWARE_REVIEW_REQUIRED", "view_state": "HARDWARE_REVIEW_REQUIRED"}),
                encoding="utf-8",
            )

            guided = guided_workflow_state(workspace, confirmed_state)

            self.assertEqual(guided["state"], "CODE_AGENT_READY")
            self.assertEqual(guided["viewState"], "CODE_AGENT_READY")

    def test_existing_stm32_project_dir_does_not_skip_code_agent_step(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = create_project(Path(tmp), "code_agent_gate")
            update_metadata(
                workspace,
                {
                    "template_status": "ready",
                    "hardware_verified": True,
                    "generated_project_dir": str(workspace.output_dir / "stm32_project"),
                },
            )
            (workspace.output_dir / "stm32_project").mkdir(parents=True)
            (workspace.root / "uploads").mkdir(parents=True, exist_ok=True)
            (workspace.root / "uploads" / "schematic.pdf").write_bytes(b"pdf")
            (workspace.root / "requirements.md").write_text(
                "# 需求\n\n## 生成文件树\n\n- Core/Inc/main.h\n- Core/Src/main.c\n\n## 验收标准\n\n- make all 通过\n",
                encoding="utf-8",
            )
            context = refresh_project_context(workspace)
            state = {
                "metadata": read_metadata(workspace),
                "project_base": context.get("project_base", {}),
                "files": list_project_files(workspace),
                "selected_manuals": [],
                "context": {
                    "parsed_artifacts": [
                        {"path": "output/analysis/hardware_knowledge.md"},
                        {"path": "output/analysis/pin_map.json"},
                        {"path": "output/analysis/board_profile.json"},
                    ]
                },
                "hardware_verification": {"verified": True},
                "requirements": {"ready": True, "missing": [], "confirmed": True},
                "reports": {},
                "generated_project_dir": str(workspace.output_dir / "stm32_project"),
            }
            confirm_guided_upload_step(workspace, state, "MATERIALS_REQUIRED", confirm="yes")
            confirm_guided_requirements(workspace, state, confirm="yes")
            state = {**state, "metadata": read_metadata(workspace)}

            guided = guided_workflow_state(workspace, state)

            self.assertEqual(guided["state"], "CODE_AGENT_READY")
            self.assertIsNone(guided["codeAgent"])

            record_guided_stage(workspace, "CODE_AGENT_READY", state, event="code_agent_opened", detail="终端已打开")
            guided = guided_workflow_state(workspace, state)

            self.assertEqual(guided["state"], "VALIDATION_REQUIRED")
            self.assertIsNotNone(guided["codeAgent"])


if __name__ == "__main__":
    unittest.main()
