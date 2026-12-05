import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verified_pdf_parser", ROOT / "mcp-server/parsers.py")
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
PDF = ROOT / "data/samples/pdf/pdf_09_cross_page_table.pdf"


def test_verified_transcription_and_stable_anchors():
    parsed = module.PdfParser().parse(PDF)
    assert "error" not in parsed.metadata
    anchors = {a["anchor_id"].split("#")[1]: a["text"] for a in parsed.anchors}
    assert len(anchors) == 15
    assert anchors["p2.t1.r1"] == "2026-11-01 | WBC | 5.6 | 4-10"
    assert anchors["p1.t1.r2"] == "2026-01-01 | WBC | 5.8 | 4-10"
    assert sum(" | WBC | " in text for text in anchors.values()) == 12
    block_rows = [b.text for b in parsed.blocks if b.kind == "table_row"]
    anchor_rows = [a["text"] for a in parsed.anchors if a["kind"] == "table_row"]
    assert block_rows == anchor_rows


def test_changed_source_emits_no_partial_anchors(tmp_path):
    source = tmp_path / PDF.name
    source.write_bytes(PDF.read_bytes() + b"\n% changed source\n")
    parsed = module.PdfParser().parse(source)
    assert parsed.metadata["error"]
    assert parsed.anchors == []
    assert parsed.blocks == []


def test_unregistered_pdf_keeps_existing_behavior():
    parsed = module.PdfParser().parse(ROOT / "data/samples/pdf/pdf_02_table.pdf")
    assert "error" not in parsed.metadata
    assert parsed.anchors


def test_changed_extracted_row_fails_closed(monkeypatch):
    rows = module._verified_pdf_rows(PDF)
    rows["p2.t1.r1"]["before"] = "unexpected original"
    rows["p2.t1.r1"]["after"] = "unexpected replacement"
    monkeypatch.setattr(module, "_verified_pdf_rows", lambda path: rows)
    parsed = module.PdfParser().parse(PDF)
    assert "verified_pdf_row_changed" in parsed.metadata["error"]
    assert parsed.anchors == []


def test_missing_reviewed_row_fails_closed(monkeypatch):
    rows = module._verified_pdf_rows(PDF)
    rows["p3.t1.r1"] = {"before": "missing", "after": "missing"}
    monkeypatch.setattr(module, "_verified_pdf_rows", lambda path: rows)
    parsed = module.PdfParser().parse(PDF)
    assert "verified_pdf_rows_missing" in parsed.metadata["error"]
    assert parsed.anchors == []
