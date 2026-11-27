"""The network as a graph, path finding, and bottleneck prediction.

Pure Python, no root needed. Everything here is unit-tested in tests/.
"""
import json
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Link:
    a: str
    a_if: str
    b: str
    b_if: str
    rate_mbit: float

    @property
    def name(self) -> str:
        return f"{self.a}-{self.b}"

    def egress_if(self, from_node: str) -> str:
        """Interface a packet leaves through when crossing this link from `from_node`.
        tc shapes egress, so this is where queues and drops build up."""
        return self.a_if if from_node == self.a else self.b_if


@dataclass(frozen=True)
class Hop:
    """One directed step of a path: from_node -> to_node over `link`."""
    link: Link
    from_node: str
    to_node: str

    @property
    def key(self) -> tuple:
        # Links are full duplex: each direction has its own capacity, so
        # flows are counted per (link, direction), not per link.
        return (self.link.name, self.from_node)


@dataclass
class Prediction:
    src: str
    dst: str
    path: list
    rate_mbit: float
    bottleneck: str      # name of the link that limits this flow
    shared_by: int       # how many flows cross that link in the same direction


class Topology:
    def __init__(self, data: dict):
        self.nodes = data["nodes"]
        self.links = [Link(**l) for l in data["links"]]
        # Adjacency list: node -> [(neighbor, link)]. Built once, O(E).
        self.adj = {n: [] for n in self.nodes}
        for link in self.links:
            self.adj[link.a].append((link.b, link))
            self.adj[link.b].append((link.a, link))

    @classmethod
    def load(cls, path: str) -> "Topology":
        with open(path) as f:
            return cls(json.load(f))

    def ip(self, node: str) -> str:
        return self.nodes[node]["ip"]

    def path(self, src: str, dst: str):
        """Breadth-first search: the path with the fewest hops, or None.

        Visits each node and each link at most once: O(V + E).
        deque.popleft() is O(1); list.pop(0) would be O(n) per call.
        """
        for n in (src, dst):
            if n not in self.nodes:
                raise ValueError(f"unknown node: {n}")
        came_from = {src: None}
        queue = deque([src])
        while queue:
            node = queue.popleft()
            if node == dst:
                path = []
                while node is not None:          # walk back to the source
                    path.append(node)
                    node = came_from[node]
                return path[::-1]
            for neighbor, _ in self.adj[node]:
                if neighbor not in came_from:
                    came_from[neighbor] = node
                    queue.append(neighbor)
        return None

    def hops(self, path: list) -> list:
        """Turn a node path into the directed hops between consecutive nodes."""
        result = []
        for u, v in zip(path, path[1:]):
            link = next(l for nb, l in self.adj[u] if nb == v)
            result.append(Hop(link, u, v))
        return result


def predict(topo: Topology, flows: list) -> list:
    """Predict each flow's throughput when all flows run at the same time.

    Model: max-min fair sharing ("progressive filling").
      1. Raise every active flow's rate by the same amount until some
         (link, direction) is full.
      2. Flows crossing a full link are frozen: that link is their bottleneck.
      3. Repeat with the remaining flows, which may still speed up elsewhere.
    With a single flow this is simply the slowest link on its path.
    Cost: at most one round per link, each round O(F * H) for F flows of H hops.
    """
    paths, hops = [], []
    for src, dst in flows:
        p = topo.path(src, dst)
        if p is None:
            raise ValueError(f"no path from {src} to {dst}")
        paths.append(p)
        hops.append(topo.hops(p))

    capacity = {h.key: h.link.rate_mbit for hs in hops for h in hs}
    users = {k: [i for i, hs in enumerate(hops) if any(h.key == k for h in hs)]
             for k in capacity}
    remaining = dict(capacity)
    rate = [0.0] * len(flows)
    bottleneck = [None] * len(flows)
    active = set(range(len(flows)))

    while active:
        load = {k: sum(1 for i in users[k] if i in active) for k in capacity}
        step = min(remaining[k] / n for k, n in load.items() if n)
        for i in active:
            rate[i] += step
        for k, n in load.items():
            remaining[k] -= step * n
        full = {k for k, n in load.items() if n and remaining[k] <= 1e-9}
        for i in list(active):
            for h in hops[i]:
                if h.key in full:
                    bottleneck[i] = h
                    active.discard(i)
                    break

    return [
        Prediction(src, dst, paths[i], round(rate[i], 3), bottleneck[i].link.name,
                   len(users[bottleneck[i].key]))
        for i, (src, dst) in enumerate(flows)
    ]


def parse_flow(text: str) -> tuple:
    """'h1:h3' -> ('h1', 'h3')."""
    src, sep, dst = text.partition(":")
    if not sep or not src or not dst:
        raise ValueError(f"flow must look like SRC:DST, got {text!r}")
    return src, dst
