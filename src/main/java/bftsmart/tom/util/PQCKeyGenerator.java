/**
Copyright (c) 2026 Artur Zanette Marcon

Part of QBFT-Smart, a fork of BFT-SMaRt with post-quantum signatures.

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
package bftsmart.tom.util;

import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.DilithiumParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.SPHINCSPlusParameterSpec;

import java.io.File;
import java.io.FileOutputStream;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Security;
import java.security.spec.AlgorithmParameterSpec;

public class PQCKeyGenerator {

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.out.println("Usage: java bftsmart.tom.util.PQCKeyGenerator <algorithm> <num_keys>");
            System.out.println("Algorithms: Falcon-512, ML-DSA-65, SLH-DSA");
            System.exit(1);
        }

        String algorithm = args[0];
        int numKeys = Integer.parseInt(args[1]);

        if (Security.getProvider("BC") == null) Security.addProvider(new BouncyCastleProvider());
        if (Security.getProvider("BCPQC") == null) Security.addProvider(new BouncyCastlePQCProvider());

        String jcaAlgorithmName = "";
        AlgorithmParameterSpec spec = null;

        if (algorithm.equalsIgnoreCase("Falcon-512") || algorithm.equalsIgnoreCase("Falcon")) {
            jcaAlgorithmName = "Falcon";
            spec = FalconParameterSpec.falcon_512;
        } else if (algorithm.equalsIgnoreCase("Falcon-1024")) {
            jcaAlgorithmName = "Falcon";
            spec = FalconParameterSpec.falcon_1024;
        } else if (algorithm.equalsIgnoreCase("ML-DSA-44")) {
            jcaAlgorithmName = "Dilithium";
            spec = DilithiumParameterSpec.dilithium2;
        } else if (algorithm.equalsIgnoreCase("ML-DSA-65") || algorithm.equalsIgnoreCase("ML-DSA")) {
            jcaAlgorithmName = "Dilithium";
            spec = DilithiumParameterSpec.dilithium3;
        } else if (algorithm.equalsIgnoreCase("ML-DSA-87")) {
            jcaAlgorithmName = "Dilithium";
            spec = DilithiumParameterSpec.dilithium5;
        } else if (algorithm.equalsIgnoreCase("SLH-DSA") || algorithm.equalsIgnoreCase("SPHINCS+")) {
            jcaAlgorithmName = "SPHINCSPlus";
            spec = SPHINCSPlusParameterSpec.sha2_128s;
        } else if (algorithm.equalsIgnoreCase("SPHINCS+-SHA-128f")) {
            jcaAlgorithmName = "SPHINCSPlus";
            spec = SPHINCSPlusParameterSpec.sha2_128f;
        } else {
            System.out.println("Unsupported algorithm: " + algorithm);
            System.exit(1);
        }

        KeyPairGenerator kpg = KeyPairGenerator.getInstance(jcaAlgorithmName, "BCPQC");
        if (spec != null) {
            kpg.initialize(spec, null);
        }

        String dirPath = "config" + System.getProperty("file.separator") + "keysPQC" + System.getProperty("file.separator") + algorithm;
        File dir = new File(dirPath);
        if (!dir.exists()) {
            dir.mkdirs();
        }

        for (int i = 0; i < numKeys; i++) {
            KeyPair kp = kpg.generateKeyPair();

            byte[] pubBytes = kp.getPublic().getEncoded(); // X509EncodedKeySpec
            byte[] privBytes = kp.getPrivate().getEncoded(); // PKCS8EncodedKeySpec

            try (FileOutputStream fosPub = new FileOutputStream(new File(dir, "public_key_" + i));
                 FileOutputStream fosPriv = new FileOutputStream(new File(dir, "private_key_" + i))) {
                fosPub.write(pubBytes);
                fosPriv.write(privBytes);
            }
            System.out.println("Generated keys for ID " + i + " using " + algorithm);
        }
    }
}
