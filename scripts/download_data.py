"""Download PDF reports listed in data/sources.yaml.

Usage:
    python scripts/download_data.py          # download all
    python scripts/download_data.py --dry    # just list what would be downloaded
"""

from __future__ import annotations

import argparse
import hashlib
import sys
import time
from pathlib import Path

import httpx
import yaml

SOURCES_PATH = Path("data/sources.yaml")
RAW_DIR = Path("data/raw")
MISSING_PATH = Path("data/MISSING.md")

# Mimic a browser to avoid 403s on some sites
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "application/pdf,*/*",
}

TIMEOUT = httpx.Timeout(60.0, connect=30.0)


def load_sources() -> tuple[list[dict], dict[str, str]]:
    """Load document list and fallback URLs from sources.yaml."""
    with open(SOURCES_PATH, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    documents = data.get("documents", [])
    fallbacks = data.get("fallbacks", {})
    return documents, fallbacks


def expected_filename(doc: dict) -> str:
    """Build the target filename: {ticker}_{year}_rapport_annuel.pdf"""
    return f"{doc['ticker']}_{doc['year']}_rapport_annuel.pdf"


def is_valid_pdf(path: Path) -> bool:
    """Check that the file starts with the PDF magic bytes."""
    if not path.exists() or path.stat().st_size < 1024:
        return False
    with open(path, "rb") as f:
        header = f.read(5)
    return header == b"%PDF-"


def sha256(path: Path) -> str:
    """Compute SHA-256 of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def download_one(url: str, dest: Path, client: httpx.Client) -> tuple[bool, str]:
    """Download a single URL to dest. Returns (success, message)."""
    try:
        resp_opts = dict(headers=HEADERS, timeout=TIMEOUT, follow_redirects=True)
        with client.stream("GET", url, **resp_opts) as resp:
            if resp.status_code != 200:
                return False, f"HTTP {resp.status_code}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            with open(dest, "wb") as f:
                for chunk in resp.iter_bytes(chunk_size=8192):
                    f.write(chunk)
        if not is_valid_pdf(dest):
            dest.unlink(missing_ok=True)
            return False, "Downloaded file is not a valid PDF"
        return True, f"OK ({dest.stat().st_size:,} bytes)"
    except httpx.TimeoutException:
        return False, "Timeout"
    except httpx.HTTPError as e:
        return False, f"HTTP error: {e}"
    except Exception as e:
        return False, f"Error: {e}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Download BVC annual reports")
    parser.add_argument(
        "--dry", action="store_true", help="Dry run: list without downloading",
    )
    args = parser.parse_args()

    documents, fallbacks = load_sources()
    print(f"Found {len(documents)} documents in {SOURCES_PATH}")

    if args.dry:
        for doc in documents:
            fname = expected_filename(doc)
            print(f"  {fname} <- {doc['url'][:80]}...")
        return

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    results: list[dict] = []
    failures: list[dict] = []

    with httpx.Client(http2=False) as client:
        for i, doc in enumerate(documents, 1):
            fname = expected_filename(doc)
            dest = RAW_DIR / fname
            label = f"[{i}/{len(documents)}] {doc['company']} {doc['year']}"

            # Skip if already downloaded and valid
            if dest.exists() and is_valid_pdf(dest):
                checksum = sha256(dest)
                print(f"  {label}: SKIP (already exists, {dest.stat().st_size:,} bytes)")
                results.append({**doc, "filename": fname, "status": "exists", "sha256": checksum})
                continue

            print(f"  {label}: downloading from AMMC...", end=" ", flush=True)
            ok, msg = download_one(doc["url"], dest, client)

            # Try fallback if primary failed
            if not ok:
                fallback_key = f"{doc['ticker']}_{doc['year']}"
                fallback_url = fallbacks.get(fallback_key)
                if fallback_url:
                    print(f"FAIL ({msg}). Trying fallback...", end=" ", flush=True)
                    ok, msg = download_one(fallback_url, dest, client)

            if ok:
                checksum = sha256(dest)
                print(f"{msg}, sha256={checksum[:16]}...")
                entry = {**doc, "filename": fname, "status": "downloaded", "sha256": checksum}
                results.append(entry)
            else:
                print(f"FAIL ({msg})")
                failures.append({**doc, "filename": fname, "error": msg})

            # Be polite: wait between requests
            time.sleep(1.5)

    # Summary
    downloaded = [r for r in results if r["status"] == "downloaded"]
    skipped = [r for r in results if r["status"] == "exists"]
    print(f"\n{'='*60}")
    n_dl, n_sk, n_fail = len(downloaded), len(skipped), len(failures)
    print(f"SUMMARY: {n_dl} downloaded, {n_sk} already present, {n_fail} failed")
    print(f"{'='*60}")

    if failures:
        print("\nFailed downloads:")
        for f in failures:
            print(f"  - {f['company']} {f['year']}: {f['error']}")

    # Write checksums file
    checksums_path = RAW_DIR / "checksums.sha256"
    with open(checksums_path, "w", encoding="utf-8") as f:
        for r in results:
            f.write(f"{r['sha256']}  {r['filename']}\n")
    print(f"\nChecksums written to {checksums_path}")

    # Update MISSING.md
    _write_missing(failures)

    if failures:
        print(f"\n{len(failures)} document(s) could not be downloaded.")
        print(f"See {MISSING_PATH} for manual download instructions.")
        sys.exit(0)  # Don't fail the build — missing docs are expected


def _write_missing(failures: list[dict]) -> None:
    """Write/update MISSING.md with documents that couldn't be downloaded."""
    if not failures:
        content = (
            "# Documents manquants\n\n"
            "Tous les documents ont été téléchargés avec succès.\n"
        )
    else:
        lines = [
            "# Documents manquants\n",
            "",
            "Les documents ci-dessous n'ont pas pu être téléchargés automatiquement.",
            "Vous pouvez les récupérer manuellement et les placer dans `data/raw/`.",
            "",
            "| Société | Année | Fichier attendu | Page source | Erreur |",
            "|---------|-------|-----------------|-------------|--------|",
        ]
        for f in failures:
            lines.append(
                f"| {f['company']} | {f['year']} | `{f['filename']}` "
                f"| [lien]({f.get('source_page', f['url'])}) | {f['error']} |"
            )
        lines.append("")
        content = "\n".join(lines)

    with open(MISSING_PATH, "w", encoding="utf-8") as fh:
        fh.write(content)


if __name__ == "__main__":
    main()
