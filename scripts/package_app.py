"""Create an App Service deployment archive without caches or local secrets."""

from __future__ import annotations

import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "out" / "agent.zip"
INCLUDED = (
    "app",
    "web",
    "data",
    "prompts",
    "pyproject.toml",
    "requirements.txt",
    "README.md",
)
EXCLUDED_PARTS = {".git", ".venv", "__pycache__", ".pytest_cache", "eval/out", "redteam/out"}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for relative in INCLUDED:
            source = ROOT / relative
            if source.is_file():
                archive.write(source, relative)
                continue
            for path in source.rglob("*"):
                if not path.is_file() or EXCLUDED_PARTS.intersection(path.parts):
                    continue
                archive.write(path, path.relative_to(ROOT))

    print(output)


if __name__ == "__main__":
    main()
