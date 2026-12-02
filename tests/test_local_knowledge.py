"""T1 可替换本地检索补全：来源、隔离、更新和空结果回归。"""

import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))
from local_knowledge import search, tokens  # noqa: E402


@pytest.fixture
def db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.execute("CREATE TABLE asset (asset_id,title,anchors_json,source_json)")

    def add(aid, text, kind="sentence"):
        conn.execute(
            "INSERT INTO asset VALUES (?,?,?,?)",
            (
                aid,
                "合成样例",
                json.dumps([{"anchor_id": aid + "#p1", "text": text, "kind": kind}]),
                json.dumps({"type": "synthetic"}),
            ),
        )

    add("A", "消化性溃疡患者需要做幽门螺杆菌呼气试验")
    add("B", "高血压患者需要血压监测")
    add("M", "幽门螺杆菌呼气试验", "mapping")
    yield conn
    conn.close()


def test_returns_original_anchor_and_source_without_mapping(db):
    result = search(db, "幽门螺杆菌呼气试验")
    assert result["ok"] and result["results"][0]["asset_id"] == "A"
    assert result["results"][0]["anchor_id"] == "A#p1"
    assert result["results"][0]["source"]["type"] == "synthetic"
    assert result["indexed_passages"] == 2
    assert all(r["asset_id"] != "M" for r in result["results"])


def test_unmatched_is_empty_not_a_fabricated_hit(db):
    assert search(db, "火星交通")["results"] == []


def test_index_reads_updates_and_does_not_mutate_source(db):
    before = db.total_changes
    assert search(db, "血压")["results"][0]["asset_id"] == "B"
    assert db.total_changes == before
    db.execute("DELETE FROM asset WHERE asset_id='B'")
    assert search(db, "血压")["results"] == []


@pytest.mark.parametrize("limit", [0, 21, -1, True, "5"])
def test_bad_limit(db, limit):
    assert search(db, "溃疡", limit)["reason"] == "invalid_top_k"


def test_empty_query(db):
    assert search(db, " ")["reason"] == "empty_query"


def test_fts_operators_are_not_executed(db):
    assert search(db, '" OR * NOT')["ok"]
    assert "螺杆" in tokens("幽门螺杆菌")
