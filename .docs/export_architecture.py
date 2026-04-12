"""Export the current tldraw-desktop architecture canvas to .assets/architecture.png.

Usage:
    poetry run python .docs/export_architecture.py [--host localhost] [--port 7236] [--doc <id>] [--size large]
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent.parent / ".assets" / "architecture.png"


def _get(url: str) -> bytes:
    try:
        with urllib.request.urlopen(url, timeout=15) as resp:  # nosec B310
            return resp.read()
    except urllib.error.HTTPError as e:
        sys.exit(f"GET {url} → HTTP {e.code}: {e.read().decode(errors='replace')}")
    except urllib.error.URLError as e:
        sys.exit(f"GET {url} → {e.reason}")


def resolve_doc(host: str, port: int, doc: str | None) -> str:
    if doc:
        return doc
    body = _get(f"http://{host}:{port}/api/doc")
    docs = json.loads(body).get("docs", [])
    if not docs:
        sys.exit("No open tldraw-desktop canvases. Open architecture.tldr and retry.")
    return docs[0]["id"]


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=7236)
    p.add_argument("--doc", default=None)
    p.add_argument(
        "--size", default="large", choices=["small", "medium", "large", "full"]
    )
    args = p.parse_args()

    doc_id = resolve_doc(args.host, args.port, args.doc)
    png = _get(
        f"http://{args.host}:{args.port}/api/doc/{doc_id}/screenshot?size={args.size}"
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(png)
    print(f"✅ Wrote {OUTPUT} ({len(png)} bytes)")  # noqa: T201


if __name__ == "__main__":
    main()
