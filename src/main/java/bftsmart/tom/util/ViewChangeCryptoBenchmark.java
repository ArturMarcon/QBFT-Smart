package bftsmart.tom.util;

import org.bouncycastle.jce.provider.BouncyCastleProvider;
import org.bouncycastle.pqc.jcajce.provider.BouncyCastlePQCProvider;
import org.bouncycastle.pqc.jcajce.spec.FalconParameterSpec;
import org.bouncycastle.pqc.jcajce.spec.DilithiumParameterSpec;

import java.io.*;
import java.security.*;
import java.security.spec.ECGenParameterSpec;
import java.util.*;

/**
 * Microbenchmark Fiel do Ciclo Completo de View Change no Modo Zero-Trust (BFT-SMaRt / QBFT-Smart):
 * 
 * Modela exatamente o protocolo de troca de lideranca descrito em LCManager.java e Acceptor.java:
 * 
 * FASE 1: Cada replica que aceitou o ultimo consenso gera a assinatura da ACCEPT Proof (TOMUtil.signMessage).
 * FASE 2: Cada replica suspeita do lider e cria a mensagem STOP assinada com SignedObject.
 * FASE 3: O novo lider recebe as mensagens STOP e verifica a assinatura de cada replica (SignedObject.verify).
 * FASE 4: O novo lider extrai o certificado de decisao (quórum 2f+1) e verifica a assinatura de cada ACCEPT Proof (TOMUtil.verifySignature).
 * 
 * Avalia o tempo total de bloqueio (em milissegundos) que a rede passa para instalar a nova liderança
 * em quóruns padrão de BFT:
 * - N=4 (f=1, quórum = 3 provas)
 * - N=7 (f=2, quórum = 5 provas)
 * - N=10 (f=3, quórum = 7 provas)
 */
public class ViewChangeCryptoBenchmark {

    static {
        if (Security.getProvider("BC") == null) Security.addProvider(new BouncyCastleProvider());
        if (Security.getProvider("BCPQC") == null) Security.addProvider(new BouncyCastlePQCProvider());
    }

    private static class ReplicaKeys {
        KeyPair kp;
        ReplicaKeys(KeyPair kp) { this.kp = kp; }
    }

    private static class Scheme {
        String name;
        String sigAlgorithm;
        String provider;
        List<ReplicaKeys> replicas = new ArrayList<>();

        Scheme(String name, String sigAlg, String prov) {
            this.name = name;
            this.sigAlgorithm = sigAlg;
            this.provider = prov;
        }

        void generateReplicas(int maxReplicas) throws Exception {
            for (int i = 0; i < maxReplicas; i++) {
                KeyPair kp;
                if (name.equals("RSA-2048")) {
                    KeyPairGenerator kpg = KeyPairGenerator.getInstance("RSA");
                    kpg.initialize(2048);
                    kp = kpg.genKeyPair();
                } else if (name.equals("ECDSA-P256")) {
                    KeyPairGenerator kpg = KeyPairGenerator.getInstance("EC");
                    kpg.initialize(new ECGenParameterSpec("secp256r1"));
                    kp = kpg.genKeyPair();
                } else if (name.equals("ECDSA-BC")) {
                    KeyPairGenerator kpg = KeyPairGenerator.getInstance("EC", "BC");
                    kpg.initialize(new ECGenParameterSpec("secp256k1"));
                    kp = kpg.genKeyPair();
                } else if (name.equals("Falcon-512")) {
                    KeyPairGenerator kpg = KeyPairGenerator.getInstance("Falcon", "BCPQC");
                    kpg.initialize(FalconParameterSpec.falcon_512);
                    kp = kpg.genKeyPair();
                } else if (name.equals("ML-DSA-44")) {
                    KeyPairGenerator kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
                    d2Init(kpg);
                    kp = kpg.genKeyPair();
                } else if (name.equals("ML-DSA-87")) {
                    KeyPairGenerator kpg = KeyPairGenerator.getInstance("Dilithium", "BCPQC");
                    d5Init(kpg);
                    kp = kpg.genKeyPair();
                } else {
                    throw new IllegalArgumentException("Unknown: " + name);
                }
                replicas.add(new ReplicaKeys(kp));
            }
        }

        Signature createSigner(PrivateKey priv) throws Exception {
            Signature s = provider != null ? Signature.getInstance(sigAlgorithm, provider) : Signature.getInstance(sigAlgorithm);
            s.initSign(priv);
            return s;
        }

        Signature createVerifier(PublicKey pub) throws Exception {
            Signature s = provider != null ? Signature.getInstance(sigAlgorithm, provider) : Signature.getInstance(sigAlgorithm);
            s.initVerify(pub);
            return s;
        }
    }

    private static void d2Init(KeyPairGenerator kpg) throws Exception {
        kpg.initialize(DilithiumParameterSpec.dilithium2);
    }
    private static void d5Init(KeyPairGenerator kpg) throws Exception {
        kpg.initialize(DilithiumParameterSpec.dilithium5);
    }

    public static void main(String[] args) throws Exception {
        int maxReplicas = 10;
        int iterations = 100;
        int warmup = 20;

        System.out.println("==========================================================================================");
        System.out.println("  BENCHMARK: IMPACTO DA CRIPTOGRAFIA NO VIEW CHANGE (MODO ZERO-TRUST)");
        System.out.println("  Modela o fluxo real do BFT-SMaRt (Acceptor Proofs + STOP Messages + Quorum Verification)");
        System.out.println("  Hardware: " + System.getProperty("os.arch") + " | Iteracoes: " + iterations);
        System.out.println("  Cada ciclo assina mensagens diferentes (o ML-DSA assina de forma deterministica no BC)");
        System.out.println("==========================================================================================");

        List<Scheme> schemes = new ArrayList<>();

        System.out.print("Gerando chaves para replicas (10 nós)... ");
        Scheme rsa = new Scheme("RSA-2048", "SHA256withRSA", "SunRsaSign");
        rsa.generateReplicas(maxReplicas);
        schemes.add(rsa);

        Scheme ecdsa = new Scheme("ECDSA-P256", "SHA256withECDSA", "SunEC");
        ecdsa.generateReplicas(maxReplicas);
        schemes.add(ecdsa);

        Scheme ecdsaBC = new Scheme("ECDSA-BC", "SHA256withECDSA", "BC");
        ecdsaBC.generateReplicas(maxReplicas);
        schemes.add(ecdsaBC);

        Scheme f512 = new Scheme("Falcon-512", "Falcon", "BCPQC");
        f512.generateReplicas(maxReplicas);
        schemes.add(f512);

        Scheme d44 = new Scheme("ML-DSA-44", "Dilithium", "BCPQC");
        d44.generateReplicas(maxReplicas);
        schemes.add(d44);

        Scheme d87 = new Scheme("ML-DSA-87", "Dilithium", "BCPQC");
        d87.generateReplicas(maxReplicas);
        schemes.add(d87);
        System.out.println("Pronto!\n");

        int[] clusterSizes = {4, 7, 10}; // f=1 (quorum=3), f=2 (quorum=5), f=3 (quorum=7)

        System.out.printf("%-12s | %-16s | %-18s | %-18s | %-16s\n",
                "Algoritmo", "Tamanho Cluster", "Tempo Assinaturas", "Verificacao Lider", "Latencia Total");
        System.out.printf("%-12s | %-16s | %-18s | %-18s | %-16s\n",
                "", "(N e Quorum)", "(Provas + STOP)", "(Validar Quorum)", "(Bloqueio VC)");
        System.out.println("------------------------------------------------------------------------------------------");

        byte[] lastConsensusData = "DecisionValue_Consensus_CID_1000_PayloadData".getBytes();
        byte[] stopMessageData = "STOP_Regency_1_Timestamp_9999999".getBytes();
        long msgCounter = 0; // cada ciclo assina mensagens diferentes (ver withCounter)

        for (Scheme s : schemes) {
            for (int N : clusterSizes) {
                int f = (N - 1) / 3;
                int quorum = 2 * f + 1; // Quórum de provas necessárias (ex: 3 em N=4, 5 em N=7, 7 em N=10)

                // Warmup
                for (int w = 0; w < warmup; w++) {
                    msgCounter++;
                    runViewChangeCycle(s, N, quorum, withCounter(lastConsensusData, msgCounter), withCounter(stopMessageData, msgCounter));
                }

                // Benchmark
                long totalSignNs = 0;
                long totalVerifyNs = 0;

                for (int it = 0; it < iterations; it++) {
                    msgCounter++;
                    long[] res = runViewChangeCycle(s, N, quorum, withCounter(lastConsensusData, msgCounter), withCounter(stopMessageData, msgCounter));
                    totalSignNs += res[0];
                    totalVerifyNs += res[1];
                }

                double avgSignMs = (double) totalSignNs / (iterations * 1_000_000.0);
                double avgVerifyMs = (double) totalVerifyNs / (iterations * 1_000_000.0);
                double totalVcMs = avgSignMs + avgVerifyMs;

                String clusterLabel = String.format("N=%d (Q=%d)", N, quorum);
                System.out.printf("%-12s | %-16s | %15.2f ms | %15.2f ms | %13.2f ms\n",
                        s.name, clusterLabel, avgSignMs, avgVerifyMs, totalVcMs);
            }
            System.out.println("------------------------------------------------------------------------------------------");
        }
        System.out.println("==========================================================================================");
    }

    /**
     * Copia a mensagem e acrescenta o contador, para que cada ciclo assine mensagens diferentes.
     * O ML-DSA assina de forma deterministica no BC, e o custo depende do numero de rodadas da
     * amostragem por rejeicao, que e fixo para uma dada chave e mensagem.
     */
    private static byte[] withCounter(byte[] base, long counter) {
        byte[] m = Arrays.copyOf(base, base.length + 8);
        for (int b = 0; b < 8; b++) {
            m[base.length + b] = (byte) (counter >>> (8 * b));
        }
        return m;
    }

    /**
     * Executa 1 ciclo completo de View Change e retorna [tempoAssinaturaNs, tempoVerificacaoNs]
     */
    private static long[] runViewChangeCycle(Scheme s, int N, int quorum, byte[] consensusData, byte[] stopData) throws Exception {
        // 1. Fase de Assinatura das Réplicas (Executada pelas réplicas locais)
        // Cada réplica do quórum assinou a sua ACCEPT Proof anteriormente e agora assina a mensagem STOP
        byte[][] acceptProofs = new byte[quorum][];
        byte[][] stopSignatures = new byte[quorum][];

        long signStart = System.nanoTime();
        for (int i = 0; i < quorum; i++) {
            // Assinar ACCEPT Proof
            Signature signerProof = s.createSigner(s.replicas.get(i).kp.getPrivate());
            signerProof.update(consensusData);
            acceptProofs[i] = signerProof.sign();

            // Assinar Mensagem STOP
            Signature signerStop = s.createSigner(s.replicas.get(i).kp.getPrivate());
            signerStop.update(stopData);
            stopSignatures[i] = signerStop.sign();
        }
        long signEnd = System.nanoTime();

        // 2. Fase de Validação do Novo Líder (O novo líder recebe os STOPs e os Certificados de Prova)
        // O líder precisa validar cada STOP e cada ACCEPT proof do quórum de réplicas
        long verifyStart = System.nanoTime();
        for (int i = 0; i < quorum; i++) {
            // Validar assinatura da mensagem STOP (SignedObject / LCManager.getSignedCollects)
            Signature verifierStop = s.createVerifier(s.replicas.get(i).kp.getPublic());
            verifierStop.update(stopData);
            if (!verifierStop.verify(stopSignatures[i])) {
                throw new IllegalStateException("Falha de assinatura STOP");
            }

            // Validar assinatura da ACCEPT Proof (LCManager.verifyConsensusDecision)
            Signature verifierProof = s.createVerifier(s.replicas.get(i).kp.getPublic());
            verifierProof.update(consensusData);
            if (!verifierProof.verify(acceptProofs[i])) {
                throw new IllegalStateException("Falha de assinatura Accept Proof");
            }
        }
        long verifyEnd = System.nanoTime();

        // Como as réplicas emitem STOP em paralelo, o tempo de assinatura percebido pelo sistema é max(sign),
        // mas aqui representamos a latência sequencial agregada por core
        long signDuration = (signEnd - signStart) / quorum; // tempo por réplica individual
        long verifyDuration = (verifyEnd - verifyStart);     // líder processa sequencialmente as mensagens do quórum

        return new long[]{signDuration, verifyDuration};
    }
}
