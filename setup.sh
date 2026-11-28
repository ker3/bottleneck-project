#!/bin/bash
# Builds the bottleneck lab on one Linux host.
#
#  h1 10.0.1.10 ──100 Mbit──┐
#                           r1 ──100 Mbit── h3 10.0.2.10
#  h2 10.0.1.20 ──100 Mbit──┘
#
#  All links are equal, as in the interview question (1G there, scaled 1:10
#  here because a laptop can't shape virtual links reliably at 1G).
#  Two links lead into r1 but only one leads out to h3, so h1 and h2
#  sending to h3 at the same time must share that one link (fan-in).
#
#  h1, h2 and r1's bridge share 10.0.1.0/24. r1 routes to 10.0.2.0/24.
#  Each box is a network namespace: its own interfaces, IPs and routes.
#  Must match topology.json (the spec). `bottleneck.py check` verifies that.
#
# Run: sudo ./setup.sh
set -e
"$(dirname "$0")/teardown.sh" >/dev/null   # start clean, so setup can be rerun safely

# Create a cable (veth pair) between two namespaces and bring both ends up.
# A veth link only carries traffic when BOTH ends are up, like a real cable.
# Usage: cable <ns_a> <if_a> <ns_b> <if_b>
cable() {
  ip link add "$2" type veth peer name "$4"
  ip link set "$2" netns "$1"
  ip link set "$4" netns "$3"
  ip netns exec "$1" ip link set "$2" up
  ip netns exec "$3" ip link set "$4" up
}

# Cap how fast an interface can SEND. tc shapes egress only, so each link
# is shaped on both ends. "handle 1:" is where a fault (netem) can attach.
# Usage: shape <ns> <if> <rate>
shape() {
  ip netns exec "$1" tc qdisc add dev "$2" root handle 1: tbf rate "$3" burst 64kb latency 50ms
}

# --- 1. Namespaces: one isolated network stack per "machine" ---
for ns in h1 h2 h3 r1; do
  ip netns add "$ns"
  ip netns exec "$ns" ip link set lo up
done

# --- 2. Cables ---
cable h1 h1-eth0 r1 r1-h1
cable h2 h2-eth0 r1 r1-h2
cable h3 h3-eth0 r1 r1-h3

# --- 3. Switch: a bridge inside r1 joins h1 and h2 (layer 2, same subnet) ---
ip netns exec r1 ip link add br0 type bridge
ip netns exec r1 ip link set r1-h1 master br0
ip netns exec r1 ip link set r1-h2 master br0
ip netns exec r1 ip link set br0 up

# --- 4. IP addresses ---
ip netns exec h1 ip addr add 10.0.1.10/24 dev h1-eth0
ip netns exec h2 ip addr add 10.0.1.20/24 dev h2-eth0
ip netns exec r1 ip addr add 10.0.1.1/24 dev br0      # gateway for subnet 1
ip netns exec r1 ip addr add 10.0.2.1/24 dev r1-h3    # gateway for subnet 2
ip netns exec h3 ip addr add 10.0.2.10/24 dev h3-eth0

# --- 5. Default routes: "not on my subnet? send it to r1" ---
ip netns exec h1 ip route add default via 10.0.1.1
ip netns exec h2 ip route add default via 10.0.1.1
ip netns exec h3 ip route add default via 10.0.2.1

# --- 6. Router: let r1 forward packets between subnets (layer 3) ---
ip netns exec r1 sysctl -qw net.ipv4.ip_forward=1

# --- 7. Link speeds, both ends of every cable ---
RATE=100mbit
shape h1 h1-eth0 $RATE; shape r1 r1-h1 $RATE
shape h2 h2-eth0 $RATE; shape r1 r1-h2 $RATE
shape h3 h3-eth0 $RATE; shape r1 r1-h3 $RATE

echo "Lab is up."
