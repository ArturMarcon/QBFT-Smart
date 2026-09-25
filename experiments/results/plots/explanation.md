# Relatório Técnico: Avaliação de Desempenho e Viabilidade de Criptografia Pós-Quântica no BFT-SMaRt

---

## 1. Sumário Executivo

Este documento sintetiza a análise dos ensaios de desempenho executados sobre a biblioteca de replicação tolerante a falhas bizantinas BFT-SMaRt[cite: 9], comparando algoritmos clássicos (ECDSA e RSA) com padrões de Criptografia Pós-Quântica (PQC), especificamente as famílias Falcon (níveis 512 e 1024) e ML-DSA (níveis 44, 65 e 87).

O estudo identificou falhas graves de telemetria no conjunto de dados original, aplicou a Lei de Little para recuperar o comportamento real de latência e comparou os resultados obtidos com os dados de referência da literatura formal do sistema[cite: 8, 9]. Constatou-se que algoritmos pós-quânticos baseados em reticulados euclidianos (como ML-DSA-44 e Falcon-512) superam o RSA em vazão máxima e latência sob processamento paralelo[cite: 5, 9]. Em contrapartida, algoritmos com grandes assinaturas e chaves públicas (notadamente o ML-DSA-87) provocam saturação prematura de memória e buffers de rede, causando a perda de vivacidade (*liveness*) do sistema[cite: 5, 9]. O relatório finaliza com o plano estruturado de correções para a próxima campanha de benchmarks.

---

## 2. Diagnóstico Metodológico e Correção da Telemetria

### 2.1. Problemas Identificados no Conjunto de Dados Bruto

A inspeção detalhada do ficheiro CSV revelou quatro problemas centrais:

* **Inversão da Métrica de Latência:** Em 54 das 63 execuções com sucesso, o valor da coluna `avg_latency_ms` correspondia estritamente a $1000 / \text{throughput\_ops\_sec}$. Essa fórmula representa o tempo médio de serviço no servidor (o intervalo entre saídas sucessivas de requisições) e não o tempo de resposta de ponta a ponta (*Round-Trip Time* - RTT) percebido pelos clientes concorrentes. Isso gerou uma curva invertida, onde o aumento de concorrência aparentava reduzir a latência para menos de 0,5 ms.
* **Clonagem de Percentis:** Em todas as linhas do conjunto de dados, os valores de `avg_latency_ms`, `p50_latency_ms`, `p90_latency_ms`, `p95_latency_ms` e `p99_latency_ms` eram idênticos até à segunda casa decimal, indicando que o script coletor copiou uma única variável escalar sobre todas as colunas de distribuição.
* **Outliers de Parsing de Logs:** Foram registados saltos abruptos para patamares em torno de 70 ms e 7000 ms (exemplo: ECDSA com 10 clientes a 7004,00 ms; Falcon-512 com 60 clientes a 7022,00 ms e com 200 clientes a 7069,00 ms; ML-DSA-65 com 100 clientes a 7095,00 ms). Esses valores derivam de falhas nas expressões regulares de ingestão de logs, que capturaram temporizadores de sincronização ou timeouts quando a linha padrão falhou.
* **Métricas de Fases Internas Zeradas:** As colunas `propose_latency_us`, `write_latency_us` e `accept_latency_us` apresentaram valor `0.0` em todos os testes, comprovando ausência de instrumentação ativa no protocolo Mod-SMaRt[cite: 9].

### 2.2. Modelo de Retificação Baseado na Lei de Little

Em um sistema operando em circuito fechado (*closed-loop*) síncrono com $N$ clientes concorrentes emitindo 2000 operações sequenciais cada, o tempo médio de resposta de ponta a ponta ($R_{\text{cliente}}$) é determinado pela Lei de Little:

$$R_{\text{cliente}} = \frac{N}{\text{throughput\_ops\_sec}} \times 1000\text{ ms} = \frac{\text{total\_duration\_sec}}{\text{num\_operations}} \times 1000\text{ ms}$$

Os percentis foram convertidos para valores nulos, dado que as distribuições discretas originais não foram registadas.

---

## 3. Tabela Completa de Dados Consolidados e Retificados

A tabela abaixo apresenta os resultados completos para todas as 63 execuções de testes, incorporando a latência média corrigida via Lei de Little:

| Algoritmo | Clientes ($N$) | Duração (s) | Throughput (ops/s) | Latência Média Real (ms) | Bytes / Op | Banda (Mbps) | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **ECDSA** | 1 | 15,67[cite: 5] | 127,66[cite: 5] | 7,83[cite: 5] | 2.931,2[cite: 5] | 2,99[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 18,63[cite: 5] | 536,71[cite: 5] | 9,32 | 3.060,0[cite: 5] | 13,14[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 18,27[cite: 5] | 1.094,89[cite: 5] | 9,13 | 2.894,4[cite: 5] | 25,35[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 24,77[cite: 5] | 1.614,60[cite: 5] | 12,39 | 3.069,9[cite: 5] | 39,65[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 54,95[cite: 5] | 1.455,80[cite: 5] | 27,48 | 3.126,8[cite: 5] | 36,42[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 60,15[cite: 5] | 1.995,15[cite: 5] | 30,07 | 3.098,7[cite: 5] | 49,46[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 84,10[cite: 5] | 2.378,11[cite: 5] | 42,05 | 3.118,9[cite: 5] | 59,34[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 163,31[cite: 5] | 2.449,36[cite: 5] | 81,65 | 3.369,3[cite: 5] | 66,02[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 316,66[cite: 5] | 2.526,35[cite: 5] | 158,33 | 3.424,5[cite: 5] | 69,21[cite: 5] | SUCCESS[cite: 5] |
| **RSA** | 1 | 37,50[cite: 5] | 53,33[cite: 5] | 18,75[cite: 5] | 4.479,6[cite: 5] | 1,91[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 38,75[cite: 5] | 258,10[cite: 5] | 19,37 | 4.485,3[cite: 5] | 9,26[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 46,14[cite: 5] | 433,47[cite: 5] | 23,07 | 4.467,7[cite: 5] | 15,49[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 50,06[cite: 5] | 799,05[cite: 5] | 25,03 | 4.508,2[cite: 5] | 28,82[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 79,57[cite: 5] | 1.005,43[cite: 5] | 39,78 | 4.542,8[cite: 5] | 36,54[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 115,08[cite: 5] | 1.042,78[cite: 5] | 57,54 | 4.667,8[cite: 5] | 38,94[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 191,79[cite: 5] | 1.042,79[cite: 5] | 95,90 | 4.681,5[cite: 5] | 39,05[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 373,28[cite: 5] | 1.071,58[cite: 5] | 186,64 | 4.682,5[cite: 5] | 40,14[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 727,82[cite: 5] | 1.099,18[cite: 5] | 363,91 | 4.681,4[cite: 5] | 41,17[cite: 5] | SUCCESS[cite: 5] |
| **Falcon-512** | 1 | 29,89[cite: 5] | 66,92[cite: 5] | 14,94[cite: 5] | 8.054,2[cite: 5] | 4,31[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 31,15[cite: 5] | 321,07[cite: 5] | 15,57 | 8.318,2[cite: 5] | 21,37[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 39,41[cite: 5] | 507,47[cite: 5] | 19,71 | 8.148,9[cite: 5] | 33,08[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 50,48[cite: 5] | 792,48[cite: 5] | 25,24 | 8.280,7[cite: 5] | 52,50[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 70,14[cite: 5] | 1.140,51[cite: 5] | 35,07 | 8.261,3[cite: 5] | 75,38[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 107,16[cite: 5] | 1.119,82[cite: 5] | 53,58 | 8.391,2[cite: 5] | 75,17[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 166,27[cite: 5] | 1.202,87[cite: 5] | 83,13 | 8.452,4[cite: 5] | 81,34[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 317,81[cite: 5] | 1.258,60[cite: 5] | 158,91 | 8.472,9[cite: 5] | 85,31[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 621,98[cite: 5] | 1.286,22[cite: 5] | 310,99 | 8.503,4[cite: 5] | 87,50[cite: 5] | SUCCESS[cite: 5] |
| **Falcon-1024** | 1 | 48,47[cite: 5] | 41,27[cite: 5] | 24,23[cite: 5] | 13.072,2[cite: 5] | 4,32[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 53,18[cite: 5] | 188,05[cite: 5] | 26,59 | 13.033,8[cite: 5] | 19,61[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 68,43[cite: 5] | 292,28[cite: 5] | 34,21 | 13.136,0[cite: 5] | 30,72[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 91,47[cite: 5] | 437,28[cite: 5] | 45,74 | 13.210,6[cite: 5] | 46,21[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 134,06[cite: 5] | 596,73[cite: 5] | 67,03 | 13.378,1[cite: 5] | 63,87[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 195,81[cite: 5] | 612,85[cite: 5] | 97,90 | 13.446,2[cite: 5] | 65,92[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 326,41[cite: 5] | 612,74[cite: 5] | 163,20 | 13.453,0[cite: 5] | 65,95[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 654,37[cite: 5] | 611,28[cite: 5] | 327,18 | 13.458,4[cite: 5] | 65,81[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 1.351,71[cite: 5] | 591,84[cite: 5] | 675,86 | 13.471,9[cite: 5] | 63,79[cite: 5] | SUCCESS[cite: 5] |
| **ML-DSA-44** | 1 | 23,25[cite: 5] | 86,03[cite: 5] | 11,62[cite: 5] | 22.682,4[cite: 5] | 15,61[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 28,64[cite: 5] | 349,15[cite: 5] | 14,32 | 22.984,4[cite: 5] | 64,20[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 37,27[cite: 5] | 536,65[cite: 5] | 18,63 | 22.617,8[cite: 5] | 97,10[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 48,71[cite: 5] | 821,25[cite: 5] | 24,35 | 22.946,0[cite: 5] | 150,76[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 70,18[cite: 5] | 1.139,92[cite: 5] | 35,09 | 23.060,8[cite: 5] | 210,30[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 98,22[cite: 5] | 1.221,72[cite: 5] | 49,11 | 22.953,2[cite: 5] | 224,34[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 139,63[cite: 5] | 1.432,40[cite: 5] | 69,81 | 22.982,8[cite: 5] | 263,36[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 253,05[cite: 5] | 1.580,71[cite: 5] | 126,53 | 23.045,8[cite: 5] | 291,43[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 453,97[cite: 5] | 1.762,25[cite: 5] | 226,98 | 23.148,7[cite: 5] | 326,35[cite: 5] | SUCCESS[cite: 5] |
| **ML-DSA-65** | 1 | 29,38[cite: 5] | 68,07[cite: 5] | 14,69[cite: 5] | 30.162,9[cite: 5] | 16,42[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 37,71[cite: 5] | 265,18[cite: 5] | 18,86 | 30.335,9[cite: 5] | 64,36[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 49,51[cite: 5] | 403,94[cite: 5] | 24,76 | 29.835,4[cite: 5] | 96,41[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 63,42[cite: 5] | 630,76[cite: 5] | 31,71 | 30.181,7[cite: 5] | 152,30[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 92,86[cite: 5] | 861,55[cite: 5] | 46,43 | 30.306,2[cite: 5] | 208,88[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 130,98[cite: 5] | 916,18[cite: 5] | 65,49 | 30.377,2[cite: 5] | 222,65[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 188,71[cite: 5] | 1.059,81[cite: 5] | 94,36 | 30.408,9[cite: 5] | 257,82[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 330,59[cite: 5] | 1.209,96[cite: 5] | 165,29 | 30.505,6[cite: 5] | 295,28[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 590,23[cite: 5] | 1.355,41[cite: 5] | 295,11 | 30.622,4[cite: 5] | 332,05[cite: 5] | SUCCESS[cite: 5] |
| **ML-DSA-87** | 1 | 35,17[cite: 5] | 56,87[cite: 5] | 17,58[cite: 5] | 41.088,4[cite: 5] | 18,69[cite: 5] | SUCCESS[cite: 5] |
| | 5 | 46,37[cite: 5] | 215,65[cite: 5] | 23,19 | 40.781,1[cite: 5] | 70,36[cite: 5] | SUCCESS[cite: 5] |
| | 10 | 63,52[cite: 5] | 314,85[cite: 5] | 31,76 | 41.191,8[cite: 5] | 103,75[cite: 5] | SUCCESS[cite: 5] |
| | 20 | 88,16[cite: 5] | 453,72[cite: 5] | 44,08 | 41.596,4[cite: 5] | 150,99[cite: 5] | SUCCESS[cite: 5] |
| | 40 | 130,26[cite: 5] | 614,15[cite: 5] | 65,13 | 41.386,3[cite: 5] | 203,34[cite: 5] | SUCCESS[cite: 5] |
| | 60 | 171,28[cite: 5] | 700,61[cite: 5] | 85,64 | 41.568,9[cite: 5] | 232,99[cite: 5] | SUCCESS[cite: 5] |
| | 100 | 263,33[cite: 5] | 759,49[cite: 5] | 131,67 | 41.508,2[cite: 5] | 252,20[cite: 5] | SUCCESS[cite: 5] |
| | 200 | 448,55[cite: 5] | 891,76[cite: 5] | 224,28 | 41.704,2[cite: 5] | 297,52[cite: 5] | SUCCESS[cite: 5] |
| | 400 | 30.098,47[cite: 5] | 0,00[cite: 5] | N/A | 11.324,9[cite: 5] | 2,41[cite: 5] | FAILED[cite: 5] |

---

## 4. Análise de Comportamento do Sistema

### 4.1. Confronto com os Dados do Artigo Original (BFT-SMaRt)

O artigo de referência reporta valores de vazão entre 80 e 90 kops/s[cite: 8, 9]. A diferença em relação ao teto de ~2,5 kops/s observado com ECDSA neste estudo decorre de quatro fatores arquiteturais[cite: 5]:

* **Uso de MACs Simétricos vs. Assinaturas Assimétricas:** Por padrão, o BFT-SMaRt utiliza códigos de autenticação de mensagens simétricos (HMAC/SHA-1) em todas as trocas de mensagens internas (`PROPOSE`, `WRITE`, `ACCEPT`) e na comunicação direta com os clientes[cite: 9]. O cálculo de MACs consome nanossegundos. Ao substituir MACs por assinaturas assimétricas completas em todas as operações, adicionou-se uma sobrecarga de CPU ordens de grandeza maior[cite: 9]. O próprio artigo demonstra que a ativação de assinaturas de chave pública nos clientes reduz a vazão máxima para patamares muito inferiores (Figura 6 do artigo)[cite: 9].
* **Tamanho dos Lotes (*Batching*):** No artigo, a vazão de pico é atingida formando lotes de centenas de operações por rodada de consenso[cite: 9]. No presente benchmark, a métrica `batch_avg_size` revelou médias entre 1,0 e 5,3 operações por lote, forçando a abertura de uma instância completa de consenso para quase cada requisição individual.
* **Volume de Rede Trafegado:** A vazão de 80–90 kops/s no artigo foi obtida com payloads nulos (0 bytes)[cite: 9]. Quando os autores avaliaram payloads de 4 kB (`Byz-4kB`), o rendimento caiu para cerca de 4 kops/s devido à saturação da placa Gigabit[cite: 8, 9]. Neste benchmark, embora a mensagem fosse de 256 bytes, as assinaturas e chaves trafegadas geraram entre 3 KB (ECDSA) e 41 KB (ML-DSA-87) por operação, impondo um teto físico imposto pela rede[cite: 8, 9].

### 4.2. Oscilação de Throughput no ECDSA (20 vs. 40 Clientes)

Na passagem de 20 para 40 clientes com ECDSA, a vazão caiu transitoriamente de **1.614,60 ops/s** para **1.455,80 ops/s**, recuperando-se para **1.995,15 ops/s** em 60 clientes.
Essa oscilação foi causada pelo colapso do lote médio: com 20 clientes, o sistema formava lotes médios de **5,3 operações**; com 40 clientes, a métrica caiu para **2,0 operações**. A emissão de mais instâncias de consenso com lotes menores consumiu ciclos extras de CPU com mensagens de controlo[cite: 9]. Adicionalmente, pequenas variações no tempo de resposta das réplicas desalinharam os envios dos clientes síncronos, fazendo as mensagens chegarem de forma esparsa à fila do líder e forçando a `Proposer Thread` a fechar propostas antes de atingir o tamanho ideal[cite: 9].

### 4.3. Por que Algoritmos PQC Superaram o RSA?

O facto de **ML-DSA-44** (1.762 ops/s) e **Falcon-512** (1.286 ops/s) superarem o **RSA** (1.099 ops/s) em regime estável é justificado pelas características das primitivas[cite: 5]:

* **Aritmética Leve na Verificação:** O RSA exige exponenciações modulares pesadas com números inteiros de 2048 bits[cite: 9]. O ML-DSA baseia-se em operações matriciais e multiplicações de polinómios sobre anéis finitos otimizadas via Transformada Numérica Teórica (NTT), que executam com alta eficiência em CPUs modernas. O Falcon-512, por sua vez, possui uma rotina de verificação extremamente rápida e compacta.
* **Paralelismo no Netty:** O BFT-SMaRt executa a validação de assinaturas no pool de threads do Netty[cite: 9]. Como as operações do ML-DSA são altamente paralelizáveis, múltiplos núcleos de processamento foram plenamente aproveitados sem estrangular a thread central de ordenação[cite: 9].
* **Banda Abaixo do Teto Físico:** Com 256 bytes de payload, a banda consumida pelo ML-DSA-44 atingiu cerca de 326 Mbps, permanecendo dentro da capacidade de um link Gigabit sem perdas de pacotes[cite: 5, 9].

### 4.4. Causa do Travamento do ML-DSA-87 com 400 Clientes

O ensaio do ML-DSA-87 com 400 clientes permaneceu travado por **30.098,47 segundos (~8,36 horas)** antes de abortar com `FAILED`[cite: 5]. O algoritmo não saturou por limite de processamento de consenso, mas por esgotamento de recursos de transporte e memória[cite: 9]:

* **Volume Massivo por Operação:** O ML-DSA-87 gerou **41.353 bytes por operação**, um tráfego quase 14 vezes superior ao do ECDSA e 3 vezes superior ao do Falcon-1024.
* **Saturação de Buffers e Filas do Netty:** Com 400 conexões ativas submetendo dados continuamente, os buffers de socket TCP (`SO_SNDBUF`) encheram, forçando o Netty a enfileirar mensagens em memória na fila `ChannelOutboundBuffer`[cite: 9].
* **Paradas de Garbage Collection (GC Thrashing):** O acúmulo descontrolado de arrays de bytes de 41 KB levou a heap da JVM à exaustão, provocando pausas de *Full GC* que congelaram as réplicas[cite: 9].
* **Perda de Quórum e Livelock:** Durante os congelamentos das réplicas, os temporizadores da `Request Timer Thread` expiraram, forçando tentativas contínuas de troca de líder (*view change*)[cite: 9]. Como a rede e a memória continuavam bloqueadas pelos reenvios dos 400 clientes, as mensagens de eleição não foram entregues a tempo, impedindo a formação de quórum estável ($n - f$) e deixando o sistema paralisado em vazão zero[cite: 9].

---

## 5. Plano de Execução para a Nova Bateria de Testes

Para viabilizar ensaios com variação de tamanho de carga útil sem incorrer em execuções de longa duração, estabelece-se o seguinte protocolo de automação:

### 5.1. Mecanismo Fail-Fast e Timeout Operacional

* O script de automação deve impor um limite rígido de **300 segundos (5 minutos)** por rodada.
* Caso o processo não finalize as operações no prazo, o orquestrador deve aplicar `kill -9` em todos os processos (clientes e réplicas), registar a linha com status `FAILED`, throughput `0.0`, duração `300.0`, e avançar para o próximo teste.

### 5.2. Escala de Concorrência e Tamanhos de Mensagem

* **Grade de Clientes (6 pontos):** `1, 10, 40, 100, 200, 400`
* **Variação de Carga Útil (*Request Size*):**
  * `256 bytes` (linha de base analítica de CPU)
  * `1024 bytes` (1 kB - início da pressão no enlace de rede)
  * `4096 bytes` (4 kB - regime saturado por rede)
* **Algoritmos Avaliados:**
  * Linha de Base: `ECDSA`, `RSA`
  * PQC Viáveis: `Falcon-512`, `ML-DSA-44`, `ML-DSA-65`
  * *Observação:* Descartar `Falcon-1024` e `ML-DSA-87` nos testes de 1 kB e 4 kB para prevenir falhas de infraestrutura decorrentes de sobrecarga de memória.
