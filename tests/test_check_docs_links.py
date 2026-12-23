import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_docs_links import broken_links


class LinkCheckTests(unittest.TestCase):
    def test_existing_relative_and_directory_links(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "docs").mkdir()
            (root / "docs" / "INDEX.md").write_text("[root](../README.md) [dir](../docs/)")
            (root / "README.md").write_text("# Root")
            self.assertEqual([], broken_links(root, "docs/INDEX.md"))

    def test_missing_local_link_is_reported(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text("[missing](docs/nope.md)")
            self.assertEqual(["docs/nope.md"], broken_links(root, "README.md"))

    def test_external_and_anchor_links_are_ignored(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "README.md").write_text(
                "[web](https://example.org/a) [fragment](#intro) [email](mailto:x@y.de)"
            )
            self.assertEqual([], broken_links(root, "README.md"))


if __name__ == "__main__":
    unittest.main()
