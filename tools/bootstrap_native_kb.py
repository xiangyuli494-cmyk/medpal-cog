"""Register project anchor passages through the Nexent native chunk API.

Requires a prepared native index/embedding model and a private Mozilla cookie jar.
Does not create fake vectors or silently fall back to local search.
"""

from __future__ import annotations

import argparse
import http.cookiejar
import json
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:3000/api")
    parser.add_argument("--index", required=True, help="Physical index returned by Nexent /indices")
    parser.add_argument("--cookie-jar", required=True, type=Path)
    parser.add_argument(
        "--cards", type=Path, default=Path(__file__).resolve().parents[1] / "data/asset-cards"
    )
    parser.add_argument("--receipt", type=Path, default=Path("native-index-receipt.json"))
    args = parser.parse_args()
    jar = http.cookiejar.MozillaCookieJar(str(args.cookie_jar))
    jar.load(ignore_discard=True, ignore_expires=True)
    client = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), urllib.request.HTTPCookieProcessor(jar)
    )
    receipts = []
    for path in sorted(args.cards.glob("*.json")):
        card = json.loads(path.read_text(encoding="utf-8"))
        for anchor in card.get("anchors", []):
            if anchor.get("kind") == "mapping" or not anchor.get("text", "").strip():
                continue
            source = card.get("source", {})
            payload = {
                "content": anchor["text"],
                "title": card["title"],
                "filename": path.name,
                "path_or_url": source.get("url", source.get("path", path.name)),
                "chunk_id": anchor["anchor_id"],
                "metadata": {
                    "asset_id": card["asset_id"],
                    "anchor_id": anchor["anchor_id"],
                    "source_type": source.get("type", "unknown"),
                    "text_kind": source.get("text_kind", "original_project_anchor"),
                },
            }
            request = urllib.request.Request(
                args.base_url.rstrip("/") + "/indices/" + args.index + "/chunk",
                data=json.dumps(payload, ensure_ascii=False).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with client.open(request, timeout=180) as response:
                result = json.load(response)
            receipts.append({"anchor_id": anchor["anchor_id"], "response": result})
            args.receipt.write_text(
                json.dumps(receipts, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            print("Indexed", len(receipts), anchor["anchor_id"], flush=True)
    print("Completed", len(receipts), "passages; verify with native hybrid retrieval before use.")


if __name__ == "__main__":
    main()
