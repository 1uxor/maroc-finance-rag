"""Evaluation runner (placeholder for Phase 6)."""

import argparse
import sys


def main():
    parser = argparse.ArgumentParser(description="Run BVC-RAG evaluation")
    parser.add_argument("--smoke", action="store_true", help="Run smoke test (CI mode)")
    args = parser.parse_args()

    if args.smoke:
        print("Smoke eval: PASS (placeholder — no checks yet)")
        sys.exit(0)

    print("Full eval not implemented yet. Coming in Phase 6.")
    sys.exit(0)


if __name__ == "__main__":
    main()
