"""Unit tests for the graph model and prediction. No root, no network needed.

Run: python3 -m pytest -q
"""
import pathlib
import pytest

from lab.topology import Topology, predict, parse_flow

SPEC = pathlib.Path(__file__).parent.parent / "topology.json"


@pytest.fixture
def topo():
    return Topology.load(SPEC)


# --- Path finding (BFS) ---

def test_path_across_router(topo):
    assert topo.path("h1", "h3") == ["h1", "r1", "h3"]

def test_path_same_subnet(topo):
    assert topo.path("h1", "h2") == ["h1", "r1", "h2"]

def test_path_to_self(topo):
    assert topo.path("h1", "h1") == ["h1"]

def test_unknown_node_raises(topo):
    with pytest.raises(ValueError):
        topo.path("h1", "h9")

def test_no_path_returns_none():
    t = Topology({"nodes": {"a": {}, "b": {}}, "links": []})
    assert t.path("a", "b") is None


# --- Single flow: the bottleneck is the slowest link on the path ---

@pytest.mark.parametrize("src,dst,rate,link", [
    ("h1", "h3", 20, "r1-h3"),
    ("h3", "h1", 20, "r1-h3"),
    ("h1", "h2", 50, "h2-r1"),
    ("h2", "h3", 20, "r1-h3"),
])
def test_single_flow(topo, src, dst, rate, link):
    [p] = predict(topo, [(src, dst)])
    assert p.rate_mbit == pytest.approx(rate)
    assert p.bottleneck == link
    assert p.shared_by == 1


# --- Several flows at once ---

def test_fan_in_splits_shared_link(topo):
    # h1 and h2 both send to h3: they share r1->h3 (20 Mbit), 10 each.
    a, b = predict(topo, [("h1", "h3"), ("h2", "h3")])
    assert a.rate_mbit == pytest.approx(10) and b.rate_mbit == pytest.approx(10)
    assert a.bottleneck == b.bottleneck == "r1-h3"
    assert a.shared_by == 2

def test_shared_link_with_spare_capacity(topo):
    # Both flows leave through h1's 100 Mbit link, but 20 + 50 < 100,
    # so neither slows the other down.
    to_h3, to_h2 = predict(topo, [("h1", "h3"), ("h1", "h2")])
    assert to_h3.rate_mbit == pytest.approx(20)
    assert to_h2.rate_mbit == pytest.approx(50)

def test_opposite_directions_do_not_share(topo):
    # Full duplex: h1->h3 and h3->h1 use different directions of r1-h3.
    a, b = predict(topo, [("h1", "h3"), ("h3", "h1")])
    assert a.rate_mbit == pytest.approx(20) and b.rate_mbit == pytest.approx(20)

def test_max_min_gives_leftover_to_unconstrained_flow():
    # x is limited to 10 by its own link, so y gets the rest of the shared 100.
    t = Topology({
        "nodes": {"x": {}, "y": {}, "s": {}, "d": {}},
        "links": [
            {"a": "x", "a_if": "x0", "b": "s", "b_if": "s0", "rate_mbit": 10},
            {"a": "y", "a_if": "y0", "b": "s", "b_if": "s1", "rate_mbit": 100},
            {"a": "s", "a_if": "s2", "b": "d", "b_if": "d0", "rate_mbit": 100},
        ],
    })
    x, y = predict(t, [("x", "d"), ("y", "d")])
    assert x.rate_mbit == pytest.approx(10) and x.bottleneck == "x-s"
    assert y.rate_mbit == pytest.approx(90) and y.bottleneck == "s-d"


# --- Spec consistency and input parsing ---

def test_every_link_endpoint_is_a_known_node(topo):
    for link in topo.links:
        assert link.a in topo.nodes and link.b in topo.nodes

def test_parse_flow():
    assert parse_flow("h1:h3") == ("h1", "h3")
    for bad in ["h1", "h1:", ":h3", ""]:
        with pytest.raises(ValueError):
            parse_flow(bad)
