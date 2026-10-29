# Relatório Técnico Experimental: Desacoplamento Criptográfico e Validação em Cluster x86_64 de Alta Performance

**Autor:** Artur Marcon  
**Orientador / Discussão:** Prof. Fernando Dotti  
**Ambiente de Execução:** Cluster CloudLab Wisconsin (`c220g5` / `c220g5-111011.wisc.cloudlab.us`)  
**Hardware:** 2× Intel Xeon Silver 4114 (20 Cores físicos / 40 Threads @ 2.20 GHz), 192 GB ECC RAM, OpenJDK 11 (Ubuntu 22.04 LTS)  
**Data:** 29 de Outubro de 2026  

---

## 1. Contexto, Motivação e Objetivos da Validação em x86_64

Este relatório consolida a replicação e validação estrita dos experimentos previamente executados no nó preliminar ARMv8 (`m400`), agora em uma infraestrutura bare-metal robusta de alta capacidade computacional e de rede: servidores dual-socket **Intel Xeon Silver 4114 com 40 núcleos e interconexão 10Gbps** no CloudLab Wisconsin.

### As Três Perguntas Centrais:
1. **A Hipótese de Desacoplamento do Prof. Fernando Dotti:** O atraso observado nas assinaturas post-quânticas decorre do volume de bytes transmitido na rede ($ttMsg$) ou do custo de CPU na verificação matemática?
2. **O Mistério do ECDSA:** Por que o ECDSA apresentava apenas ~260 ops/s em microbenchmarks com o provider `SunEC`, enquanto no sistema distribuído BFT-SMaRt sustentava ~4.000 ops/s?
3. **Escalabilidade Multiprocessada Massiva:** Como os algoritmos clássicos e post-quânticos (Falcon e ML-DSA) escalam quando alocados até 40 threads em arquiteturas NUMA x86_64?

---

## 2. Experimento 1: Microbenchmark de CPU (Sign vs Verify em 1 Thread)

**Metodologia:** 10.000 iterações por algoritmo, payload de 250 bytes, warm-up JIT de 2.000 iterações em core dedicado, comparando implementações com medição em microssegundos ($\mu s$).

### Resultados Comparativos no Xeon Silver 4114:
| Algoritmo | Chave Pública | Assinatura | Tempo **Assinatura** | Tempo **Verificação** | Assinaturas/s | **Verificações/s** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | 294 B | 256 B | 1.719,1 µs | **65,7 µs** | 582 ops/s | **15.224 ops/s** |
| **ECDSA-BC (secp256k1)\*** | 88 B | **70 B** | **176,5 µs** | **207,2 µs** | **5.667 ops/s** | **4.825 ops/s** |
| **Falcon-512** | 915 B | 655 B | 2.003,3 µs | **180,6 µs** | 499 ops/s | **5.537 ops/s** |
| **Falcon-1024** | 1.811 B | 1.268 B | 4.152,9 µs | **263,4 µs** | 241 ops/s | **3.797 ops/s** |
| **ML-DSA-44** | 1.336 B | 2.420 B | 448,8 µs | **224,9 µs** | 2.228 ops/s | **4.447 ops/s** |
| **ML-DSA-65** | 1.976 B | 3.309 B | 507,6 µs | **343,0 µs** | 1.970 ops/s | **2.916 ops/s** |
| **ML-DSA-87** | 2.616 B | 4.627 B | 804,1 µs | **562,7 µs** | 1.244 ops/s | **1.777 ops/s** |
| *ECDSA-P256 (SunEC legado)* | 91 B | 71 B | 1.022,9 µs | 3.856,7 µs | 978 ops/s | 259 ops/s |

*\* `ECDSA-BC` é a implementação nativamente utilizada pelo BFT-SMaRt via BouncyCastle (`secp256k1`).*

### Conclusões do Experimento 1:
1. **Resolução Definitiva do Gargalo do ECDSA:** O provider legado `SunEC` da JVM utiliza aritmética escalar genérica sem otimizações de assembly, degradando para 259 ops/s. O BouncyCastle com curva `secp256k1` entrega **4.825 verificações/s (207,2 µs)** — **18,6× mais rápido** —, explicando com exatidão a saturação de ~4.036 ops/s observada no gráfico do Modo 1.
2. **Assimetria RSA Mantida:** O RSA-2048 atinge impressionantes **15.224 verificações/s** por core devido ao expoente $e=65537$, sendo 3× mais rápido que o Falcon-512 e o ECDSA-BC.
3. **Equilíbrio do ML-DSA-44:** Apresenta excelente taxa de assinatura (2.228 ops/s) e verificação rápida (4.447 ops/s), tornando-se o candidato post-quântico mais balanceado em termos de CPU pura.

---

## 3. Experimento 2: O Teste de Padding e Desacoplamento (Hipótese Prof. Dotti)

**Metodologia:** Normalização do tamanho total da mensagem ($ttMsg$) para **4.877 bytes** (equivalente ao payload + maior assinatura PQC, do ML-DSA-87). Medição em socket loopback TCP com 5.000 requisições sequenciais para isolar a latência de transmissão/serialização do custo computacional da verificação.

### Resultados Comparativos no Xeon:
| Algoritmo | Modo | Tamanho Msg ($ttMsg$) | Throughput Pipeline | Latência Total | Tempo de Verificação CPU |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **SemCripto** | NATURAL | 250 B | **673.691 o/s** | 1,5 µs | 0,0 µs |
| **SemCripto** | **PADDED (4.6KB)** | **4.877 B** | **239.193 o/s** | 4,2 µs | 0,0 µs |
| **RSA-2048** | NATURAL | 506 B | **16.601 o/s** | 60,2 µs | **71,5 µs** |
| **RSA-2048** | **PADDED (4.6KB)** | **4.877 B** | **15.745 o/s** | 63,5 µs | **62,3 µs** |
| **ECDSA-BC** | NATURAL | 321 B | **5.269 o/s** | 189,8 µs | **271,2 µs** |
| **ECDSA-BC** | **PADDED (4.6KB)** | **4.877 B** | **4.601 o/s** | 217,3 µs | **218,8 µs** |
| **Falcon-512** | NATURAL | 905 B | **4.438 o/s** | 225,3 µs | **239,8 µs** |
| **Falcon-512** | **PADDED (4.6KB)** | **4.877 B** | **5.401 o/s** | 185,1 µs | **186,3 µs** |
| **ML-DSA-44** | NATURAL | 2.670 B | **3.432 o/s** | 291,3 µs | **299,4 µs** |
| **ML-DSA-44** | **PADDED (4.6KB)** | **4.877 B** | **4.306 o/s** | 232,2 µs | **234,2 µs** |
| **ML-DSA-87** | NATURAL = PADDED | 4.877 B | **1.635 o/s** | 611,4 µs | **625,6 µs** |
| *ECDSA-SunEC* | NATURAL | 320 B | 393 o/s | 2.544,7 µs | 3.853,9 µs |
| *ECDSA-SunEC* | PADDED (4.6KB) | 4.877 B | 264 o/s | 3.786,0 µs | 3.853,5 µs |

### Conclusão do Experimento 2:
1. **Validação da Hipótese do Desacoplamento:** No teste `SemCripto`, injetar 4,6 KB de padding custou apenas **2,7 µs adicionais** (subindo de 1,5 µs para 4,2 µs), mantendo mais de **239.000 ops/s**. O transporte de bytes em memória/socket não é o fator limitante.
2. **Comparação de Custo Puro com Mensagens Idênticas:** 
   - Com mensagens de **tamanho rigorosamente idêntico (4.877 B)**, o **RSA sustentou 15.745 ops/s**, o **Falcon-512 sustentou 5.401 ops/s**, o **ECDSA-BC sustentou 4.601 ops/s** e o **ML-DSA-87 sustentou 1.635 ops/s**.
   - As diferenças de vazão decorrem unicamente da complexidade de processamento dos laços aritméticos da verificação (NTT no Dilithium/Falcon vs Montgomery modular no RSA).

---

## 4. Experimento 3: Escalabilidade Multithread (1 a 40 Cores) e Custo de Batching

Neste hardware Xeon com 40 threads lógicas, avaliou-se a capacidade agregada das réplicas de processar verificações em paralelo com os worker pools do BFT-SMaRt.

### Teste A: Escalabilidade de 1 a 40 Threads
| Algoritmo | 1 Thread | 4 Threads | 8 Threads | 16 Threads | 20 Threads | 32 Threads | **40 Threads** | **Speedup (40T)** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | 15.548 o/s | 60.328 o/s | 107.699 o/s | 135.515 o/s | 170.418 o/s | 248.546 o/s | **302.066 o/s** | **19,43×** |
| **Falcon-512** | 5.157 o/s | 21.028 o/s | 39.163 o/s | 84.967 o/s | 100.738 o/s | 172.821 o/s | **227.260 o/s** | **44,07× (Superlinear)** |
| **ECDSA-BC** | 4.117 o/s | 20.187 o/s | 33.631 o/s | 42.657 o/s | 52.566 o/s | 83.829 o/s | **103.825 o/s** | **25,22×** |
| **ML-DSA-44** | 4.093 o/s | 18.610 o/s | 34.616 o/s | 44.730 o/s | 56.207 o/s | 89.063 o/s | **96.519 o/s** | **23,58×** |
| **ML-DSA-87** | 1.726 o/s | 7.069 o/s | 13.735 o/s | 19.752 o/s | 23.999 o/s | 34.977 o/s | **43.098 o/s** | **24,98×** |
| *ECDSA-SunEC* | 270 o/s | 843 o/s | 889 o/s | 959 o/s | 990 o/s | 1.439 o/s | 1.683 o/s | 6,24× |

### Teste B: Tempo de Bloqueio por Lote de Consenso (Batch Verification)
Mede o tempo em milissegundos ($ms$) que uma réplica despende validando um batch completo antes de avançar para a execução da aplicação:

| Algoritmo | Batch = 10 | Batch = 50 | Batch = 100 | **Batch = 500** |
| :--- | :---: | :---: | :---: | :---: |
| **RSA-2048** | 0,70 ms | 3,48 ms | 6,57 ms | **34,26 ms** |
| **Falcon-512** | 1,81 ms | 9,02 ms | 18,04 ms | **95,97 ms** |
| **ECDSA-BC** | 2,82 ms | 12,55 ms | 19,45 ms | **99,92 ms** |
| **ML-DSA-44** | 2,52 ms | 10,54 ms | 20,89 ms | **104,55 ms** |
| **ML-DSA-87** | 5,60 ms | 27,99 ms | 56,03 ms | **280,20 ms** |
| *ECDSA-SunEC* | 38,52 ms | 192,05 ms | 386,36 ms | 1.934,21 ms (1,93 s!) |

### Conclusões do Experimento 3:
1. **O Falcon-512 escala de forma impressionante:** Atingiu **227.260 verificações/s** com 40 threads (speedup de 44×). O algoritmo é altamente amigável ao cache L2/L3 e não sofre contenção de alocação de memória.
2. **O RSA rompe 300k ops/s:** Chega a **302.066 ops/s**, consolidando o teto teórico clássico.
3. **Batching Seguro:** No `ECDSA-BC`, `Falcon-512` e `ML-DSA-44`, validar um lote de 500 requisições leva apenas **~95 a 104 ms**, mantendo-se perfeitamente abaixo dos timeouts de consenso (geralmente fixados entre 1.000 ms e 2.000 ms no BFT-SMaRt).

---

## 5. Experimento 4: Impacto Criptográfico no Ciclo de View Change

Modelou-se o protocolo real de troca de liderança do BFT-SMaRt (`LCManager.java` e `Acceptor.java`), onde cada réplica gera uma `ACCEPT Proof` e uma mensagem `STOP`, e o novo líder precisa validar o quórum de $2f+1$ réplicas.

### Resultados em Quóruns Bizantinos ($N = 3f + 1$):
| Algoritmo | Tamanho do Comitê | Assinatura Réplica (Proof + STOP) | Verificação Líder (Quórum) | **Tempo Total de Bloqueio do View Change** |
| :--- | :---: | :---: | :---: | :---: |
| **ECDSA-BC** | $N=4$ ($Q=3$) | 0,40 ms | 2,01 ms | **2,41 ms** |
| **ECDSA-BC** | $N=7$ ($Q=5$) | 0,37 ms | 2,80 ms | **3,17 ms** |
| **ECDSA-BC** | $N=10$ ($Q=7$) | 0,37 ms | 3,89 ms | **4,26 ms** |
| **ML-DSA-44** | $N=4$ ($Q=3$) | 1,75 ms | 1,29 ms | **3,04 ms** |
| **ML-DSA-44** | $N=7$ ($Q=5$) | 1,49 ms | 2,11 ms | **3,60 ms** |
| **ML-DSA-44** | $N=10$ ($Q=7$) | 1,35 ms | 2,97 ms | **4,32 ms** |
| **RSA-2048** | $N=4$ ($Q=3$) | 3,48 ms | 0,45 ms | **3,93 ms** |
| **RSA-2048** | $N=7$ ($Q=5$) | 3,50 ms | 0,69 ms | **4,20 ms** |
| **RSA-2048** | $N=10$ ($Q=7$) | 3,44 ms | 0,92 ms | **4,35 ms** |
| **Falcon-512** | $N=4$ ($Q=3$) | 4,46 ms | 1,20 ms | **5,66 ms** |
| **Falcon-512** | $N=7$ ($Q=5$) | 4,24 ms | 1,94 ms | **6,17 ms** |
| **Falcon-512** | $N=10$ ($Q=7$) | 3,99 ms | 2,70 ms | **6,69 ms** |
| **ML-DSA-87** | $N=4$ ($Q=3$) | 3,06 ms | 3,42 ms | **6,48 ms** |
| **ML-DSA-87** | $N=7$ ($Q=5$) | 4,09 ms | 5,91 ms | **10,00 ms** |
| **ML-DSA-87** | $N=10$ ($Q=7$) | 3,59 ms | 8,24 ms | **11,83 ms** |
| *ECDSA-SunEC* | $N=4$ ($Q=3$) | 2,13 ms | 23,39 ms | 25,51 ms |
| *ECDSA-SunEC* | $N=7$ ($Q=5$) | 2,05 ms | 38,47 ms | 40,52 ms |
| *ECDSA-SunEC* | $N=10$ ($Q=7$) | 2,04 ms | 53,64 ms | 55,68 ms |

### Conclusões do Experimento 4:
1. **Liderança do ECDSA-BC e ML-DSA-44 no View Change:** Em virtude do tempo de assinatura extremamente ágil (0,40 ms e 1,75 ms), o `ECDSA-BC` e o `ML-DSA-44` completam a troca de liderança em apenas **2,4 ms a 4,3 ms**, superando até mesmo o RSA-2048.
2. **Escala Quorum $N=4 \to 10$:** Ao escalar para $N=10$, a validação do quórum de 7 provas adiciona apenas **~1,7 ms** no ML-DSA-44 e **~1,8 ms** no ECDSA-BC.
3. **Viabilidade PQC no View Change (Modo 0):** Todos os candidatos post-quânticos instalam uma nova visão em menos de **12 ms**, demonstrando que o uso de assinaturas post-quânticas para proteger a recuperação de consenso contra ataques quânticos é 100% viável e praticamente gratuito em relação aos timeouts normais de rede.
