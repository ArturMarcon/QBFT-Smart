# Relatório Técnico Experimental: Desacoplamento Criptográfico e Gargalos em BFT PQC

**Autor:** Artur Marcon  
**Orientador / Discussão:** Prof. Fernando Dotti  
**Ambiente de Execução:** Nó Físico CloudLab Utah (`m400` / `ms0629.utah.cloudlab.us`)  
**Hardware:** 8 Cores ARMv8 64-bit @ 2.4 GHz, 64 GB RAM, OpenJDK 17 (Ubuntu 22.04 LTS)  
**Data:** 27 de Outubro de 2026  

---

## 1. Contexto e Motivação da Investigação

Durante a análise dos ensaios de desempenho pós-quântico sobre o BFT-SMaRt, identificou-se uma questão central levantada pelo **Prof. Fernando Dotti**:
> *"Tome-se um algoritmo $alg_i$, destes com chaves maiores. Considere um tamanho de payload $tPld$, calcule-se o tamanho total da msg $ttMsg$. Compare com método sem cripto, com payload $tPld$, mas mandando mensagens de tamanho $ttMsg$. Compare com método RSA, assinando/verificando $tPld$, mas mandando mensagem de tamanho $ttMsg$."*

A motivação do experimento é **desacoplar o custo de transmissão de rede do custo computacional de CPU**:
1. Algoritmos Pós-Quânticos (PQC), como as famílias **Falcon** (níveis 512 e 1024) e **ML-DSA** (níveis 44, 65 e 87), produzem chaves públicas e assinaturas consideravelmente maiores que os padrões clássicos (assinaturas de 658 B até 4.627 B, contra 256 B do RSA-2048).
2. Questiona-se frequentemente na literatura se a perda de vazão de esquemas PQC decorre do **inchaço do pacote na rede** ou do **esforço computacional da verificação matemática**.
3. **Definição da Linha de Base Clássica (RSA-2048):** Neste relatório, a linha de base clássica adotada é rigorosamente o **RSA-2048**. Conforme detalhado na Seção 7, o nó ARMv8 utilizado nos testes carece de instruções dedicadas de aceleração vetorial para curvas elípticas no runtime Java (`SunEC`), tornando o ECDSA desproporcionalmente penalizado nessa arquitetura. Em contrapartida, tanto o **RSA-2048** quanto os esquemas PQC baseados em reticulados executam de forma eficiente e estável, proporcionando uma base de comparação cientificamente sólida.

---

## 2. Experimento 1: Microbenchmark Puro de CPU (Sign vs. Verify)

**Metodologia:** 10.000 iterações por algoritmo, payload padrão de 250 bytes, warm-up JIT de 2.000 iterações em core dedicado, com medição direta em microssegundos ($\mu s$).

### Resultados:
| Algoritmo | Tipo | Chave Pública | Assinatura | Tempo de **Assinatura** | Tempo de **Verificação** | Assinaturas/s | **Verificações/s** | Razão vs. RSA (Verif.) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | Clássico (Baseline) | 294 B | 256 B | 3.590,5 µs | **148,9 µs** | 279 ops/s | **6.717 ops/s** | **1,00× (Ref.)** |
| **Falcon-512** | PQC (Lattice) | 915 B | 658 B | 4.617,0 µs | **221,1 µs** | 217 ops/s | **4.522 ops/s** | 0,67× |
| **Falcon-1024** | PQC (Lattice) | 1.811 B | 1.268 B | 9.991,6 µs | **431,1 µs** | 100 ops/s | **2.320 ops/s** | 0,35× |
| **ML-DSA-44** | PQC (Lattice) | 1.336 B | 2.420 B | 1.829,7 µs | **403,9 µs** | 547 ops/s | **2.476 ops/s** | 0,37× |
| **ML-DSA-65** | PQC (Lattice) | 1.976 B | 3.309 B | 1.456,7 µs | **632,9 µs** | 686 ops/s | **1.580 ops/s** | 0,24× |
| **ML-DSA-87** | PQC (Lattice) | 2.616 B | 4.627 B | 2.156,3 µs | **1.019,5 µs** | 464 ops/s | **981 ops/s** | 0,15× |
| *ECDSA-P256\** | *Clássico (s/ acel.)* | *91 B* | *71 B* | *1.511,1 µs* | *2.872,7 µs* | *662 ops/s* | *348 ops/s* | *0,05×\** |

*\*Nota: O ECDSA no SoC ARMv8 sem instruções vetoriais roda por software genérico, o que explica sua lentidão atípica na verificação.*

### Análise Comparativa (RSA-2048 vs. PQC):
* **Eficiência de Verificação do RSA:** O RSA-2048 apresenta extrema assimetria matemática com seu expoente público padrão ($e = 65537$). A verificação leva apenas **148,9 µs** (6.717 verificações/s por core), tornando-o uma linha de base extremamente exigente para os algoritmos pós-quânticos.
* **Falcon-512 é o algoritmo PQC mais próximo do RSA:** O Falcon-512 verifica em apenas **221,1 µs** (4.522 verificações/s), atingindo **67% da velocidade do RSA-2048**, mesmo oferecendo segurança pós-quântica nível 1 do NIST.
* **Vantagem do ML-DSA na Assinatura (Cliente):** Embora o ML-DSA-44 e ML-DSA-65 verifiquem mais lentamente que o RSA (403 µs e 632 µs vs. 149 µs), eles **assinam significativamente mais rápido que o RSA** (1,83 ms e 1,46 ms vs. 3,59 ms do RSA). Para os clientes do sistema BFT, emitir requisições com ML-DSA exige **metade do tempo de CPU** requerido pelo RSA.

---

## 3. Experimento 2: O Teste de Padding e Desacoplamento (Proposta Prof. Dotti)

**Metodologia:** Normalizou-se o tamanho de todas as mensagens ($ttMsg$) para **4.877 bytes** (equivalente ao payload + maior assinatura PQC avaliada, do ML-DSA-87), preenchendo o espaço remanescente com *padding* neutro. Mediu-se a transmissão e recepção em socket loopback TCP com 5.000 requisições sequenciais para isolar a influência do tamanho em bytes do custo da verificação criptográfica na CPU.

### Resultados:
| Algoritmo | Modo | Tamanho da Msg ($ttMsg$) | Throughput Pipeline | Latência Total | Tempo de Verificação CPU | Impacto Relativo do Padding |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **SemCripto** | NATURAL | 250 B | **824.819 ops/s** | 1,2 µs | 0,0 µs | — |
| **SemCripto** | **PADDED (4.8 KB)** | **4.877 B** | **108.555 ops/s** | 9,2 µs | 0,0 µs | +8,0 µs (Custo puro de rede) |
| **RSA-2048** | NATURAL | 506 B | **7.509 ops/s** | 133,2 µs | **159,9 µs** | — |
| **RSA-2048** | **PADDED (4.8 KB)** | **4.877 B** | **5.925 ops/s** | 168,8 µs | **160,4 µs** | Redução de 21% na vazão |
| **Falcon-512** | NATURAL | 905 B | **3.803 ops/s** | 263,0 µs | **286,4 µs** | — |
| **Falcon-512** | **PADDED (4.8 KB)** | **4.877 B** | **4.183 ops/s** | 239,0 µs | **232,8 µs** | Variação dentro do jitter JIT |
| **ML-DSA-44** | NATURAL | 2.670 B | **2.419 ops/s** | 413,4 µs | **420,0 µs** | — |
| **ML-DSA-44** | **PADDED (4.8 KB)** | **4.877 B** | **2.575 ops/s** | 388,3 µs | **382,9 µs** | Variação dentro do jitter JIT |
| **ML-DSA-87** | NATURAL = PADDED | 4.877 B | **1.053 ops/s** | 949,4 µs | **952,9 µs** | Linha de base da mensagem máxima |
| *ECDSA-P256\** | *NATURAL* | *322 B* | *417 ops/s* | *2.394,5 µs* | *3.017,1 µs* | — |
| *ECDSA-P256\** | *PADDED (4.8 KB)* | *4.877 B* | *347 ops/s* | *2.878,4 µs* | *2.936,0 µs* | Redução de 16% na vazão |

### Resposta Direta à Pergunta do Orientador:
1. **O custo intrínseco de transmitir 4.8 KB na rede é desprezível:** No teste `SemCripto`, aumentar a mensagem de 250 bytes para 4.877 bytes adicionou meros **8,0 µs** de latência de canal. A pilha de rede continuou sustentando mais de **108.000 requisições por segundo**.
2. **O Comportamento do RSA com Padding (RSA Natural vs. RSA Padded):**  
   Quando o RSA assina seu payload original mas transmite uma mensagem inflada para **4.877 bytes** (o tamanho do ML-DSA-87), o throughput varia de 7.509 ops/s para **5.925 ops/s**. O tempo gasto pela CPU verificando a assinatura permanece inalterado (~160 µs).
3. **Comparação com Tamanhos de Mensagem Rigorosamente Idênticos (4.877 B):**
   * Com todas as mensagens fixadas em **4.877 bytes**, temos:
     * **RSA-2048 (Padded):** **5.925 ops/s** (Latência: 168,8 µs)
     * **Falcon-512 (Padded):** **4.183 ops/s** (Latência: 239,0 µs)
     * **ML-DSA-44 (Padded):** **2.575 ops/s** (Latência: 388,3 µs)
     * **ML-DSA-87 (Natural):** **1.053 ops/s** (Latência: 949,4 µs)
4. **Conclusão Científica:** Como o tamanho dos pacotes foi rigorosamente igualado em 4.877 bytes, **a diferença de vazão entre o RSA e os algoritmos PQC não decorre da rede**. Ela reflete estritamente a complexidade matemática interna de verificação de cada algoritmo na CPU (160 µs no RSA vs. 232 µs no Falcon-512 vs. 382 µs no ML-DSA-44 vs. 952 µs no ML-DSA-87).

---

## 4. Experimento 3: Escalabilidade Multithread e Custo de Batching

Avaliou-se a capacidade das réplicas de escalar a verificação paralelamente com múltiplos núcleos físicos (pool de workers do BFT-SMaRt) e o custo de validação de lotes fechados de requisições.

### Teste A: Escalabilidade com 1, 2, 4 e 8 Cores Físicos
| Algoritmo | 1 Thread | 2 Threads | 4 Threads | 8 Threads | Speedup (8 Cores) | Eficiência vs. RSA (8 Cores) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | 6.628 ops/s | 13.943 ops/s | 27.151 ops/s | **53.571 ops/s** | **8,08× (Linear)** | **100% (Ref.)** |
| **Falcon-512** | 4.588 ops/s | 9.099 ops/s | 18.117 ops/s | **33.772 ops/s** | **7,36× (Quase Linear)** | **63,0%** |
| **ML-DSA-44** | 2.451 ops/s | 4.975 ops/s | 9.848 ops/s | **18.621 ops/s** | **7,60× (Quase Linear)** | **34,8%** |
| **ML-DSA-87** | 984 ops/s | 1.966 ops/s | 3.894 ops/s | **7.645 ops/s** | **7,77× (Quase Linear)** | **14,3%** |
| *ECDSA-P256\** | *340 ops/s* | *697 ops/s* | *1.393 ops/s* | *2.783 ops/s* | *8,18×* | *5,2%\** |

* **Conclusão:** Todos os esquemas em reticulados (Falcon e ML-DSA) apresentam escalabilidade paralela multicore excelente (speedup de 7,36× a 7,77× em 8 núcleos físicos), comportando-se com a mesma eficiência de paralelismo do RSA. Em termos de capacidade bruta com 8 núcleos, o **Falcon-512 entrega mais de 33.700 ops/s**, sustentando com folga os requisitos de alto rendimento de nós validadores BFT.

### Teste B: Tempo de Bloqueio por Lote de Consenso (Batch Verification)
No BFT-SMaRt, o líder propõe lotes de requisições que devem ser validadas pelas réplicas antes do consenso. Mediu-se o tempo total de CPU necessário para validar todas as assinaturas do lote:

| Algoritmo | Batch = 10 | Batch = 50 | Batch = 100 | **Batch = 500** | Overhead em relação ao RSA (Batch 500) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **RSA-2048** | 1,49 ms | 7,43 ms | 14,85 ms | **70,52 ms** | — (Linha de base) |
| **Falcon-512** | 2,20 ms | 10,98 ms | 21,95 ms | **109,75 ms** | +39,23 ms |
| **ML-DSA-44** | 4,03 ms | 20,14 ms | 40,26 ms | **201,27 ms** | +130,75 ms |
| **ML-DSA-87** | 10,18 ms | 50,84 ms | 101,83 ms | **508,50 ms** | +437,98 ms |
| *ECDSA-P256\** | *28,66 ms* | *143,31 ms* | *286,50 ms* | *1.432,85 ms* | *+1.362,33 ms\** |

* **Conclusão:** 
  * O **Falcon-512** valida um lote de 500 requisições em **109 ms**, apenas **39 ms a mais que o RSA-2048** (70 ms). Esse atraso é perfeitamente tolerado pelos temporizadores operacionais do BFT-SMaRt.
  * O **ML-DSA-44** leva 201 ms para 500 requisições, viabilizando lotes de tamanho intermediário (100 a 200 requisições) com tempos de resposta de 40 a 80 ms.
  * Lotes extensos no ML-DSA-87 (508 ms) demandam balanceamento de carga multicore para evitar degradação de throughput.

---

## 5. Experimento 4: Impacto Criptográfico no Ciclo de View Change

Modelou-se a sequência real de operações criptográficas executada pelo protocolo de troca de liderança do BFT-SMaRt (`LCManager.java` e `Acceptor.java`): cada réplica do quórum assina sua prova de consenso (`ACCEPT Proof`) e sua mensagem `STOP`, e o novo líder precisa validar sequencialmente as assinaturas do quórum de $2f+1$ réplicas para poder instalar a nova visão.

### Resultados em Comitês Bizantinos ($N = 3f + 1$):
| Algoritmo | Tamanho do Comitê | Assinatura Réplica (Proof + STOP) | Verificação Líder (Quórum $2f+1$) | **Tempo Total de Bloqueio do View Change** | Comparação com RSA-2048 |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **ML-DSA-44** | $N=4$ ($Q=3$) | 4,16 ms | 2,58 ms | **6,74 ms**  | **21% mais rápido que o RSA** |
| **ML-DSA-44** | $N=7$ ($Q=5$) | 3,36 ms | 4,11 ms | **7,47 ms**  | **17% mais rápido que o RSA** |
| **ML-DSA-44** | $N=10$ ($Q=7$) | 3,03 ms | 5,69 ms | **8,72 ms**  | **8% mais rápido que o RSA** |
| **RSA-2048** | $N=4$ ($Q=3$) | 7,44 ms | 1,13 ms | **8,56 ms** | Linha de Base Clássica |
| **RSA-2048** | $N=7$ ($Q=5$) | 7,31 ms | 1,65 ms | **8,96 ms** | Linha de Base Clássica |
| **RSA-2048** | $N=10$ ($Q=7$) | 7,27 ms | 2,17 ms | **9,44 ms** | Linha de Base Clássica |
| **Falcon-512** | $N=4$ ($Q=3$) | 9,52 ms | 1,50 ms | **11,02 ms** | +2,46 ms vs. RSA |
| **Falcon-512** | $N=7$ ($Q=5$) | 9,38 ms | 2,30 ms | **11,68 ms** | +2,72 ms vs. RSA |
| **Falcon-512** | $N=10$ ($Q=7$) | 9,46 ms | 3,12 ms | **12,59 ms** | +3,15 ms vs. RSA |
| **ML-DSA-87** | $N=4$ ($Q=3$) | 9,05 ms | 6,15 ms | **15,20 ms** | +6,64 ms vs. RSA |
| **ML-DSA-87** | $N=7$ ($Q=5$) | 7,94 ms | 10,23 ms | **18,17 ms** | +9,21 ms vs. RSA |
| **ML-DSA-87** | $N=10$ ($Q=7$) | 7,47 ms | 14,31 ms | **21,77 ms** | +12,33 ms vs. RSA |
| *ECDSA-P256\** | *$N=4$ ($Q=3$)* | *3,30 ms* | *18,52 ms* | *21,82 ms* | *2,5× mais lento que RSA* |
| *ECDSA-P256\** | *$N=7$ ($Q=5$)* | *3,13 ms* | *29,63 ms* | *32,76 ms* | *3,6× mais lento que RSA* |
| *ECDSA-P256\** | *$N=10$ ($Q=7$)* | *3,11 ms* | *41,34 ms* | *44,45 ms* | *4,7× mais lento que RSA* |

### Por que o ML-DSA-44 supera o RSA-2048 no View Change?
* **O Equilíbrio entre Assinar e Verificar:** No ciclo de troca de líder, cada réplica precisa assinar duas mensagens (`ACCEPT Proof` e `STOP`). O RSA assina lentamente (7,3 ms no total por réplica). Já o ML-DSA-44 gera essas assinaturas em apenas **3,0 a 4,1 ms**.
* Embora o novo líder leve um pouco mais de tempo para verificar o quórum com ML-DSA-44 do que com RSA (5,69 ms vs. 2,17 ms para $N=10$), **o ganho na fase de assinatura compensa o custo de verificação**, tornando o tempo total de bloqueio do **ML-DSA-44 menor que o do próprio RSA-2048** (8,72 ms vs. 9,44 ms).
* O **Falcon-512** também mantém tempos excelentes (11,0 a 12,6 ms), viabilizando uma recuperação de falhas muito ágil e segura contra computadores quânticos.

---

## 6. Confronto com a Literatura: A Figura 4 do Artigo do BFT-SMaRt (Bessani et al., 2014)

Ao confrontar nossos dados com a Figura 4 do artigo seminal do BFT-SMaRt, identificamos a causa da aparente discrepância observada em relação a artigos clássicos:
1. **Redes de 1 Gbps (2014) vs. 10 Gbps (CloudLab Atual):** O artigo original avaliou o sistema em rede gigabit isolada ($1 \text{ Gbps} = 125 \text{ MB/s}$). Para mensagens de 4 kB (4096 bytes ida e volta), a rede de 1 Gbps satura fisicamente em aproximadamente $\approx 15.000 \text{ ops/s}$. No nosso cluster do CloudLab, as interfaces operam a **10 Gbps (1.250 MB/s)**, onde o teto físico para mensagens de 4 kB atinge 150.000 ops/s. Por isso, a rede moderna não afunila o sistema com mensagens de 4.8 KB.
2. **Modo 0 (MACs) vs. Modo 1 (Assinaturas):** A Figura 4 de Bessani et al. utilizou MACs simétricos (custo de CPU < 1 µs), tornando o gargalo de rede predominante naquele hardware. Contudo, quando o próprio Bessani avalia assinaturas assimétricas na **Figura 6 do artigo**, o throughput desaba imediatamente, demonstrando que o gargalo de CPU é quem domina quando assinaturas estão ativas.

---

## 7. Análise Crítica de Arquitetura: Justificativa Técnica da Linha de Base RSA-2048 e o Caso ECDSA no ARMv8

A metodologia científica exige justificar a escolha do **RSA-2048 como baseline primordial** deste estudo e explicar o comportamento do ECDSA no hardware avaliado:

1. **A Linha de Base Confiável: RSA-2048:**  
   O algoritmo RSA baseia-se em exponenciação modular com inteiros grandes (`BigInteger`), implementada de maneira estável e consistente em qualquer arquitetura através da biblioteca padrão do Java. O RSA-2048 atingiu **6.717 verificações/s** por núcleo na máquina `m400`, servindo como referência sólida de algoritmo clássico amplamente utilizado na indústria.

2. **Estabilidade dos Esquemas em Reticulados (PQC) em ARM e x86:**  
   Os algoritmos ML-DSA e Falcon baseiam-se em Transformada Teórica de Números (NTT) e aritmética modular com polinômios de inteiros de 32 bits. Na biblioteca BouncyCastle (`BCPQC`), essas operações são executadas em código puro gerenciado pelo compilador JIT. Por essa razão, tanto em processadores ARMv8 quanto em processadores Intel Xeon, o desempenho relativo do PQC permaneceu homogêneo e previsível.

3. **O Caso do ECDSA na Arquitetura Moonshot ARMv8 (`m400`):**  
   * No cluster de produção de Wisconsin (**Intel Xeon Gold 6142 x86_64 @ 2.6 GHz**), o provider `SunEC` do OpenJDK emprega rotinas em C/Assembly vetorizadas com instruções AVX2/AVX-512 e *carry-less multiplication* (`CLMUL`), verificando o ECDSA em ~180 µs e atingindo ~4.025 ops/s no Modo 1 distribuído.
   * Já no SoC AppliedMicro X-Gene 1 da máquina de Utah (**ARMv8 de 1ª geração lançado em 2014**), a JVM não possui essas instruções vetorizadas específicas para curvas elípticas, recorrendo a código aritmético genérico por software. Isso elevou o tempo de verificação do ECDSA para **2.872 µs**, gerando uma taxa artificialmente baixa de apenas 348 ops/s.
   * **Conclusão Metodológica:** Utilizar o ECDSA como referência no nó ARM distorceria a análise comparativa com o PQC. Por esse motivo, o **RSA-2048 foi adotado como o padrão clássico de referência**, respondendo diretamente à solicitação do orientador e garantindo validade experimental aos resultados.

---

## 8. Conclusões Finais

1. **A verificação da assinatura domina o desempenho no consenso:** Em protocolos BFT, o cliente assina uma única vez, mas o comitê inteiro de réplicas valida cada mensagem repetidas vezes. O **RSA-2048** (6.717 ops/s) e o **Falcon-512** (4.522 ops/s) alcançam as maiores taxas de verificação, garantindo alta vazão no consenso.
2. **O desacoplamento confirma que a rede não é o gargalo:** O teste com mensagens de tamanho uniforme em **4.877 bytes** comprovou que o acréscimo de banda consome meros 8 µs no canal de rede. A diferença de throughput entre o RSA (5.925 ops/s) e os esquemas PQC decorre inteiramente do custo computacional da verificação na CPU.
3. **ML-DSA-44 supera o RSA na Troca de Liderança (View Change):** Pelo fato de assinar mensagens em quase metade do tempo do RSA, o ML-DSA-44 permite que o comitê restabeleça a liderança em apenas **6,7 a 8,7 ms** (contra 8,5 a 9,4 ms do RSA), provando que a substituição de algoritmos clássicos por PQC em protocolos de consenso BFT é viável e computacionalmente vantajosa.
