package bftsmart.tom.util;

import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.DilithiumParameterSpec;

import java.security.*;
import java.security.spec.ECGenParameterSpec;
import java.util.*;
import java.util.concurrent.*;

/**
 * Testes Avançados para TCC / Banca (Prof. Dotti):
 * 
 * TESTE 1: Escalabilidade Multithread (Speedup com 1, 2, 4 e 8 threads de verificação)
 * TESTE 2: Custo de Verificação em Lote (Batching Verification de 10, 50, 100, 500 requisições)
 */
public class MultiThreadAndBatchCryptoBenchmark {

    static {
        if (Security.getProvider("BC") == null) Security.addProvider(new BouncyCastleProvider());
        if (Security.getProvider("BCPQC") == null) Security.addProvider(new BouncyCastlePQCProvider());
    }

    private static final int BASE_PAYLOAD = 250;
    private static final int WARMUP_OPS = 1000;
    private static final int OPS_PER_BENCHMARK = 10000;

    static class Scheme {
        String name;
        KeyPair keyPair;
        String sigAlgorithm;
        String provider;
        byte[] sampleSignature;

        Scheme(String name, KeyPair kp, String sigAlg, String prov) {
            this.name = name;
            this.keyPair = kp;
            this.sigAlgorithm = sigAlg;
            this.provider = prov;
        }

        void prepare(byte[] data) throws Exception {
            Signature signer = provider != null ? Signature.getInstance(sigAlgorithm, provider) : Signature.getInstance(sigAlgorithm);
            signer.initSign(keyPair.getPrivate());
            signer.update(data);
            this.sampleSignature = signer.sign();
        }

        Signature createVerifier() throws Exception {
            Signature verifier = provider != null ? Signature.getInstance(sigAlgorithm, provider) : Signature.getInstance(sigAlgorithm);
            verifier.initVerify(keyPair.getPublic());
            return verifier;
        }
    }

    public static void main(String[] args) throws Exception {
        byte[] payload = new byte[BASE_PAYLOAD];
        for (int i = 0; i < payload.length; i++) payload[i] = (byte) (i % 127);

        Map<String, Scheme> schemes = new LinkedHashMap<>();

        // RSA-2048
        KeyPairGenerator rsaKpg = KeyPairGenerator.getInstance("RSA");
        rsaKpg.initialize(2048);
        Scheme rsa = new Scheme("RSA-2048", rsaKpg.genKeyPair(), "SHA256withRSA", "SunRsaSign");
        rsa.prepare(payload);
        schemes.put("RSA-2048", rsa);

        // ECDSA-P256 (SunEC)
        KeyPairGenerator ecKpg = KeyPairGenerator.getInstance("EC");
        ecKpg.initialize(new ECGenParameterSpec("secp256r1"));
        Scheme ecdsa = new Scheme("ECDSA-P256", ecKpg.genKeyPair(), "SHA256withECDSA", "SunEC");
        ecdsa.prepare(payload);
        schemes.put("ECDSA-P256", ecdsa);

        // ECDSA-BC (secp256k1 - BFT-SMaRt default)
        KeyPairGenerator ecBcKpg = KeyPairGenerator.getInstance("EC", "BC");
        ecBcKpg.initialize(new ECGenParameterSpec("secp256k1"));
        Scheme ecdsaBC = new Scheme("ECDSA-BC", ecBcKpg.genKeyPair(), "SHA256withECDSA", "BC");
        ecdsaBC.prepare(payload);
        schemes.put("ECDSA-BC", ecdsaBC);

        // Falcon-512
        KeyPairGenerator f512Kpg = KeyPairGenerator.getInstance("Falcon", "BCPQC");
        f512Kpg.initialize(FalconParameterSpec.falcon_512);
        Scheme f512 = new Scheme("Falcon-512", f512Kpg.genKeyPair(), "Falcon", "BCPQC");
        f512.prepare(payload);
        schemes.put("Falcon-512", f512);

        // ML-DSA-44
        KeyPairGenerator d2Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d2Kpg.initialize(DilithiumParameterSpec.dilithium2);
        Scheme d44 = new Scheme("ML-DSA-44", d2Kpg.genKeyPair(), "Dilithium", "BCPQC");
        d44.prepare(payload);
        schemes.put("ML-DSA-44", d44);

        // ML-DSA-87
        KeyPairGenerator d5Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d5Kpg.initialize(DilithiumParameterSpec.dilithium5);
        Scheme d87 = new Scheme("ML-DSA-87", d5Kpg.genKeyPair(), "Dilithium", "BCPQC");
        d87.prepare(payload);
        schemes.put("ML-DSA-87", d87);

        // =========================================================================
        // TESTE 1: ESCALABILIDADE MULTITHREAD (1 a 40 THREADS)
        // =========================================================================
        int[] threadCounts = {1, 2, 4, 8, 16, 20, 32, 40};
        System.out.println("============================================================================================================================================");
        System.out.println("  TESTE 1: ESCALABILIDADE MULTITHREAD DE VERIFICACAO (1 a 40 Cores/Threads)");
        System.out.println("  Mede a capacidade agregada de verificacao da replica ao alocar multiplos workers em arquitetura multiprocessada");
        System.out.println("============================================================================================================================================");
        System.out.printf("%-12s", "Algoritmo");
        for (int t : threadCounts) {
            System.out.printf(" | %-11s", t + (t == 1 ? " Thread" : " Threads"));
        }
        System.out.printf(" | %-12s\n", "Speedup (" + threadCounts[threadCounts.length - 1] + "T)");
        System.out.println("--------------------------------------------------------------------------------------------------------------------------------------------");

        for (Scheme s : schemes.values()) {
            double[] tpsPerThread = new double[threadCounts.length];

            for (int tIdx = 0; tIdx < threadCounts.length; tIdx++) {
                int threads = threadCounts[tIdx];
                tpsPerThread[tIdx] = runMultiThreadVerification(s, payload, threads);
            }

            double speedup = tpsPerThread[threadCounts.length - 1] / tpsPerThread[0];
            System.out.printf("%-12s", s.name);
            for (double tps : tpsPerThread) {
                System.out.printf(" | %9.0f o/s", tps);
            }
            System.out.printf(" | %10.2fx\n", speedup);
        }

        // =========================================================================
        // TESTE 2: CUSTO DE PROCESSAMENTO EM LOTE (BATCH VERIFICATION)
        // =========================================================================
        System.out.println("\n==========================================================================================");
        System.out.println("  TESTE 2: TEMPO DE BLOQUEIO DE BATCHING NA REPLICA");
        System.out.println("  Mede quanto tempo (em ms) uma replica/lider gasta verificando um batch completo");
        System.out.println("==========================================================================================");
        System.out.printf("%-12s | %-14s | %-14s | %-14s | %-14s\n",
                "Algoritmo", "Batch = 10", "Batch = 50", "Batch = 100", "Batch = 500");
        System.out.println("------------------------------------------------------------------------------------------");

        int[] batchSizes = {10, 50, 100, 500};

        for (Scheme s : schemes.values()) {
            double[] batchLatenciesMs = new double[batchSizes.length];

            for (int bIdx = 0; bIdx < batchSizes.length; bIdx++) {
                int bSize = batchSizes[bIdx];
                batchLatenciesMs[bIdx] = runBatchVerification(s, payload, bSize);
            }

            System.out.printf("%-12s | %11.2f ms | %11.2f ms | %11.2f ms | %11.2f ms\n",
                    s.name, batchLatenciesMs[0], batchLatenciesMs[1], batchLatenciesMs[2], batchLatenciesMs[3]);
        }
        System.out.println("==========================================================================================");
    }

    private static double runMultiThreadVerification(Scheme s, byte[] payload, int numThreads) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(numThreads);
        int opsPerThread = Math.max(1000, OPS_PER_BENCHMARK / numThreads);

        // Warmup
        CountDownLatch warmupLatch = new CountDownLatch(numThreads);
        for (int i = 0; i < numThreads; i++) {
            executor.submit(() -> {
                try {
                    Signature v = s.createVerifier();
                    for (int j = 0; j < WARMUP_OPS; j++) {
                        v.update(payload);
                        v.verify(s.sampleSignature);
                    }
                } catch (Exception ignored) {}
                warmupLatch.countDown();
            });
        }
        warmupLatch.await();

        // Benchmark
        CountDownLatch benchLatch = new CountDownLatch(numThreads);
        long start = System.nanoTime();
        for (int i = 0; i < numThreads; i++) {
            executor.submit(() -> {
                try {
                    Signature v = s.createVerifier();
                    for (int j = 0; j < opsPerThread; j++) {
                        v.update(payload);
                        v.verify(s.sampleSignature);
                    }
                } catch (Exception ignored) {}
                benchLatch.countDown();
            });
        }
        benchLatch.await();
        long end = System.nanoTime();

        executor.shutdown();
        executor.awaitTermination(5, TimeUnit.SECONDS);

        double durationSec = (double) (end - start) / 1_000_000_000.0;
        return (double) (opsPerThread * numThreads) / durationSec;
    }

    private static double runBatchVerification(Scheme s, byte[] payload, int batchSize) throws Exception {
        Signature verifier = s.createVerifier();

        // Warmup
        for (int i = 0; i < 50; i++) {
            for (int b = 0; b < batchSize; b++) {
                verifier.update(payload);
                verifier.verify(s.sampleSignature);
            }
        }

        int iterations = 100;
        long start = System.nanoTime();
        for (int i = 0; i < iterations; i++) {
            for (int b = 0; b < batchSize; b++) {
                verifier.update(payload);
                verifier.verify(s.sampleSignature);
            }
        }
        long end = System.nanoTime();

        // Latência média para verificar 1 batch completo em milissegundos
        double avgBatchTimeNs = (double) (end - start) / iterations;
        return avgBatchTimeNs / 1_000_000.0;
    }
}
