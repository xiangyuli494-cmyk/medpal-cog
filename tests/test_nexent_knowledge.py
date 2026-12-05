import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "mcp-server"))
from nexent_knowledge import normalize, search  # noqa: E402


def test_preserves_native_provenance_and_content():
    rows = normalize(
        {
            "results": [
                {"asset_id": "AST-A", "anchor_id": "AST-A#s1", "content": "真实段落", "score": 0.8}
            ]
        }
    )
    assert rows[0]["text"] == "真实段落"
    assert rows[0]["anchor_id"] == "AST-A#s1"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"results": None},
        {"results": [{}]},
        {"results": [{"asset_id": "A", "anchor_id": "B#x", "content": "x"}]},
    ],
)
def test_invalid_or_cross_asset_results_fail(payload):
    with pytest.raises(ValueError):
        normalize(payload)


def test_no_hits_remains_empty():
    assert normalize({"results": []}) == []


def test_config_and_input_are_checked_before_network():
    assert search("", "", "", "x", 5)["reason"] == "native_kb_not_configured"
    assert search("", "", "", "", 5)["reason"] == "empty_query"
    assert search("", "", "", "x", 99)["reason"] == "invalid_top_k"
