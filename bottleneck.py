#!/usr/bin/env python3
"""  
  python3 bottleneck.py predict --flow h1:h3                 # no root needed
  sudo python3 bottleneck.py check                           # live network vs spec
  sudo python3 bottleneck.py run --flow h1:h3 --flow h2:h3   # predict + measure + compare

A flow is SRC:DST. There is no default: a bottleneck only exists for a
given pair of endpoints (and whatever other traffic shares their path).
Exit code: 0 if every flow passes, 1 if any fails (usable in CI or scripts).
"""
import argparse
import json
import sys
import time

from lab.topology import Topology, predict, parse_flow

# A healthy TCP flow through a tbf limit measures ~95% of the configured rate:
# the cap counts packet headers, iperf3 counts only payload, and TCP needs a
# moment to ramp up. 0.85 leaves room for noise while catching real faults.
TOLERANCE = 0.85


def print_prediction(topo, p):
    print(f"Flow {p.src} -> {p.dst}   path: {topo.describe_path(p.path)}")
    if p.bottleneck is None:
        where = "none (all links on the path are equal)"
    else:
        shared = f", shared by {p.shared_by} flows" if p.shared_by > 1 else ""
        where = f"{p.bottleneck}{shared}"
    print(f"  predicted {p.rate_mbit:6.1f} Mbit   bottleneck: {where}")


def cmd_predict(topo, args):
    for p in predict(topo, args.flows):
        print_prediction(topo, p)
    return 0


def cmd_check(topo, args):
    from lab.system import drift_check
    issues = drift_check(topo)
    if not issues:
        print("OK: live network matches topology.json")
        return 0
    print(f"DRIFT: {len(issues)} issue(s)")
    for i in issues:
        print(f"  {i.link:8} {i.where:14} {i.problem}")
    return 1


def cmd_run(topo, args):
    from lab import system
    from lab.measure import measure
    from lab.verdict import judge

    preds = predict(topo, args.flows)
    drift = system.drift_check(topo)
    before = system.drop_counters(topo)
    results = measure(topo, args.flows, args.duration, args.repeat)
    after = system.drop_counters(topo)
    drops = {k: after[k] - before[k] for k in after}

    verdict = judge(preds, results, args.tolerance)
    report, failed = [], False
    for p, m, v in zip(preds, results, verdict["flows"]):
        ratio, ok = v["ratio"], v["ok"]
        failed |= not ok
        print_prediction(topo, p)
        runs = ", ".join(f"{x:.1f}" for x in m["runs"])
        print(f"  measured  {m['median']:6.1f} Mbit   (median of {runs})")
        if v["basis"] == "shared link":
            note = "  uneven share (TCP does not split evenly; not a fault)" if v["uneven"] else ""
            print(f"  ratio     {ratio:6.2f}        judged with the shared link: "
                  f"{'PASS' if ok else 'FAIL'}{note}")
        else:
            print(f"  ratio     {ratio:6.2f}        {'PASS' if ok else 'FAIL'}")
        for e in m["errors"]:
            print(f"  iperf3 error: {e}")

        path_links = {h.link.name for h in topo.hops(p.path)}
        # Where packets of this flow queue up: the egress interface of each hop.
        egress = [(h.from_node, h.link.egress_if(h.from_node)) for h in topo.hops(p.path)]
        suspects = [i for i in drift if i.link in path_links]
        if not ok:
            print("  suspects:")
            if suspects:
                for i in suspects:
                    print(f"    {i.link:8} {i.where:14} {i.problem}")
            else:
                print("    no config/state drift on the path (look outside the spec: CPU, host load)")
            print("  drops during test, per egress interface on the path"
                  " (some drops at the predicted bottleneck are normal for TCP):")
            for ns, iface in egress:
                print(f"    {ns}/{iface:10} {drops[(ns, iface)]}")
        print()
        report.append({
            "src": p.src, "dst": p.dst, "path": p.path,
            "predicted_mbit": p.rate_mbit, "bottleneck": p.bottleneck, "shared_by": p.shared_by,
            "measured_mbit": round(m["median"], 2), "runs_mbit": [round(x, 2) for x in m["runs"]],
            "ratio": ratio, "result": "PASS" if ok else "FAIL",
            "judged_by": v["basis"], "uneven_share": v["uneven"],
            "errors": m["errors"],
            "suspects": [vars(i) for i in suspects],
            "egress_drops": {f"{ns}/{iface}": drops[(ns, iface)] for ns, iface in egress},
        })

    for g in verdict["shared"]:
        print(f"Shared bottleneck {g['link']}: {g['flows']} flows, total {g['total_mbit']:.1f} "
              f"of {g['capacity_mbit']:g} Mbit (ratio {g['ratio']:.2f}) "
              f"{'PASS: link is full' if g['ok'] else 'FAIL: link carries less than it should'}")
    if drift and not failed:
        print(f"Note: {len(drift)} drift issue(s) elsewhere in the network; run `check`.")
    print("RESULT:", "FAIL" if failed else "PASS")

    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump({"label": args.label, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                       "duration_s": args.duration, "repeat": args.repeat,
                       "tolerance": args.tolerance, "flows": report,
                       "shared_links": verdict["shared"]}, f, indent=2)
    return 1 if failed else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--topology", default="topology.json")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_flows(p):
        p.add_argument("--flow", dest="flows", action="append", required=True,
                       type=parse_flow, metavar="SRC:DST",
                       help="repeat for flows that run at the same time")

    add_flows(sub.add_parser("predict", help="predict throughput from the spec only"))
    sub.add_parser("check", help="compare the live network with the spec")
    r = sub.add_parser("run", help="predict, measure with iperf3, compare")
    add_flows(r)
    r.add_argument("--duration", type=int, default=10,
                   help="seconds per iperf3 run (shorter runs make shared links look unfair)")
    r.add_argument("--repeat", type=int, default=3, help="runs per measurement (median is used)")
    r.add_argument("--tolerance", type=float, default=TOLERANCE)
    r.add_argument("--json-out", help="save results as JSON")
    r.add_argument("--label", default="", help="scenario name stored in the JSON")

    args = ap.parse_args(argv)
    topo = Topology.load(args.topology)
    try:
        return {"predict": cmd_predict, "check": cmd_check, "run": cmd_run}[args.cmd](topo, args)
    except ValueError as e:      # bad node name, no path, ...
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
