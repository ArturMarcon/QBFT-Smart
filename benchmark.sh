#!/bin/bash
ALGOS=("ECDSA" "RSA" "Falcon-512" "ML-DSA-65" "SLH-DSA")

# Start loop
for ALGO in "${ALGOS[@]}"; do
    echo "======================================"
    echo "Running benchmark for $ALGO"
    echo "======================================"

    # Set the crypto profile
    sed -i "s/system.communication.cryptoProfile = .*/system.communication.cryptoProfile = $ALGO/" config/system.config
    
    # Build
    ./gradlew installDist -q
    
    # Go to distribution directory
    cd build/install/QBFT-Smart

    # Start servers
    ./smartrun.sh bftsmart.demo.counter.CounterServer 0 > /dev/null 2>&1 &
    PID0=$!
    ./smartrun.sh bftsmart.demo.counter.CounterServer 1 > /dev/null 2>&1 &
    PID1=$!
    ./smartrun.sh bftsmart.demo.counter.CounterServer 2 > /dev/null 2>&1 &
    PID2=$!
    ./smartrun.sh bftsmart.demo.counter.CounterServer 3 > /dev/null 2>&1 &
    PID3=$!

    # Wait for servers to initialize
    sleep 5

    # Run client and measure time
    echo "Executing client..."
    # We use /usr/bin/time to get standard formatting
    /usr/bin/time -f "%e" ./smartrun.sh bftsmart.demo.counter.CounterClient 1001 1 5 > ../../../bench_${ALGO}.log 2>&1

    # Kill servers
    kill -9 $PID0 $PID1 $PID2 $PID3
    wait $PID0 $PID1 $PID2 $PID3 2>/dev/null
    
    cd ../../../
    echo "Finished $ALGO"
    sleep 2
done
