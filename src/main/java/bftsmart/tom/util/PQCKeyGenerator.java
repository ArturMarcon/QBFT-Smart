package bftsmart.tom.util;

import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.jcajce.spec.MLDSAParameterSpec;
import org.bouncycastle.jcajce.spec.SLHDSAParameterSpec;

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
            jcaAlgorithmName = "ML-DSA";
            spec = MLDSAParameterSpec.ml_dsa_44;
        } else if (algorithm.equalsIgnoreCase("ML-DSA-65") || algorithm.equalsIgnoreCase("ML-DSA")) {
            jcaAlgorithmName = "ML-DSA";
            spec = MLDSAParameterSpec.ml_dsa_65;
        } else if (algorithm.equalsIgnoreCase("ML-DSA-87")) {
            jcaAlgorithmName = "ML-DSA";
            spec = MLDSAParameterSpec.ml_dsa_87;
        } else if (algorithm.equalsIgnoreCase("SLH-DSA") || algorithm.equalsIgnoreCase("SPHINCS+")) {
            jcaAlgorithmName = "SLH-DSA";
            spec = SLHDSAParameterSpec.slh_dsa_sha2_128s;
        } else if (algorithm.equalsIgnoreCase("SPHINCS+-SHA-128f")) {
            jcaAlgorithmName = "SLH-DSA";
            spec = SLHDSAParameterSpec.slh_dsa_sha2_128f;
        } else {
            System.out.println("Unsupported algorithm: " + algorithm);
            System.exit(1);
        }

        // BC 1.87: ML-DSA and SLH-DSA (FIPS 204/205) are in the BC provider; Falcon is still in BCPQC
        KeyPairGenerator kpg = KeyPairGenerator.getInstance(jcaAlgorithmName, jcaAlgorithmName.equals("Falcon") ? "BCPQC" : "BC");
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
