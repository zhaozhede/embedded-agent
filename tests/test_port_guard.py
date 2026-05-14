from pathlib import Path
import unittest
from unittest.mock import patch

from embedded_driver_pipeline.port_guard import PortOwner, _is_owned_web_process, release_owned_web_port


class PortGuardTest(unittest.TestCase):
    def test_owned_web_process_requires_same_repo_cwd(self):
        root = Path("/tmp/demo-repo")
        owner = PortOwner(
            pid=123,
            command="python3 -m embedded_driver_pipeline web --port 4173",
            cwd=str(root),
        )
        with patch.object(Path, "resolve", lambda self: self):
            self.assertTrue(_is_owned_web_process(owner, root))
            self.assertFalse(_is_owned_web_process(owner, Path("/tmp/other-repo")))

    def test_foreign_port_owner_is_not_released(self):
        owner = PortOwner(pid=321, command="python3 -m http.server 4173", cwd="/tmp/demo-repo")
        with (
            patch("embedded_driver_pipeline.port_guard._can_bind", return_value=False),
            patch("embedded_driver_pipeline.port_guard._listeners_on_port", return_value=[owner]),
            patch("embedded_driver_pipeline.port_guard._terminate") as terminate,
        ):
            with self.assertRaisesRegex(RuntimeError, "不是当前项目启动的 Web 服务"):
                release_owned_web_port("127.0.0.1", 4173, Path("/tmp/demo-repo"))
        terminate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
