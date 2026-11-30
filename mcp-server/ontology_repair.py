"""v1.1 来源修复：废弃无原文支持的边、把可换源的边绑到正确锚点、补有原文支持的新边。

评审 #31 [P1] 要求「干净重建后逐条能展示实际支持文本」。v0.9/v1.0 是历史版本，
不在原文件上改写；这里生成一次**新的** v1.1 提交：
- `deprecate`：原文不支持、当前也没有合法来源的边（含 `pick_anchor` 兜底产生的）。
- `revise`：关系本身成立，但原锚点不在讲这个 head/tail；换到正确锚点。
- `new`：文档写明、类型合法、此前没有入库的关系。

同时把每条的动作与理由写到 `docs/handoff/evidence/ontology-v1.1-reasons.json`，
供 T1/T3 复核与进化演示使用。脚本幂等：当前已是 v1.1 时跳过。
"""

from __future__ import annotations

import argparse
import json
import os
import uuid
from pathlib import Path

import server
import store

ROOT = Path(__file__).resolve().parents[1]
REASONS = ROOT / "docs" / "handoff" / "evidence" / "W3-T2-ontology-v1.1-reasons.json"

# (head_id, rel, tail_id) -> 理由。deprecate 用。
DEPRECATE = {
    ("K21", "has_symptom", "SYM-HEART"): "原文无 K21→烧心 的句子；旧实现兜底到文档标题",
    ("K21", "belongs_to_dept", "DEP-GI"): "原文没有 K21 的科室句；旧实现兜底到文档标题",
    ("K29", "has_symptom", "SYM-EPI"): "命中的上腹隐痛句在 K27 路径里，未提胃炎",
    ("K29", "belongs_to_dept", "DEP-GI"): "命中的消化性溃疡标题未提胃炎或科室",
    ("K29", "requires_exam", "EX-HP-BT"): "命中的呼气试验句在 K27 路径里，未提胃炎",
    ("R10.1", "has_symptom", "SYM-EPI"): "命中的上腹隐痛句在 K27 路径里，未提上腹部痛",
    ("SYM-EPI", "diagnosed_by", "K27"): "「确诊依赖胃镜」是 K27 的检查句，不是症状诊断",
}

# (head_id, rel, tail_id) -> (asset_id, anchor_id, 理由)
RESOURCE = {
    ("K21", "aligned_to_standard", "ICD10-K21"): (
        "AST-LOCAL-ICD-MAPPING",
        "AST-LOCAL-ICD-MAPPING#K21",
        "改引项目别名表映射，非临床事实证据",
    ),
    ("K29", "aligned_to_standard", "ICD10-K29"): (
        "AST-LOCAL-ICD-MAPPING",
        "AST-LOCAL-ICD-MAPPING#K29",
        "改引项目别名表映射，非临床事实证据",
    ),
    ("K27", "belongs_to_dept", "DEP-GI"): (
        "AST-2026-5c2a0d",
        "AST-2026-5c2a0d#s2.p1.c1",
        "pathway_05 明写「消化性溃疡…就诊科室 消化内科」",
    ),
    ("K27", "aligned_to_standard", "ICD10-K27"): (
        "AST-2026-5c2a0d",
        "AST-2026-5c2a0d#s2.p1.c1",
        "pathway_05 明写「消化性溃疡（ICD-10 K27）」",
    ),
    ("K29", "requires_exam", "EX-GASTRO"): (
        "AST-2026-17b719",
        "AST-2026-17b719#p1.t1.r4",
        "检查表行「胃炎 | 胃镜 | 胃功能四项」",
    ),
    ("K27", "requires_exam", "EX-GASTRO"): (
        "AST-2026-5c2a0d",
        "AST-2026-5c2a0d#s3.p1.c1",
        "pathway_05 检查项目行列出「胃镜」",
    ),
    ("K27", "requires_exam", "EX-HP-BT"): (
        "AST-2026-000137",
        "AST-2026-000137#s3.p1.c1",
        "pathway_k27 明写「消化性溃疡患者需要做幽门螺杆菌呼气试验」",
    ),
    ("K21", "requires_exam", "EX-GASTRO"): (
        "AST-2026-17b719",
        "AST-2026-17b719#p1.t1.r5",
        "检查表行「胃食管反流病 | 胃镜 | 24小时pH监测」",
    ),
    ("SYM-EPI", "belongs_to_dept", "DEP-GI"): (
        "AST-2026-7e430e",
        "AST-2026-7e430e#p1.pre",
        "就诊指南：标题 p1.h1「消化内科就诊指南」+ 正文 p1.pre「上腹隐痛」",
    ),
}

# 新边：(head_id, head_label, head_type, rel, tail_id, tail_label, tail_type,
#        asset, anchor, conf, 理由)
NEW = [
    (
        "K27",
        "消化性溃疡",
        "Disease",
        "has_symptom",
        "SYM-EPI",
        "上腹隐痛",
        "Symptom",
        "AST-2026-000137",
        "AST-2026-000137#s2.p1.c2",
        0.9,
        "pathway_k27 「上腹隐痛常于夜间加重，进食后可暂时缓解」",
    ),
    (
        "K27",
        "消化性溃疡",
        "Disease",
        "has_symptom",
        "R10.1",
        "上腹部痛",
        "Symptom",
        "AST-2026-036164",
        "AST-2026-036164#p1.s2.p1",
        0.85,
        "pdf_01 「上腹部疼痛是本病的主要症状」，本病=消化性溃疡（p1.pre 标题）",
    ),
    (
        "K27",
        "消化性溃疡",
        "Disease",
        "requires_exam",
        "EX-PATH",
        "病理检查",
        "Exam",
        "AST-2026-000137",
        "AST-2026-000137#s2.p1.c3",
        0.85,
        "pathway_k27 「确诊依赖胃镜检查与病理」",
    ),
]


# v1.1 归一：同义写法落回已有节点，避免以后再长出重复节点。
# 放在 repair 而不是 seed：seed 的别名表是 v0.9/v1.0 基线的一部分，不能改。
REPAIR_ALIASES = [
    ("幽门螺杆菌检测", "EX-36cc73", "local", "Exam", 0.85),
    ("上腹部疼痛", "R10.1", "ICD-10", "Symptom", 0.92),
    ("病理", "EX-PATH", "local", "Exam", 0.8),
]


def _row(conn, head_id, rel, tail_id):
    return conn.execute(
        "SELECT * FROM triple WHERE head_id=? AND rel=? AND tail_id=? AND status='active'",
        (head_id, rel, tail_id),
    ).fetchone()


def _item(conn, row, kind, **extra):
    return {
        "kind": kind,
        "head": {"id": row["head_id"], "type": row["head_type"], "label": row["head_label"]},
        "rel": row["rel"],
        "tail": {"id": row["tail_id"], "type": row["tail_type"], "label": row["tail_label"]},
        "confidence": row["confidence"],
        "provenance": {"asset_id": row["asset_id"], "anchor_id": row["anchor_id"]},
        "target_triple_id": row["triple_id"],
        **extra,
    }


def plan(conn) -> tuple[list[dict], list[dict]]:
    """返回 (提交项, 理由清单)。只依赖当前活跃集，不写库。"""
    items, reasons = [], []
    for (head, rel, tail), why in DEPRECATE.items():
        row = _row(conn, head, rel, tail)
        if not row:
            reasons.append(
                {
                    "action": "skip",
                    "triple": f"{head} -[{rel}]-> {tail}",
                    "why": "不在活跃集",
                }
            )
            continue
        items.append(_item(conn, row, "deprecate", replacement_id="", conflict={}))
        reasons.append(
            {
                "action": "deprecate",
                "triple_id": row["triple_id"],
                "triple": f"{head} -[{rel}]-> {tail}",
                "why": why,
            }
        )
    for (head, rel, tail), (asset_id, anchor_id, why) in RESOURCE.items():
        row = _row(conn, head, rel, tail)
        if not row:
            reasons.append(
                {
                    "action": "skip",
                    "triple": f"{head} -[{rel}]-> {tail}",
                    "why": "不在活跃集",
                }
            )
            continue
        if asset_id == "AST-LOCAL-ICD-MAPPING" and not store.get_asset(conn, asset_id):
            reasons.append(
                {
                    "action": "skip",
                    "triple": f"{head} -[{rel}]-> {tail}",
                    "why": "项目映射依据缺失，未猜测来源",
                }
            )
            continue
        items.append(
            _item(
                conn,
                row,
                "revise",
                provenance={"asset_id": asset_id, "anchor_id": anchor_id},
                confidence=row["confidence"],
            )
        )
        reasons.append(
            {
                "action": "revise",
                "triple_id": row["triple_id"],
                "triple": f"{head} -[{rel}]-> {tail}",
                "from": {"asset_id": row["asset_id"], "anchor_id": row["anchor_id"]},
                "to": {"asset_id": asset_id, "anchor_id": anchor_id},
                "why": why,
            }
        )
    for head, hlabel, htype, rel, tail, tlabel, ttype, asset, anchor, conf, why in NEW:
        existing = _row(conn, head, rel, tail)
        if existing:
            reasons.append(
                {
                    "action": "skip",
                    "triple": f"{head} -[{rel}]-> {tail}",
                    "why": "已存在",
                }
            )
            continue
        items.append(
            {
                "kind": "new",
                "head": {"id": head, "type": htype, "label": hlabel},
                "rel": rel,
                "tail": {"id": tail, "type": ttype, "label": tlabel},
                "confidence": conf,
                "provenance": {"asset_id": asset, "anchor_id": anchor},
            }
        )
        reasons.append(
            {
                "action": "new",
                "triple": f"{head} -[{rel}]-> {tail}",
                "asset_id": asset,
                "anchor_id": anchor,
                "why": why,
            }
        )
    return items, reasons


def apply(version: str = "v1.1", note: str = "") -> dict:
    conn = store.connect(os.environ.get("MEDPAL_DB") or None)
    try:
        cur = store.current_version(conn)
        if cur and cur["version"] == version:
            return {"ok": True, "already": True, "version": version}
        # Local mapping evidence is explicitly an alias-table export, not a clinical citation.
        mapping_asset = "AST-LOCAL-ICD-MAPPING"
        mapping_anchors = []
        for code, label in [("K21", "胃食管反流病"), ("K29", "胃炎")]:
            if conn.execute(
                "SELECT 1 FROM alias WHERE code=? AND scheme='ICD-10'", (code,)
            ).fetchone():
                aid = f"{mapping_asset}#{code}"
                mapping_anchors.append(
                    {
                        "anchor_id": aid,
                        "kind": "mapping",
                        "text": (
                            f"项目别名表映射：{label} → ICD-10 {code}；"
                            "仅作实体编码归一，非临床事实证据。"
                        ),
                    }
                )
        if mapping_anchors:
            store.upsert_asset(
                conn,
                {
                    "asset_id": mapping_asset,
                    "title": "项目ICD-10别名映射表（非临床资料）",
                    "modality": "table",
                    "source": {"type": "project_mapping", "path": "mcp-server/seed.py"},
                    "anchors": mapping_anchors,
                },
            )
        conn.execute("DELETE FROM alias WHERE surface='幽门螺杆菌检测' AND code='EX-HP-BT'")
        for surface, code, scheme, etype, conf in REPAIR_ALIASES:
            conn.execute(
                "INSERT OR REPLACE INTO alias "
                "(surface,code,scheme,entity_type,confidence) VALUES (?,?,?,?,?)",
                (surface, code, scheme, etype, conf),
            )
        conn.commit()
        items, reasons = plan(conn)
        if not items:
            return {"ok": False, "reason": "empty_diff"}
        diff_id = "DF-REPAIR-" + uuid.uuid4().hex[:8]
        conn.execute(
            "INSERT INTO pending_diff (diff_id,status,payload,created_at) VALUES (?,?,?,?)",
            (diff_id, "pending", json.dumps(items, ensure_ascii=False), store.now()),
        )
        conn.commit()
    finally:
        conn.close()

    res = server.onto_commit(
        diff_id=diff_id,
        version=version,
        note=note or f"{version} 来源修复：废弃无依据边 / 换源 / 补可支持边",
    )
    if res.get("ok"):
        REASONS.parent.mkdir(parents=True, exist_ok=True)
        REASONS.write_text(
            json.dumps(
                {"version": version, "diff_id": diff_id, "items": reasons},
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
            newline="\n",
        )
        res["reasons_path"] = str(REASONS)
    return res


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", default="v1.1", help="新版本号；已有 v1.1 的库应显式传入 v1.2")
    parser.add_argument("--note", default="")
    args = parser.parse_args()
    res = apply(version=args.version, note=args.note)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
