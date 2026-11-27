"""Reads the live lab from Linux: link states, tc rates, drop counters.

Needs root, because it runs commands inside the namespaces.
Parsing is split from the commands so it can be unit-tested without root.
"""
import json
import subprocess
from dataclasses import dataclass

RATE_TOLERANCE = 0.01   # live rate may differ from the spec by 1% before we call it drift


def run(cmd: list) -> str:
    return subprocess.run(cmd, capture_output=True, text=True, check=True).stdout


def in_ns(ns: str, cmd: list) -> list:
    return ["ip", "netns", "exec", ns] + cmd


# --- Parsing (pure functions, tested in tests/test_system_parsing.py) ---

def parse_tbf_rate_mbit(qdiscs: list):
    """tc's JSON reports tbf rate in BYTES per second; convert to Mbit/s."""
    for q in qdiscs:
        if q.get("kind") == "tbf" and q.get("root"):
            return q["options"]["rate"] * 8 / 1e6
    return None

def parse_extra_qdiscs(qdiscs: list) -> list:
    """Anything besides our tbf (e.g. a netem fault) is unexpected."""
    return [q["kind"] for q in qdiscs if q.get("kind") not in ("tbf", "noqueue")]

def parse_drops(qdiscs: list) -> int:
    return sum(q.get("drops", 0) for q in qdiscs)


# --- Live readers ---

def qdiscs(ns: str, iface: str) -> list:
    return json.loads(run(in_ns(ns, ["tc", "-s", "-j", "qdisc", "show", "dev", iface])) or "[]")

def link_state(ns: str, iface: str) -> str:
    """'UP', 'DOWN' (turned off), or 'LOWERLAYERDOWN' (other end of the cable is off)."""
    info = json.loads(run(in_ns(ns, ["ip", "-j", "link", "show", "dev", iface])))
    return info[0]["operstate"]

def ends(topo):
    """Every (namespace, interface) pair in the spec: both ends of every link."""
    for link in topo.links:
        yield link, link.a, link.a_if
        yield link, link.b, link.b_if

def drop_counters(topo) -> dict:
    return {(ns, iface): parse_drops(qdiscs(ns, iface)) for _, ns, iface in ends(topo)}


# --- Drift check: does the live network still match the spec? ---

@dataclass
class Issue:
    link: str
    where: str      # "ns/iface"
    problem: str

def drift_check(topo) -> list:
    issues = []
    for link, ns, iface in ends(topo):
        where = f"{ns}/{iface}"
        try:
            state = link_state(ns, iface)
            qs = qdiscs(ns, iface)
        except subprocess.CalledProcessError:
            issues.append(Issue(link.name, where, "interface or namespace missing (is the lab up?)"))
            continue
        if state != "UP":
            issues.append(Issue(link.name, where, f"link state {state}"))
        rate = parse_tbf_rate_mbit(qs)
        if rate is None:
            issues.append(Issue(link.name, where, "no rate limit (tbf) found"))
        elif abs(rate - link.rate_mbit) > RATE_TOLERANCE * link.rate_mbit:
            issues.append(Issue(link.name, where,
                                f"rate {rate:g} Mbit, spec says {link.rate_mbit:g}"))
        for kind in parse_extra_qdiscs(qs):
            issues.append(Issue(link.name, where, f"unexpected qdisc '{kind}' (fault injected?)"))
    return issues
