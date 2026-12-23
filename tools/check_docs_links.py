#!/usr/bin/env python3
"""Check relative links in the repository's navigation Markdown files."""

import argparse
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

LINK = re.compile(r"\]\(([^)]+)\)")
DEFAULT_FILES = (
    "README.md", "docs/README.md", "docs/INDEX.md", "docs/FILE-CATALOG.md",
    "docs/CONVENTIONS.md", "docs/RELEASE.md", "docs/V0.5/INDEX.md",
    "docs/test-logs/README.md", "docs/handover/README.md",
    "docs/calibration/README.md", "src/README.md", "tools/README.md",
    "tests/README.md", "automation/README.md",
)


def broken_links(root: Path, document: str) -> list[str]:
    root = root.resolve()
    source = (root / document).resolve()
    if not source.is_file() or not source.is_relative_to(root):
        return [document + " (document missing)"]
    missing = []
    for match in LINK.finditer(source.read_text(encoding="utf-8")):
        raw = match.group(1).strip().split(maxsplit=1)[0]
        if raw.startswith("#"):
            continue
        uri = urlsplit(raw)
        if uri.scheme or uri.netloc or not uri.path:
            continue
        destination = (source.parent / unquote(uri.path)).resolve()
        if not destination.is_relative_to(root) or not destination.exists():
            missing.append(raw)
    return missing


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", default=DEFAULT_FILES)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    errors = [(name, link) for name in args.paths for link in broken_links(args.root, name)]
    for name, link in errors:
        print(f"{name}: broken link: {link}")
    print(f"Checked {len(args.paths)} document(s); {len(errors)} broken links.")
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
