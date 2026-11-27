"""Measures real throughput with iperf3, running all flows at the same time."""
import json
import statistics
import subprocess
import time

BASE_PORT = 5201


def parse_iperf(stdout: str):
    """Return (Mbit/s received, error message or None) from iperf3 -J output."""
    try:
        data = json.loads(stdout)
    except json.JSONDecodeError:
        return 0.0, "no JSON from iperf3"
    if "error" in data:
        return 0.0, data["error"]
    return data["end"]["sum_received"]["bits_per_second"] / 1e6, None


def measure_once(topo, flows: list, duration: int) -> list:
    """One concurrent run. Each flow gets its own server port in the destination."""
    servers, clients = [], []
    try:
        for i, (_, dst) in enumerate(flows):
            servers.append(subprocess.Popen(
                ["ip", "netns", "exec", dst, "iperf3", "-s", "-1", "-p", str(BASE_PORT + i)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        time.sleep(0.5)  # give the servers time to start listening
        for i, (src, dst) in enumerate(flows):
            clients.append(subprocess.Popen(
                ["ip", "netns", "exec", src, "iperf3", "-J", "-c", topo.ip(dst),
                 "-p", str(BASE_PORT + i), "-t", str(duration), "--connect-timeout", "3000"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
        results = []
        for c in clients:
            try:
                out, _ = c.communicate(timeout=duration + 15)
            except subprocess.TimeoutExpired:
                c.kill()
                out = ""
            results.append(parse_iperf(out))
        return results
    finally:
        for p in servers + clients:
            if p.poll() is None:
                p.kill()


def measure(topo, flows: list, duration: int = 5, repeat: int = 3) -> list:
    """Run `repeat` times; report each flow's median, plus every run, plus errors."""
    runs = [measure_once(topo, flows, duration) for _ in range(repeat)]
    out = []
    for i in range(len(flows)):
        values = [r[i][0] for r in runs]
        errors = sorted({r[i][1] for r in runs if r[i][1]})
        out.append({"median": statistics.median(values), "runs": values, "errors": errors})
    return out
