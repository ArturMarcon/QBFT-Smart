#!/bin/bash
for IP in 10.10.1.1 10.10.1.2 10.10.1.3 10.10.1.4 10.10.1.5 10.10.1.6 10.10.1.7 10.10.1.8 10.10.1.17; do
  echo "Installing on $IP..."
  ssh -o StrictHostKeyChecking=no $IP "sudo apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openjdk-17-jre-headless dos2unix tmux python3" < /dev/null &
done
wait
echo "All nodes synced!"
