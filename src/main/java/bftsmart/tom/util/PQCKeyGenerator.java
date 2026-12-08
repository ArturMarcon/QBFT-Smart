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

import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;

import java.io.File;
import java.io.IOException;
import java.nio.file.Files;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Security;
import java.util.ArrayList;
import java.util.List;

/**
 * Generates post-quantum key pairs into <config dir>/keysPQC/<profile>/, in the
 * format read by PQCKeyLoader. Existing keys with the same id are overwritten.
 */
public class PQCKeyGenerator {

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.out.println("Usage: PQCKeyGenerator <profile> <ids> [config dir]");
            System.out.println("  <ids>: comma-separated ids and ranges, e.g. 0-3,1001");
            System.out.println("  Profiles: " + PQCProfile.names());
            System.exit(1);
        }

        PQCProfile profile = PQCProfile.fromName(args[0]);
        List<Integer> ids = parseIds(args[1]);
        String configHome = args.length > 2 ? args[2] : "config";

        if (Security.getProvider(PQCProfile.PROVIDER) == null) {
            Security.addProvider(new BouncyCastlePQCProvider());
        }

        KeyPairGenerator kpg = KeyPairGenerator.getInstance(profile.getAlgorithm(), PQCProfile.PROVIDER);
        kpg.initialize(profile.getParameterSpec(), new SecureRandom());

        File dir = new File(configHome + File.separator + "keysPQC" + File.separator + profile.getName());
        if (!dir.isDirectory() && !dir.mkdirs()) {
            throw new IOException("Could not create " + dir);
        }

        for (int id : ids) {
            KeyPair kp = kpg.generateKeyPair();
            Files.write(new File(dir, "public_key_" + id).toPath(), kp.getPublic().getEncoded()); // X.509
            Files.write(new File(dir, "private_key_" + id).toPath(), kp.getPrivate().getEncoded()); // PKCS#8
            System.out.println("Generated " + profile.getName() + " key pair for id " + id + " in " + dir);
        }
    }

    // "0-3,1001" -> [0, 1, 2, 3, 1001]
    private static List<Integer> parseIds(String spec) {
        List<Integer> ids = new ArrayList<>();
        for (String part : spec.split(",")) {
            String[] range = part.trim().split("-");
            int first = Integer.parseInt(range[0]);
            int last = range.length > 1 ? Integer.parseInt(range[1]) : first;
            if (range.length > 2 || last < first) {
                throw new IllegalArgumentException("Invalid id range: " + part);
            }
            for (int id = first; id <= last; id++) {
                ids.add(id);
            }
        }
        return ids;
    }
}
