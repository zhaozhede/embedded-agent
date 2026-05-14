from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from embedded_driver_pipeline.experience import record_experience


class ExperienceTest(unittest.TestCase):
    def test_record_experience_appends_jsonl_and_latest(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            report = root / "static_quality_report.json"
            report.write_text(
                json.dumps(
                    {
                        "target": "static_quality",
                        "status": "failed",
                        "finding_count": 1,
                        "findings": [
                            {
                                "kind": "empty_or_void_only_function",
                                "path": "Src/driver_api.c",
                                "line": 5,
                            }
                        ],
                    }
                ),
                encoding="utf-8",
            )

            log_path = record_experience(
                root,
                source="pipeline",
                stage="static_quality",
                outcome="failed",
                project="demo",
                chip="STM32F103C8T6",
                reports=[report],
                tags=("round", "0"),
            )

            self.assertTrue(log_path.exists())
            lines = log_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            entry = json.loads(lines[0])
            self.assertEqual(entry["project"], "demo")
            self.assertEqual(entry["chip"], "STM32F103C8T6")
            self.assertEqual(entry["stage"], "static_quality")
            self.assertIn("empty_or_void_only_function", entry["root_cause_hint"])
            latest = json.loads((root / "experience" / "latest_experience.json").read_text(encoding="utf-8"))
            self.assertEqual(latest["stage"], "static_quality")


if __name__ == "__main__":
    unittest.main()
