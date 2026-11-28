"""Unit tests for the graph model and prediction. No root, no network needed.

Two kinds of tests:
  - LAB tests use topology.json (all links equal, like the interview).
  - MODEL tests use a small made-up network with different speeds, so the
    prediction logic is tested even if the lab is reconfigured.

Run: python3 -m pytest -q
"""
import pathlib
import pytest

from lab.topology import Topology, predict, parse_flow

SPEC = pathlib.Path(__file__).parent.parent / "topology.json"


@pytest.fixture
def lab():
    return Topology.load(SPEC)


@pytest.fixture
def mixed():
    """Same shape as the lab, but with different speeds: 100 / 50 / 20."""
    return Topology({
        "nodes": {"h1": {}, "h2": {}, "h3": {}, "r1": {}},
        "links": [
            {"a": "h1", "a_if": "h1-eth0", "b": "r1", "b_if": "r1-h1", "rate_mbit": 100},
            {"a": "h2", "a_if": "h2-eth0", "b": "r1", "b_if": "r1-h2", "rate_mbit": 50},
            {"a": "r1", "a_if": "r1-h3", "b": "h3", "b_if": "h3-eth0", "rate_mbit": 20},
        ],
    })


# --- Path finding (BFS) ---

def test_path_across_router(lab):
    assert lab.path("h1", "h3") == ["h1", "r1", "h3"]

def test_path_same_subnet(lab):
    assert lab.path("h1", "h2") == ["h1", "r1", "h2"]

def test_path_to_self(lab):
    assert lab.path("h1", "h1") == ["h1"]

def test_unknown_node_raises(lab):
    with pytest.raises(ValueError):
        lab.path("h1", "h9")

def test_no_path_returns_none():
    t = Topology({"nodes": {"a": {}, "b": {}}, "links": []})
    assert t.path("a", "b") is None


# --- LAB: all links equal ---

def test_lab_links_are_all_equal(lab):
    assert {l.rate_mbit for l in lab.links} == {100}

@pytest.mark.parametrize("src,dst", [("h1", "h3"), ("h3", "h1"), ("h1", "h2"), ("h2", "h3")])
def test_lab_single_flow_gets_full_rate_and_no_single_bottleneck(lab, src, dst):
    # Decision: when all links on the path are equal, naming one of them would be
    # arbitrary and misleading, so the tool reports no single bottleneck.
    [p] = predict(lab, [(src, dst)])
    assert p.rate_mbit == pytest.approx(100)
    assert p.bottleneck is None

def test_lab_fan_in_halves_the_link_into_h3(lab):
    # The interview question: two senders, one link into the receiver.
    a, b = predict(lab, [("h1", "h3"), ("h2", "h3")])
    assert a.rate_mbit == pytest.approx(50) and b.rate_mbit == pytest.approx(50)
    assert a.bottleneck == b.bottleneck == "r1->h3"
    assert a.shared_by == 2

def test_lab_two_flows_from_one_sender_share_its_link(lab):
    # h1 -> h3 and h1 -> h2 both leave through h1's own link.
    a, b = predict(lab, [("h1", "h3"), ("h1", "h2")])
    assert a.rate_mbit == pytest.approx(50) and b.rate_mbit == pytest.approx(50)
    assert a.bottleneck == b.bottleneck == "h1->r1"

def test_lab_opposite_directions_do_not_share(lab):
    # Full duplex: h1 -> h3 and h3 -> h1 use different directions of each link.
    a, b = predict(lab, [("h1", "h3"), ("h3", "h1")])
    assert a.rate_mbit == pytest.approx(100) and b.rate_mbit == pytest.approx(100)
    assert a.bottleneck is None and b.bottleneck is None


# --- MODEL: different speeds ---

@pytest.mark.parametrize("src,dst,rate,link", [
    ("h1", "h3", 20, "r1->h3"),
    ("h3", "h1", 20, "h3->r1"),   # direction shown: traffic goes h3 -> r1
    ("h1", "h2", 50, "r1->h2"),
    ("h2", "h3", 20, "r1->h3"),
])
def test_model_single_flow_is_slowest_link(mixed, src, dst, rate, link):
    [p] = predict(mixed, [(src, dst)])
    assert p.rate_mbit == pytest.approx(rate)
    assert p.bottleneck == link
    assert p.shared_by == 1

def test_model_fan_in_splits_shared_link(mixed):
    a, b = predict(mixed, [("h1", "h3"), ("h2", "h3")])
    assert a.rate_mbit == pytest.approx(10) and b.rate_mbit == pytest.approx(10)

def test_model_shared_link_with_spare_capacity(mixed):
    # Both leave through h1's 100 Mbit link, but 20 + 50 < 100: no slowdown.
    to_h3, to_h2 = predict(mixed, [("h1", "h3"), ("h1", "h2")])
    assert to_h3.rate_mbit == pytest.approx(20)
    assert to_h2.rate_mbit == pytest.approx(50)

def test_model_max_min_gives_leftover_to_unconstrained_flow():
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
    assert x.rate_mbit == pytest.approx(10) and x.bottleneck == "x->s"
    assert y.rate_mbit == pytest.approx(90) and y.bottleneck == "s->d"


# --- Path display: switch hop vs router hop ---

def test_same_subnet_path_goes_through_switch_only(lab):
    assert lab.describe_path(lab.path("h1", "h2")) == "h1 -> r1 (switch) -> h2"

def test_other_subnet_path_goes_through_router(lab):
    assert lab.describe_path(lab.path("h1", "h3")) == "h1 -> r1 (router) -> h3"
    assert lab.describe_path(lab.path("h3", "h2")) == "h3 -> r1 (router) -> h2"


# --- Spec consistency and input parsing ---

def test_every_link_endpoint_is_a_known_node(lab):
    for link in lab.links:
        assert link.a in lab.nodes and link.b in lab.nodes

def test_parse_flow():
    assert parse_flow("h1:h3") == ("h1", "h3")
    for bad in ["h1", "h1:", ":h3", ""]:
        with pytest.raises(ValueError):
            parse_flow(bad)
