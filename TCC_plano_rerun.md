# Plano do rerun no CloudLab (TCC)

> Atualizado em 11/11/2026. Entrega da monografia: semana de 16/11.
> **11/11: as etapas 1–6 já rodaram. As horas extras estão na [seção 11](#11-horas-extras-de-1111-6-h-de-máquina); A, B e C rodaram. O que fazer com o resto da reserva está na [seção 12](#12-resto-da-reserva-de-1111).**
> **Corte:** se não houver máquina c220g5 até quarta, 11/11, entregue a tese como está. Ela já é consistente sem o rerun; o rerun só a fortalece.

**Objetivos**, em ordem de importância:
1. Medir o Modo 1 com cache de chaves, trocando as projeções da Seção 6.5 por medições (antes/depois).
2. Refazer os microbenchmarks M1–M4 salvando a saída bruta (hoje os números só existem no relatório em markdown) e corrigir o M3.
3. Refazer a C4 (troca de líder) com uma medição confiável.
4. Opcional: medir o tamanho real dos lotes, para testar a hipótese do ganho do Falcon no Modo 2.

**Recursos:** 9 nós c220g5 por cerca de 14 h. Isso permite só N=4 (4 réplicas, 4 geradores de carga e 1 coordenador). N=7/10 com a correção fica como limitação declarada.

## Cronograma

| # | Etapa | Execuções | Tempo | Prioridade |
|---|---|---|---|---|
| 0 | Preparar o código (antes da máquina) | — | 1–2 h | obrigatória |
| 1 | Setup, smoke test e checagem do cluster | 2 | ~45 min | obrigatória |
| 2 | Modo 1, N=4, repetição 1 | 63 | ~2 h | obrigatória |
| 3 | M1–M4 com saída bruta | 4 programas | ~1 h | alta |
| 4 | Modo 1, N=4, repetição 2 | 63 | ~2 h | alta |
| 5 | Modos 0 e 2 com 1.600 clientes | 14 (+18 opcionais) | ~30 min (+40) | média |
| 6 | C4, 3 repetições por esquema | 18 | ~40 min | média, **sempre por último** |
| | **Total** | | **~7–8 h de 14 h** | |

A folga cobre falhas e reexecuções. Se o tempo acabar cedo, só a etapa 2 já basta para trocar as projeções por medições, com a ressalva de ter uma repetição só.

---

## 0. Antes da máquina: código — FEITO em 11/11

Tudo abaixo está implementado no branch `tcc-monografia`. Compilou sem erros e foi testado localmente com JDK 19: o M3 curto e um cluster de 4 réplicas em localhost, no Modo 1, com queda do líder. Resumo do que mudou:

| Item | Onde | O que faz |
|---|---|---|
| 0.1 Cache de chaves | `Configuration.getPublicKey/getPrivateKey` | Opção (b): cada chave é carregada uma vez, para **todos** os esquemas. `system.communication.keyCache = false` (ou `KEY_CACHE=false` no orquestrador) volta ao comportamento antigo |
| 0.2 M3 | `MultiThreadAndBatchCryptoBenchmark` | Aquece todos os esquemas antes de medir; 5 s por ponto após 1 s de aquecimento; confere o `verify()` e conta falhas; 3 repetições com mediana; linhas CSV `M3RAW`, `M3` e `M3BATCH`. Leva ~15 min (teste 1) + o teste 2 |
| 0.3 Lotes | `TOMLayer.createPropose` | O líder imprime `BATCHSTATS t=.. window_ms=.. instances=.. requests=.. avg=.. max=..` a cada segundo. O orquestrador salva `<run>_batchstats.log` e imprime a média na janela estável |
| 0.4 C4 | `run_fault_injection_view_change.py`, `config/logback.xml` | Log com horário e fuso; kill com `date +%s.%N` no próprio líder; marcos lidos dos logs das réplicas via SSH; 3 repetições; CSV novo `view_change_c4_timestamped.csv`; timeout restaurado para 15000 ao final, mesmo com erro |
| 0.5 Orquestrador | `distributed_orchestrator.py`, `run_*.sh` | `CLIENT_NODES` padrão `10.10.1.5–8` (sobrescreve com a variável de ambiente); erro se cliente e réplica coincidirem; timeout 15000 escrito em toda execução; commit gravado no log de cada execução; git não trava pedindo senha |

**Testes locais (notebook, JDK 19; servem só para validar, não para a tese):**
- Modo 1 com ML-DSA-44 e 20 clientes: 1.191 op/s sem cache e 2.046 op/s com cache (+72%). Nenhuma assinatura inválida, e todos os clientes terminaram. A projeção da tese para a C1 é +93%.
- Queda do líder no Modo 1, com T = 2 s:
  - primeira expiração em 4,0 s;
  - STOP da réplica 1 em 6,0 s (das réplicas 2 e 3, em 6,01 s);
  - SYNC em 6,03 s;
  - primeira proposta do novo líder em 6,04 s.
  
  Ou seja, 3T, como previsto. O mesmo vale sem cache (6,03 s).
- M3 curto: 0 falhas e nenhum ponto acima do ideal. Com 1 thread, a medição bate com o aquecimento (RSA: 28,98 mil contra 28,0 mil op/s), então o viés do primeiro ponto sumiu.

**Bug encontrado na C4 antiga:** o script não definia `useSignatures`. Ele rodava com o modo deixado no `system.config` da distribuição: 2, se nada rodou entre a última execução da C2 (N=10, Modo 2) e a C4, ou 1, se houve um `installDist`. O rótulo "Modo 1" da C4 antiga é, portanto, incerto. O script novo define o modo explicitamente.

### 0.1 Cache de chaves (obrigatório)

Hoje [`Configuration.getPublicKey()`, `getPublicKey(id)` e `getPrivateKey()`](src/main/java/bftsmart/reconfiguration/util/Configuration.java#L326) chamam o KeyLoader a cada uso, e o [`PQCKeyLoader`](src/main/java/bftsmart/tom/util/PQCKeyLoader.java) relê e decodifica o arquivo da chave toda vez. No Modo 1, o V2 faz isso a cada requisição ([ThroughputLatencyServer.java:190](src/main/java/bftsmart/demo/microbenchmarks/ThroughputLatencyServer.java#L190)). O custo é de 255–347 µs por operação nos esquemas pós-quânticos, contra 12–43 µs nos clássicos.

- [x] **Decisão: onde colocar o cache?** Implementada a (b).
  - (a) Só no `PQCKeyLoader`. É o escopo combinado em 09/11 e valida exatamente a projeção da tese, que manteve os clássicos inalterados.
  - (b) **Recomendado:** em `Configuration`, com um `ConcurrentHashMap<Integer, PublicKey>` mais a chave privada própria, valendo para todos os esquemas. A mudança é igualmente pequena, os clássicos já rodam no sweep (sem execuções a mais) e a banca não pode dizer que só os pós-quânticos foram otimizados.
- [x] Não reutilizar o objeto `Signature` no V2 nem paralelizar o V2. Uma mudança por vez, para que o antes/depois isole o efeito da chave.

### 0.2 Correções do M3 ([MultiThreadAndBatchCryptoBenchmark.java](src/main/java/bftsmart/tom/util/MultiThreadAndBatchCryptoBenchmark.java#L164))

- [x] Aquecer todos os esquemas antes da primeira medição. Hoje a medição com 1 thread é a primeira de cada esquema e tem só 1.000 operações de aquecimento; ela ficou 3–15% abaixo do M1, o que infla o speedup.
- [x] Medir por tempo fixo (por exemplo, 5 s por ponto). Hoje, a partir de 16 threads, cada thread faz só 1.000 operações, uma janela muito curta.
- [x] Contar exceções e conferir o retorno de `verify()`. Hoje há um `catch (Exception ignored)` e o resultado é ignorado, então uma thread que falhasse inflaria a vazão.
- [x] Imprimir o ponto de 2 threads, que já é medido mas não entrou no relatório.
- [x] Fazer 3 repetições por ponto, reportar a mediana e imprimir também em formato CSV.

### 0.3 Tamanho dos lotes (opcional; testa a hipótese do Falcon)

- [x] No líder, em [`TOMLayer.createPropose`](src/main/java/bftsmart/tom/core/TOMLayer.java#L400), acumular instâncias e requisições e imprimir uma linha por segundo, por exemplo `BATCHSTATS t=<ms> instancias=<n> media=<b>`.
- [x] No orquestrador, guardar essas linhas. Hoje só as últimas 100 linhas do `server_0.log` são salvas ([distributed_orchestrator.py:171](cloudlab/distributed_orchestrator.py#L171)).
- Observação: o "Batch average size" que o servidor já imprime não serve. Ele conta requisições por chamada de execução, e uma chamada pode juntar várias instâncias de consenso.

### 0.4 C4 com medição confiável

- [x] Pôr horário no log das réplicas: em `config/logback.xml`, mudar o padrão do appender `MIN-STDOUT` para `%d{HH:mm:ss.SSS} -- %msg%n`. Hoje as linhas não têm horário.
- [x] Registrar o instante da falha no próprio nó do líder: `ssh <líder> 'date +%s.%N; pkill -9 -f ThroughputLatencyServer'`.
- [x] Calcular a detecção como o horário da linha `Sending STOP message to install regency 1` no log da réplica 1 menos o instante da falha (os relógios são sincronizados por NTP). Não ler o log pelo NFS durante a execução: foi isso que gerou os valores de 8–9,6 s.
- [x] Salvar os logs das réplicas 1–3 de cada execução.
- [x] Fazer 3 repetições por esquema.
- [x] Ao final, restaurar `timeout = 15000`. Agora o script restaura sozinho (num `finally`), e o orquestrador também grava 15000 em toda execução.

### 0.5 Orquestrador e registro

- [x] Trocar `CLIENT_NODES` para `10.10.1.5`–`10.10.1.8` em [distributed_orchestrator.py:12](cloudlab/distributed_orchestrator.py#L12) **e** em [run_fault_injection_view_change.py:25](cloudlab/run_fault_injection_view_change.py#L25). Conferir os IPs reais no nó com `getent hosts` ou `/etc/hosts`.
- [x] Impedir que o auto-save trave a varredura: no topo de `cloudlab/run_scenarios.sh` e `cloudlab/run_cluster_scale.sh`, `export GIT_TERMINAL_PROMPT=0` e `export GIT_SSH_COMMAND="ssh -o BatchMode=yes"`. Assim, sem credencial, o `git pull`/`git push` falham na hora em vez de esperar senha (ver etapa 1).
- [x] Commitar tudo antes de rodar e anotar o hash. A campanha nova precisa mapear para um commit, como C1–C4. Agora cada `<run>_server0.log` começa com `# code=<hash> key_cache=.. request_timeout_ms=.. clients_on=..` (com `+dirty` se o código foi alterado no nó).

---

## 1. Setup na máquina (~45 min)

- [ ] Nós: réplicas em `10.10.1.1–4`, geradores de carga em `10.10.1.5–8` e o 9º nó como coordenador.
- [ ] **Java 17 em todos os nós** (`cloudlab/install_java.sh` ou `bootstrap.sh`), conferindo `java -version` em cada um. Atenção: o `profile.py` antigo instala o Java 11, e todas as campanhas usaram o 17.
- [ ] Atualizar o clone do projeto. Ele fica no NFS (`/proj`) e sobrevive entre experimentos, então pode ter sobras de campanhas antigas:
  ```bash
  cd /proj/ddc-PG0/Marcon/QBFT-Smart
  git status                                   # se houver mudanças locais: git stash
  git fetch origin && git checkout tcc-monografia && git pull
  ./gradlew installDist                        # copia também config/ (logback.xml e system.config novos)
  git log -1 --oneline                         # anotar na seção 10
  ```
- [ ] Conferir os IPs dos nós (`cat /etc/hosts`). Se os geradores de carga não forem `10.10.1.5–8`, rodar `export CLIENT_NODES="ip1 ip2 ip3 ip4"` no tmux antes de tudo. O orquestrador e o script da C4 leem essa variável e abortam se um IP de cliente coincidir com o de uma réplica.
- [ ] **O repositório é privado desde 10/11.** No clone do nó, rodar `git pull` e `git push` à mão; nenhum dos dois pode pedir senha. Se pedir, configurar uma chave SSH ou um token (PAT) do GitHub. Sem isso, o auto-save do `run_scenarios.sh` fica esperando a senha no terminal do tmux e a varredura para, mesmo com a saída do git redirecionada.
- [ ] Manter o Bouncy Castle 1.77, para comparar com as campanhas anteriores.
- [ ] Timeout: o orquestrador agora grava `system.totalordermulticast.timeout = 15000` em toda execução. Não precisa editar à mão; basta conferir na primeira linha da saída.
- [ ] Smoke test: `python3 cloudlab/distributed_orchestrator.py 1 ML-DSA-44 400`. Espera-se bem mais que os ~2,0 mil op/s da C1 (a projeção é ~3,9 mil). Conferir na saída:
  - a primeira linha, `Code <hash> | key cache on | request timeout 15000 ms | replicas [...] | clients [...]`;
  - a linha `CONSENSUS BATCH (leader, stable window): ...`.
- [ ] Checagem do cluster: `python3 cloudlab/distributed_orchestrator.py 0 ECDSA 1600`. Na C1 deu 66,1 mil op/s; uma diferença acima de ~10% indica cluster diferente, e deve ser anotada.
- [ ] Recomendado (~5 min): controle sem cache no mesmo cluster. Isso mostra o antes/depois sem depender de comparar clusters diferentes:
  ```bash
  KEY_CACHE=false python3 cloudlab/distributed_orchestrator.py 1 ML-DSA-44 1600
  KEY_CACHE=false python3 cloudlab/distributed_orchestrator.py 1 ECDSA 1600
  ```
  Essas linhas vão para `latency_throughput_nocache.csv`, nunca para o CSV principal. Devem reproduzir a C1: ~2,0 mil op/s (ML-DSA-44) e ~4,0 mil (ECDSA).
- [ ] Rodar tudo dentro do `tmux`. O `run_scenarios.sh` já faz commit e push dos resultados a cada execução.
- Observação: as linhas novas entram no mesmo `latency_throughput.csv`, e os scripts de figuras filtram por data. Anote a data da campanha.

## 2. Modo 1, N=4, repetição 1 (~2 h)

```bash
MODES="1" REPS=1 ./cloudlab/run_scenarios.sh    # 7 esquemas × 9 níveis de clientes (4 a 1.600)
```

Comparar com a C1 e com a projeção da tese (Seção 6.5):

| Esquema | C1 (sem cache, op/s) | Projeção com cache |
|---|---|---|
| ECDSA | 4.013 | referência (sobe um pouco se o cache valer para todos) |
| Falcon-512 | 2.147 | ~4,7 mil |
| ML-DSA-44 | 2.018 | ~3,9 mil |
| Falcon-1024 | 1.772 | ~3,4 mil |
| ML-DSA-65 | 1.639 | ~2,7 mil |
| ML-DSA-87 | 1.079 | ~1,7 mil |

O teto continua sendo uma única thread (o V2 sequencial). O esperado é um patamar mais alto, mas ainda plano.

## 3. M1–M4 com saída bruta (~1 h)

Rode com o cluster ocioso, entre os sweeps, em um nó de réplica. Nenhum programa recebe argumentos.

```bash
cd /proj/ddc-PG0/Marcon/QBFT-Smart/build/install/QBFT-Smart
R=/proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/results/micro; mkdir -p $R; D=$(date +%Y%m%d)
./smartrun.sh bftsmart.tom.util.CryptoCpuBenchmark                 | tee $R/M1_$D.txt   # o SLH-DSA-128s é o mais demorado
./smartrun.sh bftsmart.tom.util.PaddingDecouplingExperiment        | tee $R/M2_$D.txt
./smartrun.sh bftsmart.tom.util.MultiThreadAndBatchCryptoBenchmark | tee $R/M3_$D.txt
./smartrun.sh bftsmart.tom.util.ViewChangeCryptoBenchmark          | tee $R/M4_$D.txt
```

- [ ] Commitar as saídas: `git add cloudlab/results/micro && git commit -m "M1-M4 raw output" && git push`.
- [ ] Conferir: o M3 não deve ter pontos acima do ideal nem falhas, e o speedup com 40 threads deve ficar por volta de 26× ou menos. O M1 deve ficar próximo dos valores atuais.
- O M3 novo leva ~15 min no teste 1 (6 esquemas × 8 pontos × 3 repetições × 6 s), mais o teste 2, que não mudou. No fim, ele imprime `TEST 1: all verifications succeeded (0 failures)`.
- Os dados para a figura estão nas linhas `M3,<esquema>,<threads>,<mediana>,<mín>,<máx>,<speedup>,<falhas>`; extraia com `grep '^M3,' M3_*.txt`.

## 4. Modo 1, N=4, repetição 2 (~2 h)

É o mesmo comando da etapa 2.

## 5. Modos 0 e 2 com 1.600 clientes (~30 min)

```bash
MODES="0 2" CLIENTS="1600" ./cloudlab/run_scenarios.sh                                      # 14 execuções
# opcional (hipótese do Falcon; o BATCHSTATS já sai em todas as execuções):
ALGOS="Falcon-512 ECDSA ML-DSA-44" MODES="0 2" CLIENTS="800 1200 1600" ./cloudlab/run_scenarios.sh   # 18 execuções
```

- Para que serve: os Modos 0 e 2 não carregam chaves por requisição, então devem reproduzir a C1. Isso prova que a mudança no Modo 1 vem da correção, e não do cluster.
  - Conferido no código: no Modo 0, `Acceptor` e `TOMLayer` guardam as chaves desde o início; no Modo 2, cada thread cria seu verificador uma única vez (`ClientsManager.benchEngines`). O cache não muda nada nesses modos.
- Opcional: verificar se o Falcon forma lotes maiores no Modo 2 do que no Modo 0, que é a hipótese das Seções 6.4.2 e 6.6.2.
  - Os dados estão em `cloudlab/results/logs/<run>_batchstats.log`, e a média de cada execução aparece no log da varredura (`CONSENSUS BATCH`).

## 6. C4: sempre por último (~15–20 min)

```bash
python3 cloudlab/run_fault_injection_view_change.py    # Modo 1, 6 esquemas × 3 repetições, timeout de 2 s
git add cloudlab/results && git commit -m "C4 rerun (timestamped logs)" && git push   # o script não faz push sozinho
```

- Esperado: detecção (STOP) entre 4 e 6 s em todos os esquemas. Com o temporizador de 2 s, a primeira expiração só reencaminha a requisição e a segunda envia o STOP.
- Saídas: `cloudlab/results/view_change_c4_timestamped.csv`, uma linha por execução, com tempos em ms após o kill:
  - `first_timeout_ms`: primeira expiração do temporizador;
  - `stop_r1_ms`, `stop_r2_ms`, `stop_r3_ms`: STOP de cada réplica;
  - `sync_ms`: SYNC do novo líder;
  - `write_ms`: retomada do consenso pendente;
  - `first_propose_ms`: primeiro lote novo do novo líder.
  
  Os logs ficam em `cloudlab/results/logs/view_change/<run>/`. O CSV antigo, `view_change_failover_results.csv`, não é tocado.
- [ ] Conferir: `pre_kill_timeouts` deve ser 0 em todas as linhas. Se não for, o temporizador expirou antes da falha e a execução é suspeita.
- **Não aumentar o `C4_TIMEOUT_MS` acima de ~2,5 s.** O cliente do BFT-SMaRt tem um defeito: 10 s depois de perder a conexão com uma réplica, ele tenta reconectar (`scheduleReconnect(ctx, 10)`) segurando um lock e bloqueando o event loop do Netty.
  - No teste local, isso parou o envio de requisições cerca de 10 s após a queda, com ou sem cache. Ou seja, o defeito já existia antes das mudanças.
  - Com T = 2 s, todos os marcos terminam por volta de 6 s, antes disso.
  - Os `TIMEOUT (40s)` no `client_failover.log` depois da troca são esse efeito, não um erro da medição.
- O timeout volta para 15000 sozinho no final. Conferir com `grep timeout build/install/QBFT-Smart/config/system.config`.

---

## 7. Depois: atualizar a tese

- [ ] Regenerar figuras e tabelas: `python3 TCC/scripts/make_figs.py . TCC/fig <prévia>` e `python3 TCC/scripts/make_tables.py . <saída>`. Atualizar também os valores do M1–M4 embutidos no `make_figs.py` (`MICRO`, `VERIFY_US`, `fig_threads`).
- [ ] Atualizar o texto:

| Onde | O que muda |
|---|---|
| Cap. 5 (Metodologia) | nova campanha na tabela de campanhas (data, commit, execuções); método do M3; C4 |
| 6.1 e 6.2 | M1 e M2, só se os números mudarem |
| 6.3 (Fig. 6.2) | speedup com os dados novos; reescrever o parágrafo dos pontos acima do ideal |
| 6.4.3 e 6.5 | Modo 1 antes/depois; trocar as projeções por medições |
| 6.4.2 e 6.6.2 | hipótese do Falcon, se houver `BATCHSTATS` |
| 6.7 | C4 com números confiáveis; tabela do M4 |
| 6.9 (Q1 e recomendações) | faixa do Modo 1 (hoje 27–54%; projeção 42–119% do ECDSA) |
| 6.10 (Ameaças) | artefato do `PQCKeyLoader` resolvido; ressalvas do M3 e da C4 |
| Conclusão, resumo e abstract | números do Modo 1 |

- [ ] Refazer o zip do Overleaf: `cd TCC && zip -r -q ../TCC_overleaf.new.zip . -x 'scripts/*' 'pdf/*' && mv ../TCC_overleaf.new.zip ../TCC_overleaf.zip`

---

## 8. Mudanças só de texto (não dependem da máquina)

Já aplicadas em 10/11:
- Referências reduzidas de 53 para 46, todas verificadas ([checklist](TCC_referencias_checklist.md)).
- OpenJDK 11 corrigido para 17 na tabela do ambiente.
- Descrições do Cap. 3 corrigidas.
- Seção 6.3: a figura virou um gráfico de speedup, com texto e legenda ajustados.
- **Atenção:** o PDF/Overleaf que você está lendo está desatualizado (a C4 colada era a versão antiga). Suba o `TCC_overleaf.zip`, mas cuidado com edições feitas direto no Overleaf.

Discutidas e ainda **não aplicadas**:
- [ ] 1. Justificativa da escolha dos algoritmos (três critérios), depois de [cap-metodologia.tex:83](TCC/cap-metodologia.tex#L83).
- [ ] 2. Nota de que o Bouncy Castle com secp256k1 é o padrão do BFT-SMaRt.
- [ ] 3. [cap-resultados.tex:48](TCC/cap-resultados.tex#L48): trocar "provedor nativo" por "provedor padrão" e explicar a causa (implementação em tempo constante vs. rotinas otimizadas por curva).
- [ ] 4. [cap-integracao.tex:46](TCC/cap-integracao.tex#L46): justificativa do Bouncy Castle (o OpenJDK 17 não tem esquemas pós-quânticos; nota sobre o JEP 497).
- [ ] 5. Ameaças à validade: o BC 1.77 segue os rascunhos dos FIPS 204/205, e as diferenças para a versão final não afetam o custo.
- [ ] 6. Modos ([cap-integracao.tex](TCC/cap-integracao.tex#L71)): a assinatura fixa do Modo 2 é "gerada pela própria réplica", e as provas ACCEPT não são verificadas no caso normal.
- [ ] 7. ECDSA como referência, com três motivos ([cap-resultados.tex:9](TCC/cap-resultados.tex#L9)).
- [ ] 8. A relação entre Modo 2 e Modo 0 depende da carga: uma frase antes do parágrafo do Falcon ([cap-resultados.tex:191](TCC/cap-resultados.tex#L191)).
- [ ] 9. Fig. 6.9: reescrever a frase do Modo 2 ([cap-resultados.tex:324](TCC/cap-resultados.tex#L324)).
- [ ] 10. C4: acrescentar "nenhuma operação criptográfica participa da detecção" ([cap-resultados.tex:386](TCC/cap-resultados.tex#L386)) e corrigir "STOP assinada" para "dados de sincronização" em [cap-metodologia.tex:106](TCC/cap-metodologia.tex#L106) e na legenda da [Tabela 6.9](TCC/cap-resultados.tex#L367).

Os itens 1–7 independem do rerun. Os itens 8–10 podem mudar com os dados novos (lotes e C4); aplique agora e revise depois, ou espere.

---

## 9. Decisões pendentes

- [x] Cache só no `PQCKeyLoader` ou em `Configuration` para todos (0.1)? Implementado em `Configuration` (11/11). Para voltar à opção (a) bastaria um cache no `PQCKeyLoader`, mas o controle `KEY_CACHE=false` já permite o antes/depois no mesmo cluster.
- [x] Instrumentar o tamanho dos lotes (0.3)? Implementado; sai em todas as execuções, sem custo perceptível (uma linha por segundo).
- [ ] Refazer a C4 (0.4 e etapa 6)? O código está pronto; recomendo rodar, por último.
- [ ] Aplicar já o pacote de texto (seção 8)?
- Para a tese (Ameaças, se a C4 antiga for mantida): o script antigo não fixava `useSignatures`, então o modo efetivo da C4 antiga é incerto (1 ou 2).

## 10. Registro da campanha (preencher)

- Início e fim:
- Commit: (também na 1ª linha de cada `cloudlab/results/logs/<run>_server0.log`: `# code=...`)
- Nós (IPs; `CLIENT_NODES` usado):
- `java -version`:
- Bouncy Castle: 1.77
- Temporizador: 15000 (2000 só na C4)
- Falhas e observações:

---

## 11. Horas extras de 11/11 (~6 h de máquina)

As etapas 1–6 terminaram às 11:56 (CST), e os dados conferem:
- Modo 1 com cache: 3 repetições, com dispersão de até 3%.
- Modos 0 e 2: reproduzem a C1 com diferença de até 2,5%.
- C4: STOP entre 4,0 e 6,05 s, sem expiração do temporizador antes da falha.

O M3 do Falcon-512 acima do ideal já foi explicado: é efeito de SMT (ver `cloudlab/results/micro/falcon_smt_check_20261111.txt`).

### 11.0 Atualizar e recompilar (~5 min, antes de tudo)

```bash
cd /proj/ddc-PG0/Marcon/QBFT-Smart
git pull                    # M1/M4 corrigidos, Modo 3 no orquestrador e esta seção
./gradlew installDist       # necessário para o M1/M4; o Modo 3 é só Python
git log -1 --oneline        # anotar na seção 10
```

- Não rodar o `installDist` com uma varredura em andamento: ele troca os jars usados por todos os nós.
- Se uma varredura já estiver rodando, o auto-save puxa este commit sozinho. Isso é inofensivo, porque os Modos 0–2 não mudaram.

### Ordem

| # | O que | Execuções | Tempo | Para quê |
|---|---|---|---|---|
| A | M1 e M4 com uma mensagem diferente por assinatura, no 9º nó, em paralelo com B–D | — | ~25 min | Corrigir as Tabelas 6.1 e 6.9 (obrigatório) |
| B | Falcon-512 nos Modos 0 e 2 com 1.600 clientes, com `top -H` no líder | 2 | ~10 min | Explicar o ganho do Falcon no Modo 2 |
| C | Modo 3: Modo 1 sem a assinatura da carga útil | 1 + 35 | ~1,3 h | Medir a principal recomendação da tese |
| D | SLH-DSA no protocolo | 17 | ~40 min | Trocar a projeção da Seção 6.8 por medição |
| E | Modo 1 com N=7 | 7 | ~15 min | Ver se, com a correção, o Modo 1 continua sem depender de N |
| F | Opcional: Modo 2, 2ª repetição com 4–400 clientes | 42 | ~1,4 h | Hoje há uma execução por célula |

Total: ~2,5 h para A–E e ~4 h com F.

### A. M1 e M4 corrigidos

**Problema.** O M1 e o M4 assinavam sempre a mesma mensagem, com uma chave nova a cada execução, e o ML-DSA do Bouncy Castle assina de forma determinística.
- Assim, todas as assinaturas de uma execução repetiam o mesmo número de rodadas da amostragem por rejeição, sorteado uma vez por execução.
- Por isso a assinatura do ML-DSA-44/65/87 deu 800/1.491/2.743 µs em 11/11, contra 449/508/804 µs na Tabela 6.1. A verificação bateu, com diferença de até 8%.
- O protocolo não é afetado, porque cada instância de consenso assina um valor diferente.

**Correção.** Cada assinatura cobre uma mensagem diferente: um contador é gravado nos primeiros bytes. A medição da verificação não mudou.

No 9º nó, que fica ocioso com N=4, em outro painel do tmux:

```bash
cd /proj/ddc-PG0/Marcon/QBFT-Smart/build/install/QBFT-Smart
R=/proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/results/micro; D=$(date +%Y%m%d)
./smartrun.sh bftsmart.tom.util.CryptoCpuBenchmark        | tee $R/M1_msgvar_${D}_1.txt   # ~10 min
./smartrun.sh bftsmart.tom.util.CryptoCpuBenchmark        | tee $R/M1_msgvar_${D}_2.txt   # repetição
./smartrun.sh bftsmart.tom.util.ViewChangeCryptoBenchmark | tee $R/M4_msgvar_${D}.txt
```

- [ ] Conferir que a saída do M1 traz a linha `Sign: a different message per signature`.
- [ ] Conferir que a assinatura do ML-DSA dá valores parecidos nas duas execuções do M1; antes da correção, variava de 2 a 3 vezes entre execuções.
- [ ] Conferir que a verificação fica perto da de 11/11.
- Terminar antes da etapa E, que usa o 9º nó como cliente.
- Os arquivos antigos (`M1_20261111.txt` e `M4_20261111.txt`) ficam como registro.

### B. Falcon-512 nos Modos 0 e 2, com `top -H` no líder

```bash
cd /proj/ddc-PG0/Marcon/QBFT-Smart
for m in 0 2; do
  (sleep 50; ssh 10.10.1.1 "top -H -b -d 5 -n 12 -p \$(pgrep -f '[j]ava.*ThroughputLatencyServer' | head -1)" \
     > cloudlab/results/top_falcon512_mode${m}.txt) &
  python3 cloudlab/distributed_orchestrator.py $m Falcon-512 1600
  wait
done
```

- O `top` cobre de ~50 a ~110 s após o início, que é a janela medida.
- **Por que.** Os lotes medidos refutaram a hipótese da tese ([cap-resultados.tex:191](TCC/cap-resultados.tex#L191)).
  - No Modo 2 os lotes são **menores** em todos os esquemas; para o Falcon-512 com 1.600 clientes, 722 contra 798.
  - O ganho do Falcon vem de mais instâncias por segundo: ~87 contra ~60.
  - No Modo 2, a instância do Falcon dura ~11,4 ms de 800 a 1.600 clientes; no Modo 0, cresce de 11,7 para 16,9 ms.
  - O `top -H` mostra quais threads saturam em cada modo.

### C. Modo 3: Modo 1 sem a assinatura da carga útil

No Modo 3:
- o cliente continua assinando cada requisição (A1, porque `useSignatures=1`);
- as réplicas verificam essa assinatura em paralelo antes da ordenação (V1);
- não há a segunda assinatura, verificada na thread de entrega (V2).

Isso mede a recomendação "evitar assinaturas redundantes e tirar a verificação do caminho sequencial". A mudança é só no orquestrador: o modo 3 grava `useSignatures = 1` e passa `nosig` ao servidor e aos clientes.

```bash
python3 cloudlab/distributed_orchestrator.py 3 ML-DSA-44 400         # teste (~2 min)
MODES="3" CLIENTS="4 40 200 800 1600" ./cloudlab/run_scenarios.sh    # 35 execuções, ~70 min
```

- [ ] No teste, conferir:
  - a linha `Configuring system for mode 3 (useSignatures=1, payload nosig)`;
  - a ausência de `[WARN] client node ... reported no throughput`;
  - vazão bem acima dos ~4,0 mil op/s do Modo 1.
- Esperado: perto do Modo 2, na casa das dezenas de milhares de op/s. O Falcon-1024 pode ficar limitado pela assinatura nos clientes (3,3 ms cada); ver `clients_cpu_avg_pct`.
- Se sobrar tempo no fim, completar os níveis: `MODES="3" CLIENTS="20 100 400 1200" ./cloudlab/run_scenarios.sh` (28 execuções, ~55 min).

### D. SLH-DSA no protocolo

```bash
ALGOS="SPHINCS+-SHA-128f" MODES="0 2" CLIENTS="4 40 200 800 1600" ./cloudlab/run_scenarios.sh   # 10 execuções
ALGOS="SPHINCS+-SHA-128f" MODES="1" CLIENTS="4 20 100 400" ./cloudlab/run_scenarios.sh          # 4
ALGOS="SLH-DSA" MODES="0" CLIENTS="4 100 400" ./cloudlab/run_scenarios.sh                       # 3 (128s)
```

- Perfis existentes: `SPHINCS+-SHA-128f` é o SLH-DSA-128f e `SLH-DSA` é o SLH-DSA-128s. As chaves já estão em `config/keysPQC`.
- A tese diz que o SLH-DSA não completou nem a primeira operação, mas isso foi com o temporizador de 2 s; as campanhas usam 15 s.
- No Modo 1, o 128f vai só até 400 clientes: o V2 custa ~4,5 ms na thread única (~220 op/s), e com 1.600 clientes a latência chegaria perto do temporizador.
- O 128s vai por último. Se uma execução travar ou der ~0 op/s, interromper com Ctrl-C e seguir para a etapa E. O orquestrador mata os processos que sobrarem no início da execução seguinte.

### E. Modo 1 com N=7

```bash
grep 10.10.1 /etc/hosts      # IP do 9º nó
CLIENT_NODES="10.10.1.8 <IP do 9º nó>" CLUSTER_SIZES="7" MODES="1" ./cloudlab/run_cluster_scale.sh   # 7 execuções, 1.600 clientes
```

- Réplicas em `10.10.1.1–7`; os clientes ficam no 8º e no 9º nó, com 800 cada. O orquestrador aborta se um cliente coincidir com uma réplica.
- Só depois que o M1/M4 terminar no 9º nó.
- [ ] Conferir `clients_cpu_avg_pct`: com só dois nós de clientes, o RSA (~14 mil op/s, duas assinaturas por requisição) pode ficar limitado pelos clientes.

### F. Opcional: Modo 2, 2ª repetição em carga baixa

```bash
MODES="2" CLIENTS="4 20 40 100 200 400" ./cloudlab/run_scenarios.sh   # 42 execuções, ~1,4 h
```

### No fim

```bash
git add cloudlab/results && git commit -m "Extras 11/11: M1/M4 msgvar, top Falcon, modo 3, SLH-DSA, N=7" && git push
```

As varreduras fazem push dos próprios resultados. Este commit cobre o que roda fora delas: o M1/M4, o `top` e as duas execuções da etapa B.

### Impacto no texto (para depois)

| Origem | O que muda |
|---|---|
| A | Tabela 6.1 (assinatura e razões), Tabela 6.9 e as frases que citam o custo de assinatura do ML-DSA (Seção 6.1, Q2(i), recomendações) |
| Dados já coletados | Hipótese do Falcon no Modo 2 ([cap-resultados.tex:191](TCC/cap-resultados.tex#L191)) refutada pelos lotes; reescrever com os números acima e com B |
| Dados já coletados | Falcon-512 acima do ideal no M3: efeito de SMT (`falcon_smt_check_20261111.txt`); reescrever o parágrafo da Seção 6.3 |
| C | Nova subseção; Q1, Q4, recomendações e conclusão |
| D | Seção 6.8 e tabela de síntese |
| E | Fig. 6.9 e Q3 |

## 12. Resto da reserva de 11/11

Status às 14h CST: A, B, C e D rodaram; E e F não. O D (SLH-DSA, 13h24–13h53 CST, 17 execuções) confirma a Seção 6.8, com o temporizador de 15 s e sem troca de líder:
- 128f, Modo 0: 7,6 mil op/s com 1.600 clientes; instância de ~108 ms (piso de 78 ms da assinatura do ACCEPT), latência de ~150–210 ms; CPU das réplicas em ~6%.
- 128f, Modo 2: 4,5 mil op/s; CPU das réplicas em ~89% (verificação de 4,4 ms por requisição).
- 128f, Modo 1: ~220 op/s a partir de 100 clientes (V2 sequencial, 1/4,5 ms).
- 128s, Modo 0: ~107 op/s com 400 clientes; instância de ~1,9 s, latência de ~3,6 s.

Ordem sugerida (~50 min no total):

| # | O que | Execuções | Tempo | Para quê |
|---|---|---|---|---|
| 12.1 | Controle: Modo 0 com requisições do tamanho da assinatura | 5 | ~10 min | Testar se o limite do Modo 3 é o volume de bytes e não a criptografia |
| 12.2 | Modo 3, 2ª repetição com 800 e 1.600 clientes | 14 | ~25 min | Dar repetição aos números do Modo 3 |
| 12.3 | Opcional: E, Modo 1 com N=7 (seção 11.E) | 7 | ~15 min | Ver se o Modo 1 continua sem depender de N |

### 12.1 Controle do Modo 3

No Modo 3 com ML-DSA, cada PROPOSE leva de 2,1 a 3,9 MB de assinaturas, e o tempo por instância cresce com esse volume (53, 63 e 80 ms para ML-DSA-44/65/87). Este controle roda o Modo 0 (nada assinado nem verificado por requisição) com requisições do mesmo tamanho da assinatura de cada esquema. Só o orquestrador mudou (`REQUEST_SIZE`), então não precisa de `installDist`.

```bash
git pull
for s in "Falcon-512 656" "Falcon-1024 1271" "ML-DSA-44 2420" "ML-DSA-65 3309" "ML-DSA-87 4627"; do
  set -- $s
  REQUEST_SIZE=$2 python3 cloudlab/distributed_orchestrator.py 0 $1 1600
done
git add cloudlab/results && git commit -m "Controle: modo 0 com requisicoes do tamanho da assinatura" && git push
```

- Saída: `cloudlab/results/latency_throughput_payload.csv`, com a coluna `request_size_B`. As execuções normais continuam indo para `latency_throughput.csv`.
- [ ] Conferir a linha `request payload 2420 B` no início de cada execução.
- Leitura:
  - ML-DSA: se o Modo 0 com 2.420/3.309/4.627 B ficar perto de 14,8/12,0/9,8 mil op/s (o Modo 3), o limite do Modo 3 é o volume de bytes por instância.
  - Falcon: se o Modo 0 com 656/1.271 B ficar bem acima de 24,0/13,6 mil op/s, o Modo 3 do Falcon está limitado pela assinatura nos geradores de carga (CPU dos clientes em 76–89%).

### 12.2 Modo 3, 2ª repetição

```bash
MODES="3" CLIENTS="800 1600" ./cloudlab/run_scenarios.sh   # 14 execuções
```

### Texto: SLH-DSA

Na Seção 6.8, trocar as projeções pelos números medidos acima (um parágrafo curto, sem figura nova) e preencher a linha do SLH-DSA na tabela de síntese. A frase da conclusão ([cap-conclusao.tex:11](TCC/cap-conclusao.tex#L11)) atribui ao SLH-DSA em geral algo que vale para o 128s com o temporizador padrão de 2 s. Sugestão: "o SLH-DSA é inadequado para o caminho crítico: na variante 128s, o custo de assinatura, próximo do temporizador padrão de 2 s, levou a trocas de regência sucessivas sem progresso, e a variante 128f impõe um piso de 78 ms a cada instância".
