"""Checks that the tag matches manifest.json and prints the CHANGELOG section for it.

Usage: python3 .github/scripts/release_notes.py v0.6.0
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def main(tag: str) -> int:
    version = tag.removeprefix("v")
    manifest = json.loads(
        (ROOT / "custom_components/protect_sensor_bridge/manifest.json").read_text(encoding="utf-8")
    )
    if manifest["version"] != version:
        print(
            f"Tag {tag} does not match manifest.json version {manifest['version']}. "
            "Update manifest.json first.",
            file=sys.stderr,
        )
        return 1
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(version)}\s*$(.*?)(?=^## |\Z)", changelog, re.M | re.S)
    if not match or not match.group(1).strip():
        print(f"No section '## {version}' found in CHANGELOG.md.", file=sys.stderr)
        return 1
    print(match.group(1).strip())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
