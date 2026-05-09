import unittest

from embedded_driver_pipeline.json_tools import extract_json_object


class JsonToolsTest(unittest.TestCase):
    def test_extract_plain_json(self):
        self.assertEqual(extract_json_object('{"a": 1}')["a"], 1)

    def test_extract_fenced_json(self):
        text = 'notes\n```json\n{"pins": [{"pin": "PA9"}]}\n```\n'
        self.assertEqual(extract_json_object(text)["pins"][0]["pin"], "PA9")

    def test_extract_embedded_json(self):
        text = 'prefix {"a": {"b": 2}} suffix'
        self.assertEqual(extract_json_object(text)["a"]["b"], 2)


if __name__ == "__main__":
    unittest.main()
