#!/bin/bash
# CloudLab Fast Bootstrap Script for QBFT-Smart
# Run this script directly on the client node (e.g., node0 or node17)

echo "============================================="
echo " QBFT-Smart CloudLab Bootstrap Environment   "
echo "============================================="

# 1. Update package list and install dependencies on this node
echo "[1/4] Installing dependencies (Java 17, Tmux, Python3)..."
sudo apt-get update
sudo apt-get install -y openjdk-17-jdk openjdk-17-jre python3 tmux tree

# 2. Setup SSH Keypair for passwordless interconnect
echo "[2/4] Setting up passwordless SSH across nodes..."
if [ ! -f ~/.ssh/id_rsa ]; then
    echo "Generating new RSA keypair..."
    ssh-keygen -t rsa -b 4096 -N "" -f ~/.ssh/id_rsa
fi

# In CloudLab, ~/.ssh/authorized_keys is shared via NFS to all nodes.
# We append our public key to authorized_keys so any node can SSH into any other node without password.
if ! grep -q "$(cat ~/.ssh/id_rsa.pub)" ~/.ssh/authorized_keys; then
    cat ~/.ssh/id_rsa.pub >> ~/.ssh/authorized_keys
    echo "Public key added to shared authorized_keys!"
else
    echo "Public key already in authorized_keys."
fi

# Disable Strict Host Key Checking for the experimental subnet to prevent (yes/no) hang during orchestrator execution
echo "Disabling StrictHostKeyChecking for 10.10.1.*..."
if [ ! -f ~/.ssh/config ]; then
    touch ~/.ssh/config
    chmod 600 ~/.ssh/config
fi
if ! grep -q "Host 10.10.1.\*" ~/.ssh/config; then
    cat <<EOF >> ~/.ssh/config

Host 10.10.1.*
    StrictHostKeyChecking no
    UserKnownHostsFile /dev/null
    LogLevel ERROR
EOF
fi

# 3. Correct the username in nodes.json automatically
echo "[3/5] Auto-configuring cloudlab/nodes.json username..."
USER_NAME=$(whoami)
sed -i "s/\"ssh_user\": \".*\"/\"ssh_user\": \"$USER_NAME\"/" cloudlab/nodes.json
echo "Configured ssh_user as: $USER_NAME"

# 4. Install dependencies on all replicas
echo "[4/5] Installing Java 17 on all replicas (this may take a minute)..."
# Extract IPs from nodes.json using grep and awk
REPLICA_IPS=$(grep -E '"10\.10\.' cloudlab/nodes.json | tr -d '", ')
for IP in $REPLICA_IPS; do
    echo "  -> Installing on $IP..."
    ssh -o StrictHostKeyChecking=no -o ConnectTimeout=5 $IP "sudo apt-get update >/dev/null 2>&1 && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openjdk-17-jre-headless >/dev/null 2>&1" &
done
wait
echo "All replicas provisioned with Java!"

# 5. Compile the project
echo "[5/5] Compiling QBFT-Smart and generating distribution..."
chmod +x gradlew
./gradlew installDist

echo "============================================="
echo " SETUP COMPLETE! "
echo "============================================="
echo "You can now run the orchestrator:"
echo "python3 cloudlab/orchestrator.py --check-nodes"
echo "python3 cloudlab/orchestrator.py --sync-code"
echo "python3 cloudlab/orchestrator.py"
echo "============================================="
