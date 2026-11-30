"""seed 的锚点选择：没有原文匹配时不能再拿第一个锚点兜底。

评审 #31 [P1] 的两个例子都源自 `pick_anchor()`：hint 找不到就 `return anchors[0]`，
把文档标题绑成关系依据。这里守住三件事：
1. 无匹配返回 None，不猜；
2. 冻结基线 v0.9 里 5 条历史兜底绑定有显式清单，基线仍可复现（17 条 / 同 hash）；
3. 同一入口产生的其他历史错绑有清单，供 v1.1 换源/废弃。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "mcp-server"))

import seed  # noqa: E402
import store  # noqa: E402


def test_pick_anchor_returns_none_without_match():
    anchors = [
        {"anchor_id": "A#s1.h", "kind": "section", "text": "标题"},
        {"anchor_id": "A#s2.p1.c1", "kind": "sentence", "text": "含烧心的句子"},
    ]
    assert seed.pick_anchor(anchors, "烧心")["anchor_id"] == "A#s2.p1.c1"
    assert seed.pick_anchor(anchors, "不存在的词") is None
    assert seed.pick_anchor(anchors, "") is None


def test_legacy_bindings_are_explicit_and_cover_the_five_fallbacks():
    assert len(seed.LEGACY_ANCHORS) == 5
    assert ("K21", "has_symptom", "SYM-HEART") in seed.LEGACY_ANCHORS
    assert ("K27", "aligned_to_standard", "ICD10-K27") in seed.LEGACY_ANCHORS
    # 同一兜底入口产生的其他错绑必须被审计到，不能只修两个例子
    assert len(seed.LEGACY_UNSUPPORTED) >= 9


def test_seed_still_reproduces_frozen_v09(tmp_path, monkeypatch, capsys):
    db = tmp_path / "seed.db"
    monkeypatch.setattr(store, "DB_PATH", db)
    monkeypatch.setattr(store, "DATA_DIR", tmp_path / "data")
    (tmp_path / "data").mkdir()
    monkeypatch.setenv("MEDPAL_DB", str(db))
    seed.main(reset=True)
    out = capsys.readouterr().out
    assert "seeded triples: 17" in out
    assert "8225d5db939b4052" in out, "冻结基线的 17 条 hash 必须不变"
    assert "legacy unsupported" in out
    conn = store.connect()
    n = conn.execute("SELECT COUNT(*) c FROM triple").fetchone()["c"]
    conn.close()
    assert n == 17