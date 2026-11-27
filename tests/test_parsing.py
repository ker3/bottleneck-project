"""Unit tests for parsing tc and iperf3 output. Samples are real output captured from the lab."""
import json
import pytest

from lab.system import parse_tbf_rate_mbit, parse_extra_qdiscs, parse_drops
from lab.measure import parse_iperf

TBF_20MBIT = [{"kind": "tbf", "handle": "1:", "root": True, "refcnt": 3,
               "options": {"rate": 2500000, "burst": 65536, "lat": 50000},
               "bytes": 9000000, "packets": 6000, "drops": 64}]
WITH_NETEM = TBF_20MBIT + [{"kind": "netem", "handle": "10:", "parent": "1:1", "drops": 120}]


def test_tbf_rate_is_bytes_per_second():
    assert parse_tbf_rate_mbit(TBF_20MBIT) == pytest.approx(20)

def test_no_tbf_means_no_rate():
    assert parse_tbf_rate_mbit([{"kind": "noqueue", "root": True}]) is None

def test_netem_is_flagged_as_extra():
    assert parse_extra_qdiscs(TBF_20MBIT) == []
    assert parse_extra_qdiscs(WITH_NETEM) == ["netem"]

def test_drops_sum_over_all_qdiscs():
    assert parse_drops(WITH_NETEM) == 184

def test_iperf_success():
    out = json.dumps({"end": {"sum_received": {"bits_per_second": 19.1e6}}})
    assert parse_iperf(out) == (pytest.approx(19.1), None)

def test_iperf_error_counts_as_zero():
    out = json.dumps({"error": "unable to connect to server"})
    assert parse_iperf(out) == (0.0, "unable to connect to server")

def test_iperf_garbage():
    assert parse_iperf("")[0] == 0.0
