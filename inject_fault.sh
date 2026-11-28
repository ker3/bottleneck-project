#!/bin/bash
# Break one link on purpose, to test that bottleneck.py detects and locates it.
#
#   sudo ./inject_fault.sh degrade [ns] [iface]   link runs slower than spec (10 Mbit)
#   sudo ./inject_fault.sh loss    [ns] [iface]   2% packet loss + 20 ms delay (netem)
#   sudo ./inject_fault.sh down    [ns] [iface]   link turned off
#   sudo ./inject_fault.sh repair  [ns] [iface]   undo any of the above in place (no rebuild)
#
# Default target: r1 r1-h3, the egress toward h3 (data for h1->h3 leaves here).
# Undo any fault with: sudo ./clear_fault.sh
set -e
FAULT=$1; NS=${2:-r1}; IF=${3:-r1-h3}

case "$FAULT" in
  degrade)
    # Real-world equivalent: a link that trained at a lower speed than expected.
    ip netns exec "$NS" tc qdisc change dev "$IF" root handle 1: tbf rate 10mbit burst 64kb latency 50ms
    ;;
  loss)
    # Real-world equivalent: a dirty or failing cable/optic dropping packets.
    # Delay is added because on a ~0.1 ms virtual link TCP recovers from loss
    # almost instantly; with realistic delay, loss visibly cuts throughput.
    # netem goes under the existing tbf (class 1:1) so the speed limit stays.
    ip netns exec "$NS" tc qdisc add dev "$IF" parent 1:1 handle 10: netem loss 2% delay 20ms
    ;;
  down)
    ip netns exec "$NS" ip link set "$IF" down
    ;;
  repair)
    # Restore the normal 100 Mbit limit (removes any netem underneath) and bring the link up.
    ip netns exec "$NS" tc qdisc del dev "$IF" root 2>/dev/null || true
    ip netns exec "$NS" tc qdisc add dev "$IF" root handle 1: tbf rate 100mbit burst 64kb latency 50ms
    ip netns exec "$NS" ip link set "$IF" up
    ;;
  *)
    echo "usage: $0 degrade|loss|down|repair [ns] [iface]"; exit 2
    ;;
esac
echo "Injected '$FAULT' on $NS/$IF"
