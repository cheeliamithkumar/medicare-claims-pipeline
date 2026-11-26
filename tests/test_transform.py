# tests for merging split (segment 1 + 2) claims
import polars as pl

from pipeline.transform import merge_segments


def test_segments_are_merged_into_one_claim():
    raw = pl.DataFrame({
        "DESYNPUF_ID": ["P1", "P1", "P2"],
        "CLM_ID": ["C1", "C1", "C2"],
        "SEGMENT": [2, 1, 1],
        "CLM_FROM_DT": [None, "20090220", "20080101"],
        "CLM_PMT_AMT": [300.0, 2800.0, 60.0],
    })
    out = merge_segments(raw).sort("CLM_ID")
    assert out.height == 2
    c1 = out.row(0, named=True)
    assert c1["CLM_FROM_DT"] == "20090220"   # dates come from segment 1
    assert c1["CLM_PMT_AMT"] == 3100.0       # payments added up
    assert c1["segments"] == 2
    assert c1["duplicate_rows"] == 0


def test_exact_duplicate_row_is_flagged():
    raw = pl.DataFrame({
        "DESYNPUF_ID": ["P1", "P1"],
        "CLM_ID": ["C1", "C1"],
        "SEGMENT": [1, 1],
        "CLM_FROM_DT": ["20090220", "20090220"],
        "CLM_PMT_AMT": [100.0, 100.0],
    })
    assert merge_segments(raw).row(0, named=True)["duplicate_rows"] == 1
