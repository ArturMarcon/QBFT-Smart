package bftsmart.tom.util;

import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.DilithiumParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.SPHINCSPlusParameterSpec;

import java.security.*;
import java.security.spec.AlgorithmParameterSpec;
import java.security.spec.ECGenParameterSpec;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * Microbenchmark rigoroso de Assinatura vs Verificação de CPU pura
 * com warm-up JIT e medição em microssegundos (us).
 */
public class CryptoCpuBenchmark {

    static {
        if (Security.getProvider("BC") == null) Security.addProvider(new BouncyCastleProvider());
        if (Security.getProvider("BCPQC") == null) Security.addProvider(new BouncyCastlePQCProvider());
    }

    private static class Scheme {
        String name;
        KeyPair keyPair;
        String sigAlgorithm;
        String provider;
        int warmup = 2000;
        int iterations = 10000;

        Scheme(String name, KeyPair kp, String sigAlg, String prov) {
            this.name = name;
            this.keyPair = kp;
            this.sigAlgorithm = sigAlg;
            this.provider = prov;
        }

        Scheme(String name, KeyPair kp, String sigAlg, String prov, int warmup, int iterations) {
            this(name, kp, sigAlg, prov);
            this.warmup = warmup;
            this.iterations = iterations;
        }
    }

    public static void main(String[] args) throws Exception {
        int warmup = 2000;
        int iterations = 10000;
        int payloadSize = 250; // tamanho médio de payload de requisição / digest

        byte[] payload = new byte[payloadSize];
        for (int i = 0; i < payload.length; i++) payload[i] = (byte) (i % 127);
        // Signed in the warm-up and sign loops; nextMessage() changes it before every signature.
        byte[] msg = payload.clone();

        System.out.println("=========================================================================================");
        System.out.println("  PQC vs Classical Cryptography: CPU Benchmark (Sign vs Verify)");
        System.out.println("  Iterations: " + iterations + " (Warmup: " + warmup + ") | Payload: " + payloadSize + " bytes");
        System.out.println("  Sign: a different message per signature (ML-DSA signs deterministically in BC)");
        System.out.println("  Hardware: " + System.getProperty("os.arch") + " | Cores: " + Runtime.getRuntime().availableProcessors());
        System.out.println("  JVM: " + System.getProperty("java.version") + " (" + System.getProperty("java.vendor") + ")");
        System.out.println("=========================================================================================");

        Map<String, Scheme> schemes = new LinkedHashMap<>();

        // 1. RSA-2048
        KeyPairGenerator rsaKpg = KeyPairGenerator.getInstance("RSA");
        rsaKpg.initialize(2048);
        schemes.put("RSA-2048", new Scheme("RSA-2048", rsaKpg.genKeyPair(), "SHA256withRSA", "SunRsaSign"));

        // 2a. ECDSA SunEC (secp256r1)
        KeyPairGenerator ecKpg = KeyPairGenerator.getInstance("EC");
        ecKpg.initialize(new ECGenParameterSpec("secp256r1"));
        schemes.put("ECDSA-P256", new Scheme("ECDSA-P256", ecKpg.genKeyPair(), "SHA256withECDSA", "SunEC"));

        // 2b. ECDSA BC (secp256k1 - BFT-SMaRt default)
        KeyPairGenerator ecBcKpg = KeyPairGenerator.getInstance("EC", "BC");
        ecBcKpg.initialize(new ECGenParameterSpec("secp256k1"));
        schemes.put("ECDSA-BC", new Scheme("ECDSA-BC", ecBcKpg.genKeyPair(), "SHA256withECDSA", "BC"));

        // 3. Falcon-512
        KeyPairGenerator falcon512Kpg = KeyPairGenerator.getInstance("Falcon", "BCPQC");
        falcon512Kpg.initialize(FalconParameterSpec.falcon_512);
        schemes.put("Falcon-512", new Scheme("Falcon-512", falcon512Kpg.genKeyPair(), "Falcon", "BCPQC"));

        // 4. Falcon-1024
        KeyPairGenerator falcon1024Kpg = KeyPairGenerator.getInstance("Falcon", "BCPQC");
        falcon1024Kpg.initialize(FalconParameterSpec.falcon_1024);
        schemes.put("Falcon-1024", new Scheme("Falcon-1024", falcon1024Kpg.genKeyPair(), "Falcon", "BCPQC"));

        // 5. ML-DSA-44 (Dilithium2)
        KeyPairGenerator d2Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d2Kpg.initialize(DilithiumParameterSpec.dilithium2);
        schemes.put("ML-DSA-44", new Scheme("ML-DSA-44", d2Kpg.genKeyPair(), "Dilithium", "BCPQC"));

        // 6. ML-DSA-65 (Dilithium3)
        KeyPairGenerator d3Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d3Kpg.initialize(DilithiumParameterSpec.dilithium3);
        schemes.put("ML-DSA-65", new Scheme("ML-DSA-65", d3Kpg.genKeyPair(), "Dilithium", "BCPQC"));

        // 7. ML-DSA-87 (Dilithium5)
        KeyPairGenerator d5Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d5Kpg.initialize(DilithiumParameterSpec.dilithium5);
        schemes.put("ML-DSA-87", new Scheme("ML-DSA-87", d5Kpg.genKeyPair(), "Dilithium", "BCPQC"));

        // 8. SLH-DSA-128s (SPHINCS+ small)
        KeyPairGenerator slhsKpg = KeyPairGenerator.getInstance("SPHINCSPlus", "BCPQC");
        slhsKpg.initialize(SPHINCSPlusParameterSpec.sha2_128s);
        schemes.put("SLH-DSA-128s", new Scheme("SLH-DSA-128s", slhsKpg.genKeyPair(), "SPHINCSPlus", "BCPQC", 50, 200));

        // 9. SLH-DSA-128f (SPHINCS+ fast)
        KeyPairGenerator slhfKpg = KeyPairGenerator.getInstance("SPHINCSPlus", "BCPQC");
        slhfKpg.initialize(SPHINCSPlusParameterSpec.sha2_128f);
        schemes.put("SLH-DSA-128f", new Scheme("SLH-DSA-128f", slhfKpg.genKeyPair(), "SPHINCSPlus", "BCPQC", 100, 500));

        System.out.printf("%-12s | %-12s | %-12s | %-10s | %-10s | %-12s | %-12s\n",
                "Algorithm", "Pubkey(B)", "SigSize(B)", "Sign(us)", "Verify(us)", "Signs/sec", "Verifs/sec");
        System.out.println("-----------------------------------------------------------------------------------------");

        for (Scheme s : schemes.values()) {
            Signature signer = s.provider != null ? Signature.getInstance(s.sigAlgorithm, s.provider) : Signature.getInstance(s.sigAlgorithm);
            Signature verifier = s.provider != null ? Signature.getInstance(s.sigAlgorithm, s.provider) : Signature.getInstance(s.sigAlgorithm);

            signer.initSign(s.keyPair.getPrivate());
            signer.update(payload);
            byte[] sampleSig = signer.sign();

            verifier.initVerify(s.keyPair.getPublic());
            verifier.update(payload);
            if (!verifier.verify(sampleSig)) {
                throw new IllegalStateException("Verification test failed for " + s.name);
            }

            int pubKeyLen = s.keyPair.getPublic().getEncoded().length;
            int sigLen = sampleSig.length;

            // Warmup JIT
            for (int i = 0; i < s.warmup; i++) {
                nextMessage(msg, i);
                signer.initSign(s.keyPair.getPrivate());
                signer.update(msg);
                byte[] sig = signer.sign();

                verifier.initVerify(s.keyPair.getPublic());
                verifier.update(msg);
                verifier.verify(sig);
            }

            // Benchmark Sign. Every iteration signs a different message. ML-DSA (Dilithium) signs
            // deterministically here, and its cost depends on the number of rejection-sampling
            // rounds, which is fixed for a given key and message: signing one fixed message would
            // time a single random draw of that number, not the average cost.
            byte[] lastSig = null;
            long startSign = System.nanoTime();
            for (int i = 0; i < s.iterations; i++) {
                nextMessage(msg, s.warmup + i);
                signer.initSign(s.keyPair.getPrivate());
                signer.update(msg);
                lastSig = signer.sign();
            }
            long endSign = System.nanoTime();
            verifier.initVerify(s.keyPair.getPublic());
            verifier.update(msg);
            if (!verifier.verify(lastSig)) {
                throw new IllegalStateException("Signature over a varied message failed for " + s.name);
            }
            double avgSignUs = (double) (endSign - startSign) / (s.iterations * 1000.0);
            double signOpsPerSec = 1000000.0 / avgSignUs;

            // Benchmark Verify
            long startVerify = System.nanoTime();
            for (int i = 0; i < s.iterations; i++) {
                verifier.initVerify(s.keyPair.getPublic());
                verifier.update(payload);
                verifier.verify(sampleSig);
            }
            long endVerify = System.nanoTime();
            double avgVerifyUs = (double) (endVerify - startVerify) / (s.iterations * 1000.0);
            double verifyOpsPerSec = 1000000.0 / avgVerifyUs;

            System.out.printf("%-12s | %-12d | %-12d | %10.1f | %10.1f | %12.0f | %12.0f\n",
                    s.name, pubKeyLen, sigLen, avgSignUs, avgVerifyUs, signOpsPerSec, verifyOpsPerSec);
        }
        System.out.println("=========================================================================================");
    }

    /** Writes the counter into the first 8 bytes of msg, so that consecutive signatures cover different messages. */
    private static void nextMessage(byte[] msg, long counter) {
        for (int b = 0; b < 8; b++) {
            msg[b] = (byte) (counter >>> (8 * b));
        }
    }
}
