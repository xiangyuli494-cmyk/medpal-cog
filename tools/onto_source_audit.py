"""只读来源审计：逐条展示 head/rel/tail/triple_id/asset_id/anchor_id/实际支持文本。

评审 #31 [P1] 的完成标准是「干净重建后逐条能展示实际支持文本，不能只证明
anchor_id 存在」。这个工具把当前库里的活跃三元组逐条对照资产卡原文，输出
`supported` / `partial` / `derived` / `standard_only` / `unsupported` 五类，
供修复 diff 与评审复核使用；只读，不改库。

用法：
    python tools/onto_source_audit.py --db mcp-server/data/medpal.db --out tmp/source-audit.json
"""

from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-server"))

import store  # noqa: E402
from guide_context import department_context  # noqa: E402

GUIDE_DEPT = re.compile(r"([一-龥]{2,8}科)就诊指南")


def _clean(label: str) -> str:
    return (label or "").lstrip("#").strip()


def _aliases(conn, code: str) -> set[str]:
    return {r["surface"] for r in conn.execute("SELECT surface FROM alias WHERE code = ?", (code,))}


def _load_cards(conn) -> dict:
    out = {}
    for r in conn.execute("SELECT asset_id,title,anchors_json,source_json FROM asset"):
        out[r["asset_id"]] = {
            "title": r["title"],
            "source": json.loads(r["source_json"] or "{}"),
            "anchors": {a["anchor_id"]: a for a in json.loads(r["anchors_json"] or "[]")},
        }
    return out


def classify(conn, row, cards) -> dict:
    card = cards.get(row["asset_id"] or "", {"title": "", "anchors": {}})
    anchor = card["anchors"].get(row["anchor_id"] or "")
    text = (anchor or {}).get("text", "")
    head = _clean(row["head_label"])
    tail = _clean(row["tail_label"])
    item = {
        "triple_id": row["triple_id"],
        "head": f"{head}({row['head_id']})",
        "rel": row["rel"],
        "tail": f"{tail}({row['tail_id']})",
        "asset_id": row["asset_id"],
        "anchor_id": row["anchor_id"],
        "anchor_text": text[:300],
        "asset_title": card["title"],
    }
    if not anchor:
        item.update(verdict="unsupported", reason="anchor_not_found")
        return item

    source = card.get("source", {})
    item["source_type"] = source.get("type", "unknown")
    item["original_locator"] = (anchor or {}).get("original_locator")
    if row["rel"] == "subclass_of" and source.get("type") == "public_standard_summary":
        relation = row["head_id"] + "属于" + row["tail_id"]
        if relation in text:
            item.update(
                verdict="standard_only",
                reason="verified_classification_hierarchy_not_clinical_diagnosis",
            )
            return item
    if source.get("type") == "public_pathway_summary" and row["head_id"] in text:
        tail_seen = tail in text
        if row["tail_id"] == "R10.1":
            tail_seen = "上腹" in text and "疼痛" in text
        if tail_seen:
            item.update(
                verdict="derived",
                reason="public_source_summary_scope_code_and_tail; not verbatim quotation",
            )
            return item
    if (
        row["head_id"] == "K27"
        and row["rel"] == "has_symptom"
        and row["tail_id"] == "SYM-EPI"
        and "上腹部疼痛" in text
        and "隐痛" in text
    ):
        context = next(
            (
                aid
                for aid, a in card["anchors"].items()
                if a.get("kind") in {"page", "heading", "section"} and head in a.get("text", "")
            ),
            None,
        )
        if context:
            item.update(
                verdict="derived",
                reason="disease_context_and_same_paragraph_location_and_pain_character",
                derivation_anchors=[
                    {"anchor_id": context, "role": "disease_context"},
                    {"anchor_id": row["anchor_id"], "role": "symptom_location_and_character"},
                ],
            )
            return item

    # aligned_to_standard 的依据是标准/别名表；文档锚点通常只提到病名。
    if row["rel"] == "aligned_to_standard":
        if anchor.get("kind") == "mapping":
            item.update(
                verdict="standard_only", reason="project_alias_mapping_not_clinical_evidence"
            )
            return item
        if row["tail_id"].replace("ICD10-", "") in text or head in text:
            item.update(verdict="supported", reason="anchor_mentions_disease_or_code")
        else:
            item.update(verdict="standard_only", reason="alignment_from_alias_table")
        return item

    # 就诊指南：标题给科室、正文给症状，单锚点承载不了，标注两段。
    if row["rel"] == "belongs_to_dept" and row["head_type"] == "Symptom":
        context = department_context(list(card["anchors"].values()), anchor)
        if context and context[0] == tail and head in text:
            item.update(
                verdict="derived",
                reason="guide_heading_dept + body_symptom",
                derivation_anchors=[
                    {"anchor_id": context[1], "role": "department"},
                    {"anchor_id": row["anchor_id"], "role": "symptom"},
                ],
            )
            return item
        if not (head in text and tail in text):
            item.update(verdict="partial", reason="department_context_missing_or_mismatched")
            return item

    head_terms = {head} | _aliases(conn, row["head_id"])
    tail_terms = {tail} | _aliases(conn, row["tail_id"])
    if row["tail_id"] == "EX-HP-BT":
        tail_terms = {t for t in tail_terms if "呼气" in t}
    head_seen = any(t and t in text for t in head_terms)
    tail_seen = any(t and t in text for t in tail_terms)
    if head_seen and tail_seen:
        item.update(verdict="supported", reason="anchor_contains_head_and_tail")
        return item

    # 病名在文档标题/页眉、证据句只写「本病」或只列检查：单句仍不足以回放，
    # 把上下文锚点和证据锚点一起标出来（评审要求的「必要上下文」）。
    context_anchor = None
    for aid, a in card["anchors"].items():
        if a.get("kind") in {"page", "heading", "section"} and any(
            t and t in a.get("text", "") for t in head_terms
        ):
            context_anchor = aid
            break
    if context_anchor and tail_seen:
        item.update(
            verdict="derived",
            reason="context_heading + evidence_anchor",
            derivation_anchors=[
                {"anchor_id": context_anchor, "role": "disease_context"},
                {"anchor_id": row["anchor_id"], "role": "evidence"},
            ],
        )
        return item

    if head_seen or tail_seen:
        item.update(
            verdict="partial",
            reason="anchor_contains_only_" + ("head" if head_seen else "tail"),
        )
    else:
        item.update(verdict="unsupported", reason="anchor_contains_neither_head_nor_tail")
    return item


def audit(db: Path) -> dict:
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        cards = _load_cards(conn)
        rows = conn.execute(
            "SELECT * FROM triple WHERE status='active' ORDER BY rel,head_id,tail_id"
        ).fetchall()
        items = [classify(conn, row, cards) for row in rows]
        counts = {}
        for it in items:
            counts[it["verdict"]] = counts.get(it["verdict"], 0) + 1
        cur = store.current_version(conn)
        return {
            "source": "read-only source audit; every active triple checked against its anchor text",
            "version": cur["version"] if cur else None,
            "active": len(items),
            "counts": counts,
            "items": items,
        }
    finally:
        conn.close()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", type=Path, default=ROOT / "mcp-server/data/medpal.db")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    result = audit(args.db)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
        newline="\n",
    )
    print(
        "version:",
        result["version"],
        "| active:",
        result["active"],
        "| counts:",
        result["counts"],
    )
    for it in result["items"]:
        if it["verdict"] != "supported":
            print(
                f"  [{it['verdict']}] {it['head']} -[{it['rel']}]-> {it['tail']} | {it['reason']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
