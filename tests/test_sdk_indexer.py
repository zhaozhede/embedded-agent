import json
import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.sdk_indexer import index_sdk, sdk_stub_artifacts


class SdkIndexerTest(unittest.TestCase):
    def test_index_fake_sdk(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sdk = root / "FakeSDK"
            (sdk / "Drivers" / "Inc").mkdir(parents=True)
            (sdk / "Drivers" / "Src").mkdir(parents=True)
            (sdk / "Drivers" / "Inc" / "fake_hal.h").write_text(
                "#define FAKE_OK 0\nvoid HAL_UART_Init(void);\n",
                encoding="utf-8",
            )
            (sdk / "Drivers" / "Src" / "fake_hal.c").write_text("void HAL_UART_Init(void) {}\n", encoding="utf-8")
            out = root / "out"
            artifacts = index_sdk(sdk, out, max_files=20, max_api_entries=20)
            manifest = json.loads(artifacts.manifest_path.read_text(encoding="utf-8"))
            api = json.loads(artifacts.api_index_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["sdk_name"], "FakeSDK")
            self.assertTrue(any(item["name"] == "HAL_UART_Init" for item in api["functions"]))
            self.assertTrue(any(item["name"] == "FAKE_OK" for item in api["macros"]))

    def test_stub_artifacts_without_sdk(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            artifacts = sdk_stub_artifacts(root)
            manifest = json.loads(artifacts.manifest_path.read_text(encoding="utf-8"))
            api = json.loads(artifacts.api_index_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["sdk_name"], "NONE")
            self.assertEqual(manifest["file_count_indexed"], 0)
            self.assertEqual(api["api_entries"], [])


if __name__ == "__main__":
    unittest.main()
