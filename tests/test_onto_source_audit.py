"""来源审计：每条活跃关系必须能对回原文，不能只证明 anchor_id 存在。"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-server"))
sys.path.insert(0, str(ROOT / "tools"))

import store  # noqa: E402

spec = importlib.util.spec_from_file_location("audit", ROOT / "tools/onto_source_audit.py")
audit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


@pytest.fixture
def conn(tmp_path, monkeypatch):
    db = tmp_path / "audit.db"
    monkeypatch.setattr(store, "DB_PATH", db)
    monkeypatch.setattr(store, "DATA_DIR", tmp_path / "data")
    (tmp_path / "data").mkdir()
    c = store.connect()
    for surface, code, etype in [
        ("上腹隐痛", "SYM-EPI", "Symptom"),
        ("烧心", "SYM-HEART", "Symptom"),
        ("消化内科", "DEP-GI", "Department"),
    ]:
        c.execute(
            "INSERT OR REPLACE INTO alias (surface,code,scheme,entity_type,confidence) "
            "VALUES (?,?,?,?,?)",
            (surface, code, "local", etype, 0.9),
        )
    c.commit()
    yield c
    c.close()


def _asset(conn, asset_id, title, anchors):
    conn.execute(
        "INSERT OR REPLACE INTO asset(asset_id,title,modality,anchors_json) VALUES (?,?,?,?)",
        (asset_id, title, "text", json.dumps(anchors, ensure_ascii=False)),
    )
    conn.commit()


def _triple(conn, head, rel, tail, asset, anchor):
    store.add_triple(
        conn,
        {
            "head": head,
            "rel": rel,
            "tail": tail,
            "confidence": 0.9,
            "provenance": {"asset_id": asset, "anchor_id": anchor},
            "standard": {},
        },
    )
    conn.commit()


def test_supported_partial_and_unsupported(conn):
    _asset(
        conn,
        "A1",
        "测试路径",
        [
            {"anchor_id": "A1#s1.h", "kind": "section", "text": "消化性溃疡路径"},
            {"anchor_id": "A1#p1", "kind": "sentence", "text": "消化性溃疡患者禁用布洛芬"},
            {"anchor_id": "A1#p2", "kind": "sentence", "text": "这句话只提到胃镜"},
        ],
    )
    _triple(
        conn,
        {"id": "K27", "type": "Disease", "label": "消化性溃疡"},
        "contraindicated_for",
        {"id": "DRUG-IBU", "type": "Drug", "label": "布洛芬"},
        "A1",
        "A1#p1",
    )
    # 只有尾出现在句子里，头不在
    _triple(
        conn,
        {"id": "K29", "type": "Disease", "label": "胃炎"},
        "requires_exam",
        {"id": "EX-GASTRO", "type": "Exam", "label": "胃镜"},
        "A1",
        "A1#p2",
    )
    # 锚点不存在
    _triple(
        conn,
        {"id": "K21", "type": "Disease", "label": "胃食管反流病"},
        "belongs_to_dept",
        {"id": "DEP-GI", "type": "Department", "label": "消化内科"},
        "A1",
        "A1#missing",
    )
    result = audit.audit(Path(conn.execute("PRAGMA database_list").fetchone()["file"]))
    verdicts = {(i["head"], i["rel"]): i["verdict"] for i in result["items"]}
    # head/tail 都在句子里 -> supported；只有尾 -> partial；锚点不存在 -> unsupported
    assert verdicts[("消化性溃疡(K27)", "contraindicated_for")] == "supported"
    assert verdicts[("胃炎(K29)", "requires_exam")] == "partial"
    assert verdicts[("胃食管反流病(K21)", "belongs_to_dept")] == "unsupported"


def test_guide_derivation_marks_both_anchors(conn):
    _asset(
        conn,
        "G1",
        "test_guide",
        [
            {
                "anchor_id": "G1#p1.pre",
                "kind": "page",
                "text": "患者出现上腹隐痛、反酸烧心症状，建议及时就诊。",
            },
            {"anchor_id": "G1#p1.h1", "kind": "heading", "text": "第一章 消化内科就诊指南"},
        ],
    )
    _triple(
        conn,
        {"id": "SYM-HEART", "type": "Symptom", "label": "烧心"},
        "belongs_to_dept",
        {"id": "DEP-GI", "type": "Department", "label": "消化内科"},
        "G1",
        "G1#p1.pre",
    )
    result = audit.audit(Path(conn.execute("PRAGMA database_list").fetchone()["file"]))
    item = result["items"][0]
    assert item["verdict"] == "derived"
    roles = {a["role"]: a["anchor_id"] for a in item["derivation_anchors"]}
    assert roles == {"department": "G1#p1.h1", "symptom": "G1#p1.pre"}


def test_heading_does_not_supply_missing_exam(conn):
    _asset(
        conn,
        "A1",
        "消化性溃疡临床路径",
        [
            {"anchor_id": "A1#h", "kind": "heading", "text": "消化性溃疡临床路径"},
            {
                "anchor_id": "A1#p",
                "kind": "sentence",
                "text": "本段仅描述挂号流程，没有任何检查项目。",
            },
        ],
    )
    _triple(
        conn,
        {"id": "K27", "type": "Disease", "label": "消化性溃疡"},
        "requires_exam",
        {"id": "EX-GASTRO", "type": "Exam", "label": "胃镜"},
        "A1",
        "A1#p",
    )
    item = audit.audit(Path(conn.execute("PRAGMA database_list").fetchone()["file"]))["items"][0]
    assert item["verdict"] not in {"supported", "derived"}


def test_generic_hp_detection_does_not_prove_breath_test(conn):
    conn.execute(
        "INSERT INTO alias VALUES (?,?,?,?,?)",
        ("幽门螺杆菌检测", "EX-HP-BT", "local", "Exam", 0.85),
    )
    _asset(
        conn,
        "A1",
        "消化性溃疡路径",
        [{"anchor_id": "A1#p", "text": "消化性溃疡需做幽门螺杆菌检测"}],
    )
    _triple(
        conn,
        {"id": "K27", "type": "Disease", "label": "消化性溃疡"},
        "requires_exam",
        {"id": "EX-HP-BT", "type": "Exam", "label": "幽门螺杆菌呼气试验"},
        "A1",
        "A1#p",
    )
    item = audit.audit(Path(conn.execute("PRAGMA database_list").fetchone()["file"]))["items"][0]
    assert item["verdict"] not in {"supported", "derived"}


def test_wrong_section_cannot_pass_department_audit(conn):
    _asset(
        conn,
        "G1",
        "test_guide",
        [
            {"anchor_id": "G1#p1.h1", "kind": "heading", "text": "第一章 消化内科就诊指南"},
            {"anchor_id": "G1#p2.h1", "kind": "heading", "text": "第二章 泌尿外科就诊指南"},
            {"anchor_id": "G1#p2.pre", "kind": "page", "text": "患者出现上腹隐痛症状，建议就诊。"},
        ],
    )
    _triple(
        conn,
        {"id": "SYM-EPI", "type": "Symptom", "label": "上腹隐痛"},
        "belongs_to_dept",
        {"id": "DEP-GI", "type": "Department", "label": "消化内科"},
        "G1",
        "G1#p2.pre",
    )
    item = audit.audit(Path(conn.execute("PRAGMA database_list").fetchone()["file"]))["items"][0]
    assert item["verdict"] not in {"supported", "derived"}
