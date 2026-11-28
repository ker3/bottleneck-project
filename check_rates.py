"""
This script checks the speed limits from tc  against expected values
"""

import subprocess

expected = [("h1", "h1-eth0", "100Mbit"),
("h2", "h2-eth0","100Mbit"),
("h3","h3-eth0","100Mbit"),
("r1","r1-h1","100Mbit"),
("r1","r1-h3","100Mbit"),
("r1","r1-h2","100Mbit")
]

for row in expected:
    namespace, interface, rate = row
    output = subprocess.run(["ip" , "netns", "exec", namespace, "tc", "qdisc", "show","dev",interface],
                            capture_output=True, text=True).stdout
    found = False
    for line in output.splitlines():
        words = line.split()
        for i, word in enumerate(words):
            if word == "rate":
                found = True
                actual = words[i+1]
                if actual == rate:
                    print ("PASS", namespace, interface, actual)
                else:
                    print("FAIL", namespace, interface, "expected",rate, "got", actual)
    if not found:
        print("FAIL", namespace, interface, "not found!")
