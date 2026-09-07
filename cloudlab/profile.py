"""CloudLab profile for QBFT-Smart Post-Quantum Cryptography (PQC) scaling experiments.

This profile allocates:
- 16 replica nodes (node0 to node15) on private LAN (10.10.1.1 to 10.10.1.16)
- 1 dedicated client/orchestrator node (client) on private LAN (10.10.1.17)
- 10 Gbps private experiment network
- Ubuntu 22.04 LTS on all nodes
- Automated installation of OpenJDK 11, Python 3, and benchmarking tools

Instructions:
Wait for the experiment to start, then log in to the 'client' node via SSH.
"""

import geni.portal as portal
import geni.rspec.pg as pg

# Define parameters
pc = portal.context

pc.defineParameter(
    "nodeType",
    "Node Hardware Type",
    portal.ParameterType.NODETYPE,
    "",
    longDescription="Specific hardware type (e.g., 'c6525-100g' or 'xl170' at Utah, 'c220g5' at Wisconsin). Leave blank for default.",
)

pc.defineParameter(
    "numReplicas",
    "Number of Replica Nodes",
    portal.ParameterType.INTEGER,
    16,
    longDescription="Number of replica nodes to allocate (default 16 to support N=1, 4, 7, 10, 16).",
)

params = pc.bindParameters()
request = pc.makeRequestRSpec()

# Private experiment LAN (10 Gbps)
lan = request.LAN("experiment-lan")
lan.bandwidth = 10000000  # 10 Gbps

# Automated setup script on boot
SETUP_SCRIPT = """#!/bin/bash
export DEBIAN_FRONTEND=noninteractive
sudo apt-get update -y
sudo apt-get install -y openjdk-11-jdk-headless python3 python3-pip python3-matplotlib rsync htop iotop sysstat

# Configure SSH for intra-cluster communication
sudo sed -i 's/#StrictHostKeyChecking ask/StrictHostKeyChecking no/g' /etc/ssh/ssh_config
echo "StrictHostKeyChecking no" | sudo tee -a /etc/ssh/ssh_config > /dev/null
echo "UserKnownHostsFile /dev/null" | sudo tee -a /etc/ssh/ssh_config > /dev/null

# Set up local directory
mkdir -p /opt/qbft-smart
sudo chown -R $USER:$USER /opt/qbft-smart
"""

# Allocate replica nodes
for i in range(params.numReplicas):
    name = "node" + str(i)
    node = request.RawPC(name)
    if params.nodeType != "":
        node.hardware_type = params.nodeType
    node.disk_image = "urn:publicid:IDN+emulab.net+image+emulab-ops:UBUNTU22-64-STD"

    # Add LAN interface with static IP: 10.10.1.(i+1)
    iface = node.addInterface("if0")
    iface.component_id = "eth1"
    iface.addAddress(pg.IPv4Address("10.10.1." + str(i + 1), "255.255.255.0"))
    lan.addInterface(iface)

    node.addService(pg.Execute(shell="bash", command=SETUP_SCRIPT))

# Allocate dedicated client / orchestrator node
client = request.RawPC("client")
if params.nodeType != "":
    client.hardware_type = params.nodeType
client.disk_image = "urn:publicid:IDN+emulab.net+image+emulab-ops:UBUNTU22-64-STD"

# Add LAN interface: 10.10.1.17
client_iface = client.addInterface("if0")
client_iface.component_id = "eth1"
client_iface.addAddress(pg.IPv4Address("10.10.1.17", "255.255.255.0"))
lan.addInterface(client_iface)

client.addService(pg.Execute(shell="bash", command=SETUP_SCRIPT))

pc.printRequestRSpec(request)
