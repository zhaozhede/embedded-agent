import unittest

from embedded_driver_pipeline.manual_parser_bridge import _md_to_html


class ManualParserBridgeTests(unittest.TestCase):
    def test_markdown_table_html_ignores_separator_and_outer_pipes(self):
        html = _md_to_html(
            "\n".join(
                [
                    "| 命令 | 说明 |",
                    "| --- | --- |",
                    "| AT+CWSAP | 设置 SSID\\|密码 |",
                ]
            )
        )

        self.assertIn("<th>命令</th><th>说明</th>", html)
        self.assertIn("<td>AT+CWSAP</td><td>设置 SSID|密码</td>", html)
        self.assertNotIn("<td>---</td>", html)
        self.assertNotIn("<th></th>", html)

    def test_markdown_lists_are_grouped(self):
        html = _md_to_html("- 第一项\n- 第二项")

        self.assertIn("<ul>\n<li>第一项</li>\n<li>第二项</li>\n</ul>", html)
        self.assertEqual(html.count("<ul>"), 1)


if __name__ == "__main__":
    unittest.main()
