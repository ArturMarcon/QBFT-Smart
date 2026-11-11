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
 * M3: multithreaded verification scalability and batch verification cost.
 *
 * TEST 1: aggregate verification throughput with 1 to 40 verifier threads.
 * TEST 2: time to verify a whole batch of 10, 50, 100 and 500 requests in one thread.
 *
 * Methodology (revised 2026-11-11):
 * - Every scheme is warmed up before any measurement, so the first measured point
 *   (1 thread) is no longer the JIT warm-up of its scheme.
 * - Each point runs for a fixed time (5 s by default) after a 1 s warm-up with the
 *   same number of threads, instead of a fixed number of operations per thread.
 * - Every verify() result is checked and exceptions are counted; a failure is
 *   reported, never silently ignored.
 * - Each point is measured 3 times (repetition loop outermost, to spread drift
 *   over all points) and the median is reported, also as CSV lines (prefix M3).
 *
 * Usage: MultiThreadAndBatchCryptoBenchmark [seconds per point = 5] [repetitions = 3]
 */
public class MultiThreadAndBatchCryptoBenchmark {

    static {
        if (Security.getProvider("BC") == null) Security.addProvider(new BouncyCastleProvider());
        if (Security.getProvider("BCPQC") == null) Security.addProvider(new BouncyCastlePQCProvider());
    }

    private static final int BASE_PAYLOAD = 250;
    private static final int[] THREAD_COUNTS = {1, 2, 4, 8, 16, 20, 32, 40};
    private static final int[] BATCH_SIZES = {10, 50, 100, 500};
    private static final double SCHEME_WARMUP_SEC = 5.0;
    private static final double POINT_WARMUP_SEC = 1.0;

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
            // Sanity check: the sample signature must verify, otherwise every measurement is meaningless
            Signature v = createVerifier();
            v.update(data);
            if (!v.verify(sampleSignature)) {
                throw new IllegalStateException("Sample signature of " + name + " does not verify");
            }
        }

        Signature createVerifier() throws Exception {
            Signature verifier = provider != null ? Signature.getInstance(sigAlgorithm, provider) : Signature.getInstance(sigAlgorithm);
            verifier.initVerify(keyPair.getPublic());
            return verifier;
        }
    }

    /** Result of one timed phase: successful verifications, failures and elapsed time. */
    static class PhaseResult {
        long ops;
        long failures;
        double seconds;

        double opsPerSec() {
            return ops / seconds;
        }
    }

    public static void main(String[] args) throws Exception {
        double measureSec = args.length > 0 ? Double.parseDouble(args[0]) : 5.0;
        int reps = args.length > 1 ? Integer.parseInt(args[1]) : 3;

        byte[] payload = new byte[BASE_PAYLOAD];
        for (int i = 0; i < payload.length; i++) payload[i] = (byte) (i % 127);

        Map<String, Scheme> schemes = new LinkedHashMap<>();

        // RSA-2048
        KeyPairGenerator rsaKpg = KeyPairGenerator.getInstance("RSA");
        rsaKpg.initialize(2048);
        schemes.put("RSA-2048", new Scheme("RSA-2048", rsaKpg.genKeyPair(), "SHA256withRSA", "SunRsaSign"));

        // ECDSA-P256 (SunEC)
        KeyPairGenerator ecKpg = KeyPairGenerator.getInstance("EC");
        ecKpg.initialize(new ECGenParameterSpec("secp256r1"));
        schemes.put("ECDSA-P256", new Scheme("ECDSA-P256", ecKpg.genKeyPair(), "SHA256withECDSA", "SunEC"));

        // ECDSA-BC (secp256k1 - BFT-SMaRt default)
        KeyPairGenerator ecBcKpg = KeyPairGenerator.getInstance("EC", "BC");
        ecBcKpg.initialize(new ECGenParameterSpec("secp256k1"));
        schemes.put("ECDSA-BC", new Scheme("ECDSA-BC", ecBcKpg.genKeyPair(), "SHA256withECDSA", "BC"));

        // Falcon-512
        KeyPairGenerator f512Kpg = KeyPairGenerator.getInstance("Falcon", "BCPQC");
        f512Kpg.initialize(FalconParameterSpec.falcon_512);
        schemes.put("Falcon-512", new Scheme("Falcon-512", f512Kpg.genKeyPair(), "Falcon", "BCPQC"));

        // ML-DSA-44
        KeyPairGenerator d2Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d2Kpg.initialize(DilithiumParameterSpec.dilithium2);
        schemes.put("ML-DSA-44", new Scheme("ML-DSA-44", d2Kpg.genKeyPair(), "Dilithium", "BCPQC"));

        // ML-DSA-87
        KeyPairGenerator d5Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d5Kpg.initialize(DilithiumParameterSpec.dilithium5);
        schemes.put("ML-DSA-87", new Scheme("ML-DSA-87", d5Kpg.genKeyPair(), "Dilithium", "BCPQC"));

        for (Scheme s : schemes.values()) s.prepare(payload);

        int nSchemes = schemes.size();
        double estimateMin = (nSchemes * SCHEME_WARMUP_SEC
                + (double) reps * nSchemes * THREAD_COUNTS.length * (POINT_WARMUP_SEC + measureSec)) / 60.0;
        System.out.println("M3 environment: java=" + System.getProperty("java.version")
                + " vm=" + System.getProperty("java.vm.name")
                + " os=" + System.getProperty("os.name") + "/" + System.getProperty("os.arch")
                + " cpus=" + Runtime.getRuntime().availableProcessors()
                + " bc=\"" + Security.getProvider("BC").getInfo() + "\"");
        System.out.printf(Locale.ROOT, "M3 method: %.1f s per point after %.1f s warm-up, %d repetitions (median), "
                + "%.1f s warm-up per scheme; TEST 1 takes about %.0f min%n",
                measureSec, POINT_WARMUP_SEC, reps, SCHEME_WARMUP_SEC, estimateMin);

        // =========================================================================
        // WARM-UP OF ALL SCHEMES (before any measurement)
        // =========================================================================
        long warmupFailures = 0;
        for (Scheme s : schemes.values()) {
            PhaseResult w = runTimedVerification(s, payload, 1, SCHEME_WARMUP_SEC);
            warmupFailures += w.failures;
            System.out.printf(Locale.ROOT, "warm-up %-12s %10.0f o/s (1 thread)%n", s.name, w.opsPerSec());
        }
        if (warmupFailures > 0) {
            System.out.println("WARNING: " + warmupFailures + " failed verifications during warm-up");
        }

        // =========================================================================
        // TEST 1: MULTITHREAD SCALABILITY (1 TO 40 THREADS)
        // =========================================================================
        // results[scheme][threadIdx][rep]
        Map<String, double[][]> results = new LinkedHashMap<>();
        Map<String, long[]> failures = new LinkedHashMap<>();
        for (Scheme s : schemes.values()) {
            results.put(s.name, new double[THREAD_COUNTS.length][reps]);
            failures.put(s.name, new long[THREAD_COUNTS.length]);
        }

        for (int rep = 0; rep < reps; rep++) {
            for (Scheme s : schemes.values()) {
                for (int tIdx = 0; tIdx < THREAD_COUNTS.length; tIdx++) {
                    int threads = THREAD_COUNTS[tIdx];
                    PhaseResult r = measurePoint(s, payload, threads, measureSec);
                    results.get(s.name)[tIdx][rep] = r.opsPerSec();
                    failures.get(s.name)[tIdx] += r.failures;
                    System.out.printf(Locale.ROOT, "M3RAW,%d,%s,%d,%d,%.3f,%.1f,%d%n",
                            rep + 1, s.name, threads, r.ops, r.seconds, r.opsPerSec(), r.failures);
                }
            }
        }

        System.out.println("============================================================================================================================================");
        System.out.println("  TESTE 1: ESCALABILIDADE MULTITHREAD DE VERIFICACAO (1 a 40 Cores/Threads)");
        System.out.println("  Vazao agregada de verificacao (mediana de " + reps + " repeticoes de " + measureSec + " s por ponto)");
        System.out.println("============================================================================================================================================");
        printHeader("Algoritmo");
        System.out.printf(" | %-12s%n", "Speedup (" + THREAD_COUNTS[THREAD_COUNTS.length - 1] + "T)");
        System.out.println("--------------------------------------------------------------------------------------------------------------------------------------------");
        Map<String, double[]> medians = new LinkedHashMap<>();
        for (Scheme s : schemes.values()) {
            double[] med = new double[THREAD_COUNTS.length];
            for (int tIdx = 0; tIdx < THREAD_COUNTS.length; tIdx++) med[tIdx] = median(results.get(s.name)[tIdx]);
            medians.put(s.name, med);
            System.out.printf("%-12s", s.name);
            for (double tps : med) System.out.printf(Locale.ROOT, " | %9.0f o/s", tps);
            System.out.printf(Locale.ROOT, " | %10.2fx%n", med[med.length - 1] / med[0]);
        }

        System.out.println();
        System.out.println("  Speedup em relacao a 1 thread (mediana / mediana)");
        printHeader("Algoritmo");
        System.out.println();
        for (Scheme s : schemes.values()) {
            double[] med = medians.get(s.name);
            System.out.printf("%-12s", s.name);
            for (double tps : med) System.out.printf(Locale.ROOT, " | %10.2fx ", tps / med[0]);
            System.out.println();
        }

        System.out.println();
        System.out.println("M3,algorithm,threads,median_ops_sec,min_ops_sec,max_ops_sec,speedup_vs_1t,failures");
        long totalFailures = 0;
        for (Scheme s : schemes.values()) {
            double[] med = medians.get(s.name);
            for (int tIdx = 0; tIdx < THREAD_COUNTS.length; tIdx++) {
                double[] v = results.get(s.name)[tIdx];
                long f = failures.get(s.name)[tIdx];
                totalFailures += f;
                System.out.printf(Locale.ROOT, "M3,%s,%d,%.1f,%.1f,%.1f,%.3f,%d%n", s.name, THREAD_COUNTS[tIdx],
                        med[tIdx], min(v), max(v), med[tIdx] / med[0], f);
            }
        }
        if (totalFailures > 0) {
            System.out.println("WARNING: " + totalFailures + " failed verifications in TEST 1; these points are not valid");
        } else {
            System.out.println("TEST 1: all verifications succeeded (0 failures)");
        }

        // =========================================================================
        // TEST 2: CUSTO DE PROCESSAMENTO EM LOTE (BATCH VERIFICATION)
        // =========================================================================
        System.out.println("\n==========================================================================================");
        System.out.println("  TESTE 2: TEMPO DE BLOQUEIO DE BATCHING NA REPLICA");
        System.out.println("  Mede quanto tempo (em ms) uma replica/lider gasta verificando um batch completo");
        System.out.println("==========================================================================================");
        System.out.printf("%-12s | %-14s | %-14s | %-14s | %-14s%n",
                "Algoritmo", "Batch = 10", "Batch = 50", "Batch = 100", "Batch = 500");
        System.out.println("------------------------------------------------------------------------------------------");

        long batchFailures = 0;
        StringBuilder batchCsv = new StringBuilder("M3BATCH,algorithm,batch,ms_per_batch\n");
        for (Scheme s : schemes.values()) {
            double[] batchLatenciesMs = new double[BATCH_SIZES.length];
            for (int bIdx = 0; bIdx < BATCH_SIZES.length; bIdx++) {
                long[] fail = new long[1];
                batchLatenciesMs[bIdx] = runBatchVerification(s, payload, BATCH_SIZES[bIdx], fail);
                batchFailures += fail[0];
                batchCsv.append(String.format(Locale.ROOT, "M3BATCH,%s,%d,%.3f%n", s.name, BATCH_SIZES[bIdx], batchLatenciesMs[bIdx]));
            }
            System.out.printf(Locale.ROOT, "%-12s | %11.2f ms | %11.2f ms | %11.2f ms | %11.2f ms%n",
                    s.name, batchLatenciesMs[0], batchLatenciesMs[1], batchLatenciesMs[2], batchLatenciesMs[3]);
        }
        System.out.println("==========================================================================================");
        System.out.print(batchCsv);
        if (batchFailures > 0) {
            System.out.println("WARNING: " + batchFailures + " failed verifications in TEST 2; these values are not valid");
        } else {
            System.out.println("TEST 2: all verifications succeeded (0 failures)");
        }
    }

    private static void printHeader(String first) {
        System.out.printf("%-12s", first);
        for (int t : THREAD_COUNTS) {
            System.out.printf(" | %-11s", t + (t == 1 ? " Thread" : " Threads"));
        }
    }

    /** One measured point: a short warm-up with the same number of threads, then the timed run. */
    private static PhaseResult measurePoint(Scheme s, byte[] payload, int threads, double measureSec) throws Exception {
        runTimedVerification(s, payload, threads, POINT_WARMUP_SEC);
        return runTimedVerification(s, payload, threads, measureSec);
    }

    /**
     * Runs {@code threads} verifier threads for {@code seconds}. All threads create their
     * verifier first and then start together; throughput is the total number of successful
     * verifications divided by the time until the last thread stopped.
     */
    private static PhaseResult runTimedVerification(final Scheme s, final byte[] payload, int threads, double seconds) throws Exception {
        final long durationNs = (long) (seconds * 1e9);
        final CountDownLatch ready = new CountDownLatch(threads);
        final CountDownLatch go = new CountDownLatch(1);
        final long[] startNs = new long[1];
        ExecutorService executor = Executors.newFixedThreadPool(threads);
        try {
            List<Future<long[]>> futures = new ArrayList<>();
            for (int i = 0; i < threads; i++) {
                futures.add(executor.submit(new Callable<long[]>() {
                    @Override
                    public long[] call() throws Exception {
                        Signature v = s.createVerifier();
                        ready.countDown();
                        go.await();
                        long deadline = startNs[0] + durationNs;
                        long ok = 0, failed = 0;
                        while (System.nanoTime() < deadline) {
                            try {
                                v.update(payload);
                                if (v.verify(s.sampleSignature)) ok++;
                                else failed++;
                            } catch (SignatureException e) {
                                failed++;
                                v = s.createVerifier(); // the engine state is undefined after an exception
                            }
                        }
                        return new long[]{ok, failed, System.nanoTime()};
                    }
                }));
            }
            ready.await();
            startNs[0] = System.nanoTime();
            go.countDown(); // happens-before: the workers see startNs[0]

            PhaseResult r = new PhaseResult();
            long lastEnd = startNs[0];
            for (Future<long[]> f : futures) {
                long[] v = f.get(); // propagates any unexpected exception instead of hiding it
                r.ops += v[0];
                r.failures += v[1];
                lastEnd = Math.max(lastEnd, v[2]);
            }
            r.seconds = (lastEnd - startNs[0]) / 1e9;
            return r;
        } finally {
            executor.shutdownNow();
            executor.awaitTermination(10, TimeUnit.SECONDS);
        }
    }

    private static double runBatchVerification(Scheme s, byte[] payload, int batchSize, long[] failures) throws Exception {
        Signature verifier = s.createVerifier();

        // Warmup
        for (int i = 0; i < 50; i++) {
            for (int b = 0; b < batchSize; b++) {
                verifier.update(payload);
                if (!verifier.verify(s.sampleSignature)) failures[0]++;
            }
        }

        int iterations = 100;
        long start = System.nanoTime();
        for (int i = 0; i < iterations; i++) {
            for (int b = 0; b < batchSize; b++) {
                verifier.update(payload);
                if (!verifier.verify(s.sampleSignature)) failures[0]++;
            }
        }
        long end = System.nanoTime();

        // Latência média para verificar 1 batch completo em milissegundos
        double avgBatchTimeNs = (double) (end - start) / iterations;
        return avgBatchTimeNs / 1_000_000.0;
    }

    private static double median(double[] v) {
        double[] c = v.clone();
        Arrays.sort(c);
        int n = c.length;
        return n % 2 == 1 ? c[n / 2] : (c[n / 2 - 1] + c[n / 2]) / 2.0;
    }

    private static double min(double[] v) {
        double m = Double.MAX_VALUE;
        for (double x : v) m = Math.min(m, x);
        return m;
    }

    private static double max(double[] v) {
        double m = -Double.MAX_VALUE;
        for (double x : v) m = Math.max(m, x);
        return m;
    }
}
