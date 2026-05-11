import shutil
import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.project_git import (
    checkout_project_branch,
    commit_project_milestone,
    ensure_project_repo,
    sanitize_branch_name,
)


class ProjectGitTest(unittest.TestCase):
    def test_sanitize_branch_name(self):
        self.assertEqual(sanitize_branch_name("修复 round 1"), "round-1")
        self.assertEqual(sanitize_branch_name("feature/uart bringup"), "feature/uart-bringup")

    @unittest.skipIf(shutil.which("git") is None, "git is not installed")
    def test_commit_project_milestone(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "main.c").write_text("int main(void){return 0;}\n", encoding="utf-8")

            init_event = ensure_project_repo(root)
            branch_event = checkout_project_branch(root, "feature/test milestone")
            commit_event = commit_project_milestone(root, "构建通过：测试")

            self.assertEqual(init_event.returncode, 0)
            self.assertEqual(branch_event.returncode, 0)
            self.assertEqual(commit_event.returncode, 0)
            self.assertTrue((root / ".git").exists())


if __name__ == "__main__":
    unittest.main()
