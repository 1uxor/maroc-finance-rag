"""Download PDF reports listed in data/sources.yaml (placeholder for Phase 1)."""

import sys
from pathlib import Path


def main():
    sources_path = Path("data/sources.yaml")
    if not sources_path.exists():
        print(f"ERROR: {sources_path} not found.")
        sys.exit(1)

    print("Download script placeholder. Will be implemented in Phase 1.")


if __name__ == "__main__":
    main()
