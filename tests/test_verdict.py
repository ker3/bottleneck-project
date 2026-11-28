"""Unit tests for PASS/FAIL decisions, using real measurements from the lab.

Run: python3 -m pytest -q
"""
import pathlib
import pytest

from lab.topology import Topology, predict
from lab.verdict import judge

SPEC = pathlib.Path(__file__).parent.parent / "topology.json"
TOL = 0.85


@pytest.fixture
def lab():
    return Topology.load(SPEC)


def m(*runs):
    runs = list(runs)
    return {"runs": runs, "median": sorted(runs)[len(runs) // 2]}


def test_fan_in_uneven_split_is_not_a_fault(lab):
    # Real result from the fan-in scenario: the link into h3 was full every run
    # (totals 95.4, 95.2, 95.1) but h1 and h2 split it unevenly.
    preds = predict(lab, [("h1", "h3"), ("h2", "h3")])
    v = judge(preds, [m(59.8, 24.6, 17.5), m(35.6, 70.6, 77.6)], TOL)
    assert all(f["ok"] for f in v["flows"])
    assert all(f["basis"] == "shared link" for f in v["flows"])
    assert v["flows"][0]["uneven"] and v["flows"][1]["uneven"]
    [g] = v["shared"]
    assert g["link"] == "r1->h3" and g["ok"] and g["total_mbit"] == pytest.approx(95.2)

def test_fan_in_even_split_is_not_flagged_uneven(lab):
    preds = predict(lab, [("h1", "h3"), ("h2", "h3")])
    v = judge(preds, [m(47.8, 47.6, 47.7), m(47.5, 47.7, 47.6)], TOL)
    assert all(f["ok"] and not f["uneven"] for f in v["flows"])

def test_shared_link_carrying_too_little_fails(lab):
    # Both flows share r1->h3, but together they only get 40 of 100: a real fault.
    preds = predict(lab, [("h1", "h3"), ("h2", "h3")])
    v = judge(preds, [m(20, 20, 20), m(20, 20, 20)], TOL)
    assert not any(f["ok"] for f in v["flows"])
    assert not v["shared"][0]["ok"]

def test_single_flow_judged_on_its_own(lab):
    [p] = predict(lab, [("h1", "h3")])
    assert judge([p], [m(95.3, 95.6, 95.4)], TOL)["flows"][0]["ok"]          # healthy
    assert not judge([p], [m(9.6, 9.6, 9.6)], TOL)["flows"][0]["ok"]         # degraded link
    assert judge([p], [m(95.4)], TOL)["flows"][0]["basis"] == "flow"
