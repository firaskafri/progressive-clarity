"""Unit checks for deterministic public-page extraction and agent resource safety."""
import unittest

from generate_agent_resources import DocumentParser, find, render, resources


class AgentResourceTests(unittest.TestCase):
    def extract(self, html: str) -> str:
        parser = DocumentParser()
        parser.feed(html)
        return render(find(parser.root, "main"))

    def test_links_are_absolute_and_decorations_are_omitted(self) -> None:
        text = self.extract('<main><p><a href="./downloads/file.zip">Get it</a><span aria-hidden="true">↓</span><button>Copy</button></p></main>')
        self.assertIn("[Get it](https://firaskafri.com/progressive-clarity/downloads/file.zip)", text)
        self.assertNotIn("↓", text)
        self.assertNotIn("Copy", text)

    def test_closed_details_and_code_remain_readable(self) -> None:
        text = self.extract('<main><details><summary>Setup</summary><pre><code>line one\nline two</code></pre></details></main>')
        self.assertIn("**Setup**", text)
        self.assertIn("```text\nline one\nline two\n```", text)

    def test_malformed_html_fails(self) -> None:
        with self.assertRaises(ValueError):
            self.extract("<main><p>Bad</main>")

    def test_summary_does_not_nest_bold_markers(self) -> None:
        text = self.extract('<main><details><summary><strong>Setup</strong></summary></details></main>')
        self.assertIn("**Setup**", text)
        self.assertNotIn("****", text)

    def test_resources_are_deterministic_and_preserve_limits(self) -> None:
        first = resources()
        self.assertEqual(first, resources())
        self.assertIn("cannot guarantee activation", first["llms.txt"])
        self.assertIn("not live model output", first["llms.txt"])
        self.assertIn("## Source and download integrity", first["index.md"])


if __name__ == "__main__":
    unittest.main()
