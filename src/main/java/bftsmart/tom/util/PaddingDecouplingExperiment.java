package bftsmart.tom.util;

import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.DilithiumParameterSpec;

import java.io.*;
import java.net.*;
import java.security.*;
import java.security.spec.ECGenParameterSpec;
import java.util.*;

/**
 * Experimento de Padding e Desacoplamento proposto pelo Prof. Fernando Dotti:
 * 
 * Compara o throughput e a latência de pipeline em 3 dimensões:
 * 1. Sem Padding (tamanho natural de cada algoritmo: ECDSA ~71B, RSA ~256B, Falcon ~658B, ML-DSA-87 ~4627B)
 * 2. Com Padding (ttMsg fixo = 4627B para TODOS os algoritmos, igualando o custo de serialização/rede)
 * 3. Baseline Sem Cripto (Apenas payload puro sem verificação: ttMsg natural vs ttMsg padded = 4627B)
 *
 * Mede diretamente:
 * - Tempo de serialização + rede (loopback TCP socket)
 * - Tempo de verificação na CPU receptora
 * - Throughput global por core (ops/sec)
 */
public class PaddingDecouplingExperiment {

    static {
        if (Security.getProvider("BC") == null) Security.addProvider(new BouncyCastleProvider());
        if (Security.getProvider("BCPQC") == null) Security.addProvider(new BouncyCastlePQCProvider());
    }

    private static final int PORT = 19876;
    private static final int TARGET_TTMSG = 4627; // Tamanho de assinatura do ML-DSA-87
    private static final int BASE_PAYLOAD = 250;  // Payload base de uma transação
    private static final int WARMUP_OPS = 500;
    private static final int BENCHMARK_OPS = 5000;

    static class CryptoProfile {
        String name;
        KeyPair keyPair;
        String sigAlgorithm;
        String provider;
        byte[] sampleSignature;
        int naturalSigSize;

        CryptoProfile(String name, KeyPair kp, String sigAlg, String prov) {
            this.name = name;
            this.keyPair = kp;
            this.sigAlgorithm = sigAlg;
            this.provider = prov;
        }

        void prepareSample(byte[] data) throws Exception {
            Signature signer = provider != null ? Signature.getInstance(sigAlgorithm, provider) : Signature.getInstance(sigAlgorithm);
            signer.initSign(keyPair.getPrivate());
            signer.update(data);
            this.sampleSignature = signer.sign();
            this.naturalSigSize = sampleSignature.length;
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println("==========================================================================================");
        System.out.println("  Experimento de Desacoplamento Criptografico e Padding (Prof. Dotti)");
        System.out.println("  Objetivo: Isolar Custo de Rede/Serializacao (ttMsg) vs Custo Computacional (Verificacao)");
        System.out.println("  Target ttMsg normalizado: " + TARGET_TTMSG + " bytes (referencia ML-DSA-87)");
        System.out.println("  Benchmark ops: " + BENCHMARK_OPS + " (Warmup: " + WARMUP_OPS + ")");
        System.out.println("==========================================================================================");

        byte[] baseData = new byte[BASE_PAYLOAD];
        for (int i = 0; i < baseData.length; i++) baseData[i] = (byte) (i % 127);

        Map<String, CryptoProfile> profiles = new LinkedHashMap<>();

        // RSA-2048
        KeyPairGenerator rsaKpg = KeyPairGenerator.getInstance("RSA");
        rsaKpg.initialize(2048);
        CryptoProfile rsa = new CryptoProfile("RSA-2048", rsaKpg.genKeyPair(), "SHA256withRSA", "SunRsaSign");
        rsa.prepareSample(baseData);
        profiles.put("RSA-2048", rsa);

        // ECDSA-P256 (SunEC)
        KeyPairGenerator ecKpg = KeyPairGenerator.getInstance("EC");
        ecKpg.initialize(new ECGenParameterSpec("secp256r1"));
        CryptoProfile ecdsa = new CryptoProfile("ECDSA-P256", ecKpg.genKeyPair(), "SHA256withECDSA", "SunEC");
        ecdsa.prepareSample(baseData);
        profiles.put("ECDSA-P256", ecdsa);

        // ECDSA-BC (secp256k1 - BFT-SMaRt default)
        KeyPairGenerator ecBcKpg = KeyPairGenerator.getInstance("EC", "BC");
        ecBcKpg.initialize(new ECGenParameterSpec("secp256k1"));
        CryptoProfile ecdsaBC = new CryptoProfile("ECDSA-BC", ecBcKpg.genKeyPair(), "SHA256withECDSA", "BC");
        ecdsaBC.prepareSample(baseData);
        profiles.put("ECDSA-BC", ecdsaBC);

        // Falcon-512
        KeyPairGenerator f512Kpg = KeyPairGenerator.getInstance("Falcon", "BCPQC");
        f512Kpg.initialize(FalconParameterSpec.falcon_512);
        CryptoProfile f512 = new CryptoProfile("Falcon-512", f512Kpg.genKeyPair(), "Falcon", "BCPQC");
        f512.prepareSample(baseData);
        profiles.put("Falcon-512", f512);

        // ML-DSA-44
        KeyPairGenerator d2Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d2Kpg.initialize(DilithiumParameterSpec.dilithium2);
        CryptoProfile d44 = new CryptoProfile("ML-DSA-44", d2Kpg.genKeyPair(), "Dilithium", "BCPQC");
        d44.prepareSample(baseData);
        profiles.put("ML-DSA-44", d44);

        // ML-DSA-87
        KeyPairGenerator d5Kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
        d5Kpg.initialize(DilithiumParameterSpec.dilithium5);
        CryptoProfile d87 = new CryptoProfile("ML-DSA-87", d5Kpg.genKeyPair(), "Dilithium", "BCPQC");
        d87.prepareSample(baseData);
        profiles.put("ML-DSA-87", d87);

        // Estrutura de Resultados
        System.out.printf("%-12s | %-12s | %-12s | %-14s | %-14s | %-12s\n",
                "Algoritmo", "Modo", "Tamanho Msg", "Throughput", "Latencia Total", "Tempo Verif");
        System.out.printf("%-12s | %-12s | %-12s | %-14s | %-14s | %-12s\n",
                "", "", "(bytes)", "(ops/sec)", "(us/op)", "(us/op)");
        System.out.println("------------------------------------------------------------------------------------------");

        // 1. Baseline Sem Cripto (Sem Padding vs Com Padding de 4627B)
        runNetworkTest("SemCripto", null, baseData, 0, false);
        runNetworkTest("SemCripto", null, baseData, TARGET_TTMSG, true);
        System.out.println("------------------------------------------------------------------------------------------");

        // 2. Para cada algoritmo: Testar Natural vs Padded (4627B)
        for (CryptoProfile profile : profiles.values()) {
            // Caso A: Tamanho Natural
            runNetworkTest(profile.name, profile, baseData, profile.naturalSigSize, false);
            // Caso B: Padded para 4627B
            runNetworkTest(profile.name, profile, baseData, TARGET_TTMSG, true);
            System.out.println("------------------------------------------------------------------------------------------");
        }
    }

    private static void runNetworkTest(String name, CryptoProfile profile, byte[] baseData, int sigOrPaddingSize, boolean isPadded) throws Exception {
        int totalMsgSize = BASE_PAYLOAD + sigOrPaddingSize;
        byte[] payloadToSend = new byte[totalMsgSize];
        System.arraycopy(baseData, 0, payloadToSend, 0, baseData.length);

        byte[] sigBytes = null;
        if (profile != null) {
            sigBytes = profile.sampleSignature;
            System.arraycopy(sigBytes, 0, payloadToSend, baseData.length, sigBytes.length);
        }

        final byte[] finalSigBytes = sigBytes;
        final int finalTotalMsgSize = totalMsgSize;

        // Inicia Servidor Receptor em background
        ServerSocket serverSocket = new ServerSocket(PORT);
        serverSocket.setReceiveBufferSize(256 * 1024);

        long[] receiverMetrics = new long[2]; // [0] = total verification nanoTime, [1] = verifications count

        Thread serverThread = new Thread(() -> {
            try (Socket socket = serverSocket.accept()) {
                socket.setTcpNoDelay(true);
                InputStream in = socket.getInputStream();
                DataInputStream dis = new DataInputStream(new BufferedInputStream(in, 64 * 1024));

                byte[] buf = new byte[finalTotalMsgSize];
                byte[] dataToVerify = new byte[BASE_PAYLOAD];

                Signature verifier = null;
                if (profile != null) {
                    verifier = profile.provider != null ? Signature.getInstance(profile.sigAlgorithm, profile.provider) : Signature.getInstance(profile.sigAlgorithm);
                    verifier.initVerify(profile.keyPair.getPublic());
                }

                int totalOps = WARMUP_OPS + BENCHMARK_OPS;
                long verifyNanoTotal = 0;

                for (int i = 0; i < totalOps; i++) {
                    dis.readFully(buf);

                    if (verifier != null && i >= WARMUP_OPS) {
                        System.arraycopy(buf, 0, dataToVerify, 0, BASE_PAYLOAD);
                        long vStart = System.nanoTime();
                        verifier.update(dataToVerify);
                        verifier.verify(finalSigBytes);
                        long vEnd = System.nanoTime();
                        verifyNanoTotal += (vEnd - vStart);
                    }
                }
                receiverMetrics[0] = verifyNanoTotal;
                receiverMetrics[1] = BENCHMARK_OPS;
            } catch (Exception e) {
                e.printStackTrace();
            } finally {
                try { serverSocket.close(); } catch (Exception ignored) {}
            }
        });
        serverThread.start();

        // Cliente Emissor (Loopback)
        Socket clientSocket = new Socket("127.0.0.1", PORT);
        clientSocket.setTcpNoDelay(true);
        clientSocket.setSendBufferSize(256 * 1024);
        OutputStream out = clientSocket.getOutputStream();
        DataOutputStream dos = new DataOutputStream(new BufferedOutputStream(out, 64 * 1024));

        int totalOps = WARMUP_OPS + BENCHMARK_OPS;

        // Warmup
        for (int i = 0; i < WARMUP_OPS; i++) {
            dos.write(payloadToSend);
        }
        dos.flush();

        // Benchmark
        long startBench = System.nanoTime();
        for (int i = 0; i < BENCHMARK_OPS; i++) {
            dos.write(payloadToSend);
        }
        dos.flush();
        long endBench = System.nanoTime();

        clientSocket.close();
        serverThread.join();

        double totalDurationSec = (double) (endBench - startBench) / 1_000_000_000.0;
        double throughputOpsSec = BENCHMARK_OPS / totalDurationSec;
        double totalLatUs = ((double) (endBench - startBench) / BENCHMARK_OPS) / 1000.0;
        double avgVerifyUs = profile != null && receiverMetrics[1] > 0 ? (double) receiverMetrics[0] / (receiverMetrics[1] * 1000.0) : 0.0;

        String modoStr = isPadded ? "PADDED (4.6KB)" : "NATURAL";
        System.out.printf("%-12s | %-12s | %10d B | %11.1f o/s | %11.1f us | %11.1f us\n",
                name, modoStr, totalMsgSize, throughputOpsSec, totalLatUs, avgVerifyUs);
    }
}
