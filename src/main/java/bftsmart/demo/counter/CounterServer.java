/**
Copyright (c) 2007-2013 Alysson Bessani, Eduardo Alchieri, Paulo Sousa, and the authors indicated in the @author tags

Licensed under the Apache License, Version 2.0 (the "License");
you may not use this file except in compliance with the License.
You may obtain a copy of the License at

http://www.apache.org/licenses/LICENSE-2.0

Unless required by applicable law or agreed to in writing, software
distributed under the License is distributed on an "AS IS" BASIS,
WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
See the License for the specific language governing permissions and
limitations under the License.
*/
package bftsmart.demo.counter;

import bftsmart.tom.MessageContext;
import bftsmart.tom.ServiceReplica;
import bftsmart.tom.server.defaultservices.DefaultSingleRecoverable;
import bftsmart.tom.util.Storage;
import bftsmart.tom.core.messages.TOMMessage;
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.ObjectInput;
import java.io.ObjectInputStream;
import java.io.ObjectOutput;
import java.io.ObjectOutputStream;

/**
 * Example replica that implements a BFT replicated service (a counter).
 * If the increment > 0 the counter is incremented, otherwise, the counter
 * value is read.
 * 
 * @author alysson
 */

public final class CounterServer extends DefaultSingleRecoverable  {
    
    private int counter = 0;
    private int iterations = 0;
    
    private Storage proposeLatency = new Storage(50000);
    private Storage writeLatency = new Storage(50000);
    private Storage acceptLatency = new Storage(50000);
    private Storage consensusLatency = new Storage(50000);
    private Storage batchSize = new Storage(50000);

    public CounterServer(int id) {
    	new ServiceReplica(id, this, this);
    }
            
    @Override
    public byte[] appExecuteUnordered(byte[] command, MessageContext msgCtx) {         
        iterations++;
        System.out.println("(" + iterations + ") Counter current value: " + counter);
        try {
            ByteArrayOutputStream out = new ByteArrayOutputStream(4);
            new DataOutputStream(out).writeInt(counter);
            return out.toByteArray();
        } catch (IOException ex) {
            System.err.println("Invalid request received!");
            return new byte[0];
        }
    }
  
    @Override
    public byte[] appExecuteOrdered(byte[] command, MessageContext msgCtx) {
        iterations++;
        try {
            int increment = new DataInputStream(new ByteArrayInputStream(command)).readInt();
            counter += increment;
            
            System.out.println("(" + iterations + ") Counter was incremented. Current value = " + counter);
            
            if (msgCtx != null && msgCtx.getFirstInBatch() != null) {
                TOMMessage first = msgCtx.getFirstInBatch();
                if (first.writeSentTime > 0 && first.consensusStartTime > 0) {
                    proposeLatency.store(first.writeSentTime - first.consensusStartTime);
                }
                if (first.acceptSentTime > 0 && first.writeSentTime > 0) {
                    writeLatency.store(first.acceptSentTime - first.writeSentTime);
                }
                if (first.decisionTime > 0 && first.acceptSentTime > 0) {
                    acceptLatency.store(first.decisionTime - first.acceptSentTime);
                }
                if (first.decisionTime > 0 && first.consensusStartTime > 0) {
                    consensusLatency.store(first.decisionTime - first.consensusStartTime);
                }
                batchSize.store(1);

                if (iterations % 10 == 0 || iterations == 1) {
                    System.out.println("Propose latency = " + (proposeLatency.getCount() > 0 ? (proposeLatency.getAverage(false) / 1000.0) : 0.0) + " us");
                    System.out.println("Write latency = " + (writeLatency.getCount() > 0 ? (writeLatency.getAverage(false) / 1000.0) : 0.0) + " us");
                    System.out.println("Accept latency = " + (acceptLatency.getCount() > 0 ? (acceptLatency.getAverage(false) / 1000.0) : 0.0) + " us");
                    System.out.println("Consensus latency = " + (consensusLatency.getCount() > 0 ? (consensusLatency.getAverage(false) / 1000.0) : 0.0) + " us");
                    System.out.println("Batch average size = " + (batchSize.getCount() > 0 ? batchSize.getAverage(false) : 1.0) + " requests");
                }
            }

            ByteArrayOutputStream out = new ByteArrayOutputStream(4);
            new DataOutputStream(out).writeInt(counter);
            return out.toByteArray();
        } catch (IOException ex) {
            System.err.println("Invalid request received!");
            return new byte[0];
        }
    }

    public static void main(String[] args){
        if(args.length < 1) {
            System.out.println("Use: java CounterServer <processId>");
            System.exit(-1);
        }      
        new CounterServer(Integer.parseInt(args[0]));
    }

    
    @SuppressWarnings("unchecked")
    @Override
    public void installSnapshot(byte[] state) {
        try {
            ByteArrayInputStream bis = new ByteArrayInputStream(state);
            ObjectInput in = new ObjectInputStream(bis);
            counter = in.readInt();
            in.close();
            bis.close();
        } catch (IOException e) {
            System.err.println("[ERROR] Error deserializing state: "
                    + e.getMessage());
        }
    }

    @Override
    public byte[] getSnapshot() {
        try {
            ByteArrayOutputStream bos = new ByteArrayOutputStream();
            ObjectOutput out = new ObjectOutputStream(bos);
            out.writeInt(counter);
            out.flush();
            bos.flush();
            out.close();
            bos.close();
            return bos.toByteArray();
        } catch (IOException ioe) {
            System.err.println("[ERROR] Error serializing state: "
                    + ioe.getMessage());
            return "ERROR".getBytes();
        }
    }
}
