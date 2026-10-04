for IP in 10.10.1.1 10.10.1.2 10.10.1.3 10.10.1.4; do
  ssh -o StrictHostKeyChecking=no Marcon@$IP "sudo apt-get update && sudo apt-get install -y openjdk-17-jre-headless dos2unix tmux python3" < /dev/null &
done
wait
