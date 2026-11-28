"""
This script checks the IP addresses from the Linux addr table against expected values
"""

import subprocess

expected = [("h1", "h1-eth0", "10.0.1.10"),
("h2", "h2-eth0","10.0.1.20"),
("h3","h3-eth0","10.0.2.10"),
("r1","br0","10.0.1.1"),
("r1","r1-h3","10.0.2.1")
]

for row in expected:
    namespace, interface, ip = row
    output = subprocess.run(["ip", "netns", "exec", namespace, "ip", "-br", "addr"],
                            capture_output=True, text=True).stdout
    found = False 
    for line in output.splitlines():
        words = line.split()
        if words[0].startswith(interface):
            found = True
            actual = words[2].split("/")[0]
            if actual == ip:
                print ("PASS", namespace, interface, actual)
            else:
                print("FAIL", namespace, interface, "expected", ip, "got", actual) 
    if not found:
        print("FAIL", namespace, interface, "not found!")

