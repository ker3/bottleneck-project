"""PASS/FAIL decisions. Pure functions, unit-tested in tests/test_verdict.py.

Rule (decided after a false alarm in the fan-in scenario):
  - A flow with its own bottleneck is judged on its own:
    measured / predicted >= tolerance.
  - Flows that share a bottleneck are judged TOGETHER, by whether the shared
    link is full: sum of their measurements (per run, then median) / link
    capacity >= tolerance. TCP does not split a shared link evenly, so judging
    each flow's share on its own reports faults that don't exist.
  - An uneven split on a healthy shared link is reported as information
    ("uneven share"), not as a fault.
"""
import statistics

UNEVEN = 0.25   # a share more than 25% away from its fair share is called uneven


def judge(preds: list, results: list, tolerance: float) -> dict:
    """preds: Prediction objects; results: dicts with 'median' and 'runs' (same order).

    Returns {"flows": [...], "shared": [...]} where each flow entry has
    ok, ratio, basis ('flow' or 'shared link'), uneven; each shared entry
    describes one shared bottleneck and its total.
    """
    groups = {}
    for i, p in enumerate(preds):
        if p.bottleneck and p.shared_by > 1:
            groups.setdefault(p.bottleneck, []).append(i)

    shared = []
    link_ok = {}
    for name, members in groups.items():
        capacity = preds[members[0]].capacity_mbit
        n_runs = min(len(results[i]["runs"]) for i in members)
        totals = [sum(results[i]["runs"][r] for i in members) for r in range(n_runs)]
        total = statistics.median(totals)
        ratio = total / capacity
        link_ok[name] = ratio >= tolerance
        shared.append({"link": name, "flows": len(members), "capacity_mbit": capacity,
                       "total_mbit": round(total, 2), "ratio": round(ratio, 3),
                       "ok": link_ok[name]})

    flows = []
    for p, m in zip(preds, results):
        ratio = m["median"] / p.rate_mbit if p.rate_mbit else 0.0
        if p.bottleneck in link_ok:
            ok = link_ok[p.bottleneck]
            basis = "shared link"
            uneven = abs(ratio - 1) > UNEVEN
        else:
            ok = ratio >= tolerance
            basis = "flow"
            uneven = False
        flows.append({"ok": ok, "ratio": round(ratio, 3), "basis": basis, "uneven": uneven})
    return {"flows": flows, "shared": shared}
