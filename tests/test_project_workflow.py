import unittest

from embedded_driver_pipeline.project_workflow import project_workflow_state


class ProjectWorkflowTest(unittest.TestCase):
    def test_guides_new_project_to_cubemx_base_first(self):
        workflow = project_workflow_state(
            metadata={"target_chip": "STM32F103C8T6", "target_package": "LQFP48"},
            files=[],
            context={},
            hardware_verification={},
            requirements={},
            project_base={},
            generated_project_dir=None,
        )

        self.assertEqual(workflow["next_action"]["id"], "upload_cubemx")
        self.assertEqual(workflow["steps"][1]["status"], "current")

    def test_requires_hardware_review_before_requirements_chat(self):
        workflow = project_workflow_state(
            metadata={"target_chip": "STM32F103C8T6", "manual_ids": ["manual-a"]},
            files=[{"path": "uploads/schematic.pdf"}],
            context={"digest": "abc"},
            hardware_verification={"ready": True, "verified": False},
            requirements={"ready": False},
            project_base={"type": "cubemx_project", "toolchain": "Makefile"},
            generated_project_dir="/tmp/project/output/stm32_project",
        )

        self.assertEqual(workflow["next_action"]["id"], "verify_hardware")
        self.assertEqual(workflow["steps"][4]["status"], "current")
        self.assertEqual(workflow["steps"][5]["status"], "pending")

    def test_selected_manuals_do_not_replace_project_documents(self):
        workflow = project_workflow_state(
            metadata={"target_chip": "STM32F103C8T6", "manual_ids": ["manual-a"]},
            files=[],
            context={},
            hardware_verification={},
            requirements={},
            project_base={"type": "cubemx_project", "toolchain": "Makefile"},
            generated_project_dir=None,
        )

        self.assertEqual(workflow["next_action"]["id"], "upload_materials")
        self.assertEqual(workflow["steps"][2]["status"], "current")
        self.assertEqual(workflow["steps"][3]["status"], "pending")

    def test_requirements_ready_opens_code_agent(self):
        workflow = project_workflow_state(
            metadata={"target_chip": "STM32F103C8T6"},
            files=[{"path": "uploads/schematic.pdf"}],
            context={"digest": "abc"},
            hardware_verification={"ready": True, "verified": True},
            requirements={"ready": True},
            project_base={"type": "cubemx_project", "toolchain": "Makefile"},
            generated_project_dir="/tmp/project/output/stm32_project",
        )

        self.assertEqual(workflow["next_action"]["id"], "open_code_agent")
        self.assertGreaterEqual(workflow["percent"], 75)


if __name__ == "__main__":
    unittest.main()
