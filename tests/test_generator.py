import tempfile
import unittest
from pathlib import Path

from embedded_driver_pipeline.generator import parse_and_write_file_blocks


class GeneratorTest(unittest.TestCase):
    def test_parse_file_blocks(self):
        text = """```file: Makefile
build:
\t@echo ok
```
```file: Src/main.c
int main(void) { return 0; }
```"""
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            written = parse_and_write_file_blocks(text, root)
            self.assertEqual(len(written), 2)
            self.assertTrue((root / "Makefile").exists())
            self.assertTrue((root / "Src" / "main.c").exists())

    def test_reject_unsafe_path(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                parse_and_write_file_blocks("```file: ../bad\nx\n```", Path(temp))


if __name__ == "__main__":
    unittest.main()
