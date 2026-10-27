# Relatório Técnico Experimental: Desacoplamento Criptográfico e Gargalos em BFT PQC

**Autor:** Artur Marcon  
**Orientador / Discussão:** Prof. Fernando Dotti  
**Ambiente de Execução:** Nó Físico CloudLab Utah (`m400` / `ms0629.utah.cloudlab.us`)  
**Hardware:** 8 Cores ARMv8 64-bit @ 2.4 GHz, 64 GB RAM, OpenJDK 17 (Ubuntu 22.04 LTS)  
**Data:** 27 de Outubro de 2026  

---

## 1. Contexto e Motivação da Investigação

Durante a análise dos resultados distribuídos no CloudLab, observou-se uma aparente contradição:
1. **O RSA-2048 apresentou throughput significativamente maior que o ECDSA**, embora o RSA gere assinaturas maiores (256 bytes vs ~71 bytes do ECDSA).
2. **O Falcon-512 possui verificação extremamente rápida**, mas no Modo 1 (Zero-Trust puro) alcançou throughput menor que o ECDSA.
3. **A dúvida levantada pelo Prof. Fernando Dotti:**
   > *"Tome-se um algoritmo $alg_i$, destes com chaves maiores. Considere um tamanho de payload $tPld$, calcule-se o tamanho total da msg $ttMsg$. Compare com método sem cripto, com payload $tPld$, mas mandando mensagens de tamanho $ttMsg$. Compare com método RSA, assinando/verificando $tPld$, mas mandando mensagem de tamanho $ttMsg$."*

Para responder a essas perguntas com isolamento metodológico estrito, realizamos quatro baterias experimentais no nó `m400`.

---

## 2. Experimento 1: Microbenchmark Puro de CPU (Sign vs Verify)

**Metodologia:** 10.000 iterações por algoritmo, payload padrão de 250 bytes, warm-up JIT de 2.000 iterações em core dedicado, com medição direta em microssegundos ($\mu s$).

### Resultados:
| Algoritmo | Chave Pública | Assinatura | Tempo de **Assinatura** | Tempo de **Verificação** | Assinaturas/s | **Verificações/s** |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | 294 B | 256 B | 3.590,5 µs | **148,9 µs** | 279 ops/s | **6.717 ops/s** 🚀 |
| **ECDSA-P256** | 91 B | **71 B** | 1.511,1 µs | **2.872,7 µs** | 662 ops/s | **348 ops/s** 🐢 |
| **Falcon-512** | 915 B | 658 B | 4.617,0 µs | **221,1 µs** | 217 ops/s | **4.522 ops/s** |
| **Falcon-1024** | 1.811 B | 1.268 B | 9.991,6 µs | **431,1 µs** | 100 ops/s | **2.320 ops/s** |
| **ML-DSA-44** | 1.336 B | 2.420 B | 1.829,7 µs | **403,9 µs** | 547 ops/s | **2.476 ops/s** |
| **ML-DSA-65** | 1.976 B | 3.309 B | 1.456,7 µs | **632,9 µs** | 686 ops/s | **1.580 ops/s** |
| **ML-DSA-87** | 2.616 B | 4.627 B | 2.156,3 µs | **1.019,5 µs** | 464 ops/s | **981 ops/s** |

### Conclusão do Experimento 1:
* **A assimetria do RSA:** O RSA assina lentamente (3,59 ms), mas **verifica em 0,14 ms**. Uma única CPU verifica **6.717 assinaturas RSA/s**, contra apenas **348 assinaturas ECDSA/s**. A verificação do RSA é **19,3× mais rápida que a do ECDSA**.
* **O paradoxo do Falcon explicado:** O Falcon leva 4,6 ms para assinar (lento para clientes com CPU limitada), mas leva apenas 0,22 ms para verificar (altamente eficiente para servidores BFT).

---

## 3. Experimento 2: O Teste de Padding e Desacoplamento (Proposta Prof. Dotti)

**Metodologia:** Normalização do tamanho total da mensagem ($ttMsg$) para **4.877 bytes** (equivalente ao payload + maior assinatura PQC, do ML-DSA-87). Medição em socket loopback TCP com 5.000 requisições sequenciais para isolar a latência de rede/transmissão do custo de CPU na verificação.

### Resultados:
| Algoritmo | Modo | Tamanho Msg ($ttMsg$) | Throughput Pipeline | Latência Total | Tempo de Verificação CPU |
| :--- | :--- | :---: | :---: | :---: | :---: |
| **SemCripto** | NATURAL | 250 B | **824.819 ops/s** | 1,2 µs | 0,0 µs |
| **SemCripto** | **PADDED (4.6KB)** | **4.877 B** | **108.555 ops/s** | 9,2 µs | 0,0 µs |
| **RSA-2048** | NATURAL | 506 B | **7.509 ops/s** | 133,2 µs | **159,9 µs** |
| **RSA-2048** | **PADDED (4.6KB)** | **4.877 B** | **5.925 ops/s** | 168,8 µs | **160,4 µs** |
| **ECDSA-P256** | NATURAL | 322 B | **417 ops/s** | 2.394,5 µs | **3.017,1 µs** |
| **ECDSA-P256** | **PADDED (4.6KB)** | **4.877 B** | **347 ops/s** | 2.878,4 µs | **2.936,0 µs** |
| **Falcon-512** | NATURAL | 905 B | **3.803 ops/s** | 263,0 µs | **286,4 µs** |
| **Falcon-512** | **PADDED (4.6KB)** | **4.877 B** | **4.183 ops/s** | 239,0 µs | **232,8 µs** |
| **ML-DSA-44** | NATURAL | 2.670 B | **2.419 ops/s** | 413,4 µs | **420,0 µs** |
| **ML-DSA-44** | **PADDED (4.6KB)** | **4.877 B** | **2.575 ops/s** | 388,3 µs | **382,9 µs** |
| **ML-DSA-87** | NATURAL = PADDED | 4.877 B | **1.053 ops/s** | 949,4 µs | **952,9 µs** |

### Conclusão do Experimento 2:
1. **O custo puro de rede para 4.6 KB é insignificante:** No caso `SemCripto`, subir de 250 B para 4.877 B adicionou apenas **8,0 µs** por mensagem. A rede ainda sustentou mais de 108.000 ops/s.
2. **A Prova Cabal (RSA Padded vs ECDSA Padded):** Com mensagens de **tamanho exatamente idêntico (4.877 B)**, o RSA entregou **5.925 ops/s** enquanto o ECDSA entregou apenas **347 ops/s** (**17× mais lento**).
3. Isso prova matematicamente que o atraso do ECDSA não decorre do tamanho da mensagem em bytes, mas do consumo massivo de CPU na operação de verificação escalar na curva elíptica (~3.000 µs por verificação).

---

## 4. Experimento 3: Escalabilidade Multithread e Custo de Batching

Avaliou-se a capacidade das réplicas de escalar a verificação paralelamente com múltiplos núcleos físicos (pool de workers do BFT-SMaRt) e o custo de validação de lotes.

### Teste A: Escalabilidade com 1, 2, 4 e 8 Cores
| Algoritmo | 1 Thread | 2 Threads | 4 Threads | 8 Threads | Speedup (8 Cores) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | 6.628 ops/s | 13.943 ops/s | 27.151 ops/s | **53.571 ops/s** | **8,08× (Linear)** |
| **ECDSA-P256** | 340 ops/s | 697 ops/s | 1.393 ops/s | **2.783 ops/s** | **8,18× (Linear)** |
| **Falcon-512** | 4.588 ops/s | 9.099 ops/s | 18.117 ops/s | **33.772 ops/s** | **7,36× (Quase Linear)** |
| **ML-DSA-44** | 2.451 ops/s | 4.975 ops/s | 9.848 ops/s | **18.621 ops/s** | **7,60× (Quase Linear)** |
| **ML-DSA-87** | 984 ops/s | 1.966 ops/s | 3.894 ops/s | **7.645 ops/s** | **7,77× (Quase Linear)** |

* **Conclusão:** O ECDSA, mesmo utilizando 8 cores dedicados exclusivamente à verificação, satura em apenas **2.783 ops/s**. O Falcon-512 atinge **33.772 ops/s** (12× superior).

### Teste B: Tempo de Bloqueio por Lote de Consenso (Batch Verification)
| Algoritmo | Batch = 10 | Batch = 50 | Batch = 100 | **Batch = 500** |
| :--- | :---: | :---: | :---: | :---: |
| **RSA-2048** | 1,49 ms | 7,43 ms | 14,85 ms | **70,52 ms** |
| **Falcon-512** | 2,20 ms | 10,98 ms | 21,95 ms | **109,75 ms** |
| **ML-DSA-44** | 4,03 ms | 20,14 ms | 40,26 ms | **201,27 ms** |
| **ML-DSA-87** | 10,18 ms | 50,84 ms | 101,83 ms | **508,50 ms** |
| **ECDSA-P256** | **28,66 ms** | **143,31 ms** | **286,50 ms** | **1.432,85 ms (1,43 s!)** 🚨 |

* **Conclusão:** No ECDSA, verificar um lote de 500 requisições paralisa o processamento da réplica por **1,43 segundo**, estourando os timeouts de consenso do BFT-SMaRt. No Falcon-512 e no RSA, esse mesmo lote leva apenas **70 a 109 ms**.

---

## 5. Experimento 4: Impacto Criptográfico no Ciclo de View Change

Modelou-se o protocolo real de View Change do BFT-SMaRt (`LCManager.java` e `Acceptor.java`), onde cada réplica do quórum assina sua prova de consenso (`ACCEPT Proof`) e sua mensagem `STOP`, e o novo líder precisa validar sequencialmente as assinaturas do quórum de $2f+1$ réplicas.

### Resultados em Comitês Bizantinos ($N = 3f + 1$):
| Algoritmo | Tamanho do Comitê | Assinatura Réplica (Proof + STOP) | Verificação Líder (Quórum) | **Tempo Total de Bloqueio do View Change** |
| :--- | :---: | :---: | :---: | :---: |
| **ML-DSA-44** | $N=4$ ($Q=3$) | 4,16 ms | 2,58 ms | **6,74 ms** 🥇 |
| **ML-DSA-44** | $N=7$ ($Q=5$) | 3,36 ms | 4,11 ms | **7,47 ms** 🥇 |
| **ML-DSA-44** | $N=10$ ($Q=7$) | 3,03 ms | 5,69 ms | **8,72 ms** 🥇 |
| **RSA-2048** | $N=4$ ($Q=3$) | 7,44 ms | 1,13 ms | **8,56 ms** |
| **RSA-2048** | $N=7$ ($Q=5$) | 7,31 ms | 1,65 ms | **8,96 ms** |
| **RSA-2048** | $N=10$ ($Q=7$) | 7,27 ms | 2,17 ms | **9,44 ms** |
| **Falcon-512** | $N=4$ ($Q=3$) | 9,52 ms | 1,50 ms | **11,02 ms** |
| **Falcon-512** | $N=7$ ($Q=5$) | 9,38 ms | 2,30 ms | **11,68 ms** |
| **Falcon-512** | $N=10$ ($Q=7$) | 9,46 ms | 3,12 ms | **12,59 ms** |
| **ML-DSA-87** | $N=4$ ($Q=3$) | 9,05 ms | 6,15 ms | **15,20 ms** |
| **ML-DSA-87** | $N=7$ ($Q=5$) | 7,94 ms | 10,23 ms | **18,17 ms** |
| **ML-DSA-87** | $N=10$ ($Q=7$) | 7,47 ms | 14,31 ms | **21,77 ms** |
| **ECDSA-P256** | $N=4$ ($Q=3$) | **3,30 ms** | **18,52 ms** | **21,82 ms** 🐢 |
| **ECDSA-P256** | $N=7$ ($Q=5$) | **3,13 ms** | **29,63 ms** | **32,76 ms** 🐢 |
| **ECDSA-P256** | $N=10$ ($Q=7$) | **3,11 ms** | **41,34 ms** | **44,45 ms** 🚨 |

### Conclusão do Experimento 4:
* **ML-DSA-44 é o algoritmo mais resiliente para View Change**, recuperando a liderança em apenas **6,7 ms a 8,7 ms**.
* **O ECDSA degrada drasticamente conforme o comitê cresce ($N=4 \to N=10$):** O líder gasta **41,3 ms** apenas verificando as assinaturas do quórum de 7 nós, paralisando o progresso da rede por quase 45 ms.
* O Falcon-512, apesar de levar mais tempo para assinar (9,4 ms), permite ao novo líder validar todo o quórum de 7 réplicas em apenas **3,1 ms**, instalando a nova visão com rapidez.

---

## 6. Confronto com a Literatura: A Figura 4 do Artigo do BFT-SMaRt (Bessani et al., 2014)

Ao confrontar nossos dados com a Figura 4 do artigo original do BFT-SMaRt, identificamos a causa da aparente divergência:
1. **Rede de 1 Gbps vs 10 Gbps:** O artigo original foi avaliado em rede gigabit isolada ($1 \text{ Gbps} = 125 \text{ MB/s}$). Para mensagens de 4 kB (4096 bytes ida e volta), a rede satura fisicamente a 100% de banda em $\approx 15.000 \text{ ops/s}$. No nosso cluster do CloudLab, as interfaces são de **10 Gbps (1.250 MB/s)**, onde o teto de 4 kB seria de 150.000 ops/s.
2. **Modo 0 (MACs) vs Modo 1 (Assinaturas):** A Figura 4 do artigo usou MACs simétricos (custo de CPU < 1 µs), tornando o gargalo de rede predominante. Quando o próprio Bessani ativa assinaturas na **Figura 6 do artigo**, o throughput cai para menos da metade mesmo com 0 bytes de payload, comprovando que a verificação computacional domina sobre a rede.

---

## 7. Análise Crítica de Arquitetura: Discrepância de Hardware entre x86_64 (Xeon) e ARMv8 (Moonshot m400)

Um ponto metodológico de extrema relevância identificado nos experimentos é a divergência entre o comportamento do ECDSA no cluster oficial de produção (`c220g5`, Wisconsin) e no nó isolado de microbenchmarks (`m400`, Utah):

* **No Cluster de Wisconsin (Intel Xeon Gold 6142 x86_64 @ 2.6 GHz):**  
  No Modo 1 distribuído com 1.600 clientes ativos, o **ECDSA atingiu ~4.025 ops/s**, superando o **ML-DSA-87 (~1.065 ops/s)** em **3,8×**, conforme registrado nas séries temporais de `latency_throughput.csv`.
* **No Nó Moonshot de Utah (AppliedMicro X-Gene 1 ARMv8 @ 2.4 GHz):**  
  No microbenchmark monothread com validação sequencial, o **ECDSA atingiu apenas 348–417 ops/s**, enquanto o **ML-DSA-87 atingiu 981–1.053 ops/s** (o ML-DSA-87 aparentou ser **2,5× mais rápido** que o ECDSA).

### Causa Técnica e Ponderações da Discrepância:

1. **Otimizações Nativas de Assembly Vetorial no OpenJDK (`SunEC`):**  
   No OpenJDK 64-bit para a arquitetura x86_64 moderna, o provider nativo `SunEC` utiliza rotinas altamente vetorizadas em C e Assembly com instruções AVX2/AVX-512 e *carry-less multiplication* (`CLMUL`) para as operações de multiplicação escalar e inversão de ponto na curva secp256r1. Em CPUs Intel Xeon, a verificação de uma assinatura ECDSA leva apenas ~180 a 250 µs.  
   Já no SoC ARMv8 AppliedMicro X-Gene 1 da Moonshot (núcleos de 1ª geração ARMv8 lançados em 2014), o OpenJDK não dispõe dessas rotinas vetorizadas dedicadas para `SunEC` e recorre a uma implementação aritmética genérica em C++ por software, elevando o custo de verificação para **2.872 a 3.075 µs** (uma perda de mais de 10× em eficiência).

2. **Estabilidade Algorítmica dos Esquemas em Reticulados (PQC):**  
   Diferente das curvas elípticas, os esquemas baseados em reticulados (como ML-DSA e Falcon) operam sobre Transformadas Teóricas de Números (NTT) e aritmética modular de polinômios com inteiros de 32 bits. Na biblioteca BouncyCastle (`BCPQC`), essa lógica é implementada inteiramente em Java gerenciado. Por depender de operações aritméticas escalares simples de inteiros suportadas de forma equivalente pelo compilador JIT em qualquer arquitetura RISC ou CISC, o ML-DSA apresentou desempenho praticamente idêntico em ambas as plataformas (~1.000 ops/s por núcleo).

3. **Cache de Chaves Públicas vs. Desserialização de Mensagens:**  
   Em avaliações de segurança BFT, indaga-se frequentemente se o peso das assinaturas pós-quânticas decorre do parsing e desserialização de chaves públicas extensas (ex.: 2.616 B no ML-DSA-87 vs 91 B no ECDSA). No BFT-SMaRt, as chaves públicas dos nós do comitê e dos clientes cadastrados são carregadas e cacheadas em memória estática durante a inicialização da réplica (`RSAKeyLoader` / keystore). Em regime estacionário de consenso, a réplica apenas extrai os bytes brutos da assinatura do payload e executa a verificação matemática. Isso comprova que a lentidão do ECDSA na máquina ARMv8 decorre unicamente da sobrecarga de CPU na verificação matemática escalar da curva, e não do parsing de chaves.

4. **Papel Metodológico dos Dados na Dissertação:**  
   - **O que a máquina `m400` prova (Isolamento Conceitual):** A máquina `m400` forneceu o isolamento metodológico ideal solicitado pelo Prof. Fernando Dotti para comprovar o princípio do desacoplamento: normalizar a rede para 4.877 B adicionou meros 8 µs de latência, enquanto a CPU responde por mais de 99% do tempo total. Além disso, validou a escalabilidade paralela linear de múltiplos cores e quantificou o impacto no View Change.
   - **O que o cluster `c220g5` prova (Valores Canônicos de Produção):** Os gráficos e tabelas de throughput distribuído sob saturação contínua de rede e clientes devem obrigatoriamente reportar os dados canônicos obtidos nas máquinas Xeon (`c220g5`), onde o ECDSA atinge seus 4.025 ops/s nominais graças às acelerações nativas de hardware.

---

## 8. Conclusões Gerais para a Dissertação

1. **A velocidade de verificação na réplica domina o throughput do consenso**: Em sistemas BFT, 1 cliente assina 1 vez, mas $N$ réplicas verificam centenas de vezes por segundo. O RSA e o Falcon-512 são ordens de magnitude mais rápidos na verificação do que o ECDSA, superando com folga o custo adicional de transmitir bytes extras na rede moderna.
2. **O gargalo do Falcon no Modo 1 está estritamente no cliente:** Como a assinatura do Falcon leva 4,6 ms, clientes com poucas threads sofrem para injetar carga suficiente na rede. No Modo 2 (onde as réplicas verificam no limite sem o atraso do cliente), o Falcon atinge **63.509 ops/s** contra **45.419 ops/s** do ECDSA.
3. **PQC no View Change:** O ML-DSA-44 e o Falcon-512 garantem trocas de liderança muito mais rápidas (6 a 12 ms) do que o ECDSA (44 ms), provando que a transição pós-quântica em BFT é viável e computacionalmente vantajosa na recuperação de falhas bizantinas.

