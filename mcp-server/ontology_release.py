"""可复现来源补充：在来源修复v1.1之后发布v1.2，保留原始快照。"""

from __future__ import annotations

import json
import os
from pathlib import Path

import store


def apply() -> dict:
    root = Path(__file__).resolve().parents[1]
    payload = json.loads((root / "data/release_sources.json").read_text(encoding="utf-8"))
    conn = store.connect(os.environ.get("MEDPAL_DB") or None)
    try:
        current = store.current_version(conn)
        if current and current["version"] == "v1.2":
            return {"ok": True, "already": True, "version": "v1.2"}
        if not current or current["version"] != "v1.1":
            return {"ok": False, "reason": "repair_v1_1_first"}
        for card in payload["source_cards"]:
            store.upsert_asset(conn, card)
            folder = root / "data/asset-cards"
            folder.mkdir(parents=True, exist_ok=True)
            (folder / (card["asset_id"] + ".json")).write_text(
                json.dumps(card, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        added = 0
        for item in payload["added"]:
            prov = item["provenance"]
            if not prov["anchor_id"].startswith(prov["asset_id"] + "#"):
                raise ValueError("source_anchor_mismatch")
            if not store._evidence_exists(conn, prov["anchor_id"]):
                raise ValueError("source_anchor_missing")
            added += bool(store.add_triple(conn, item, version="v1.2"))
        card = store.get_asset(conn, "AST-2026-036164")
        anchor = next(a for a in card["anchors"] if a["anchor_id"].endswith("s2.p1"))
        if not ("上腹部疼痛" in anchor["text"] and "隐痛" in anchor["text"]):
            raise ValueError("revised_symptom_source_missing")
        conn.execute(
            "UPDATE triple SET asset_id=?,anchor_id=? WHERE head_id='K27' "
            "AND rel='has_symptom' AND tail_id='SYM-EPI' AND status='active'",
            (card["asset_id"], anchor["anchor_id"]),
        )
        conn.commit()
        snap = store.snapshot(conn, "v1.2", "公开路径摘述与WHO真实分类层级；关联路径非患者诊断")
        return {"ok": True, "added": added, "snapshot": snap}
    finally:
        conn.close()


if __name__ == "__main__":
    result = apply()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(0 if result["ok"] else 1)
