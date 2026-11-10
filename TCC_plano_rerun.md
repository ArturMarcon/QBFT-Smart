# Plano do rerun no CloudLab (TCC)

> Atualizado em 10/11/2026. Entrega da monografia: semana de 16/11.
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

## 0. Antes da máquina: código

A sua máquina não tem Java. Compile no nó (etapa 1) ou instale o JDK 17 localmente para pegar erros de compilação antes.

### 0.1 Cache de chaves (obrigatório)

Hoje [`Configuration.getPublicKey()`, `getPublicKey(id)` e `getPrivateKey()`](src/main/java/bftsmart/reconfiguration/util/Configuration.java#L326) chamam o KeyLoader a cada uso, e o [`PQCKeyLoader`](src/main/java/bftsmart/tom/util/PQCKeyLoader.java) relê e decodifica o arquivo da chave toda vez. No Modo 1, o V2 faz isso a cada requisição ([ThroughputLatencyServer.java:190](src/main/java/bftsmart/demo/microbenchmarks/ThroughputLatencyServer.java#L190)). O custo é de 255–347 µs por operação nos esquemas pós-quânticos, contra 12–43 µs nos clássicos.

- [ ] **Decisão: onde colocar o cache?**
  - (a) Só no `PQCKeyLoader`. É o escopo combinado em 09/11 e valida exatamente a projeção da tese, que manteve os clássicos inalterados.
  - (b) **Recomendado:** em `Configuration`, com um `ConcurrentHashMap<Integer, PublicKey>` mais a chave privada própria, valendo para todos os esquemas. A mudança é igualmente pequena, os clássicos já rodam no sweep (sem execuções a mais) e a banca não pode dizer que só os pós-quânticos foram otimizados.
- [ ] Não reutilizar o objeto `Signature` no V2 nem paralelizar o V2. Uma mudança por vez, para que o antes/depois isole o efeito da chave.

### 0.2 Correções do M3 ([MultiThreadAndBatchCryptoBenchmark.java](src/main/java/bftsmart/tom/util/MultiThreadAndBatchCryptoBenchmark.java#L164))

- [ ] Aquecer todos os esquemas antes da primeira medição. Hoje a medição com 1 thread é a primeira de cada esquema e tem só 1.000 operações de aquecimento; ela ficou 3–15% abaixo do M1, o que infla o speedup.
- [ ] Medir por tempo fixo (por exemplo, 5 s por ponto). Hoje, a partir de 16 threads, cada thread faz só 1.000 operações, uma janela muito curta.
- [ ] Contar exceções e conferir o retorno de `verify()`. Hoje há um `catch (Exception ignored)` e o resultado é ignorado, então uma thread que falhasse inflaria a vazão.
- [ ] Imprimir o ponto de 2 threads, que já é medido mas não entrou no relatório.
- [ ] Fazer 3 repetições por ponto, reportar a mediana e imprimir também em formato CSV.

### 0.3 Tamanho dos lotes (opcional; testa a hipótese do Falcon)

- [ ] No líder, em [`TOMLayer.createPropose`](src/main/java/bftsmart/tom/core/TOMLayer.java#L400), acumular instâncias e requisições e imprimir uma linha por segundo, por exemplo `BATCHSTATS t=<ms> instancias=<n> media=<b>`.
- [ ] No orquestrador, guardar essas linhas. Hoje só as últimas 100 linhas do `server_0.log` são salvas ([distributed_orchestrator.py:171](cloudlab/distributed_orchestrator.py#L171)).
- Observação: o "Batch average size" que o servidor já imprime não serve. Ele conta requisições por chamada de execução, e uma chamada pode juntar várias instâncias de consenso.

### 0.4 C4 com medição confiável

- [ ] Pôr horário no log das réplicas: em `config/logback.xml`, mudar o padrão do appender `MIN-STDOUT` para `%d{HH:mm:ss.SSS} -- %msg%n`. Hoje as linhas não têm horário.
- [ ] Registrar o instante da falha no próprio nó do líder: `ssh <líder> 'date +%s.%N; pkill -9 -f ThroughputLatencyServer'`.
- [ ] Calcular a detecção como o horário da linha `Sending STOP message to install regency 1` no log da réplica 1 menos o instante da falha (os relógios são sincronizados por NTP). Não ler o log pelo NFS durante a execução: foi isso que gerou os valores de 8–9,6 s.
- [ ] Salvar os logs das réplicas 1–3 de cada execução.
- [ ] Fazer 3 repetições por esquema.
- [ ] Ao final, restaurar `timeout = 15000`. O script grava 2000 e não restaura.

### 0.5 Orquestrador e registro

- [ ] Trocar `CLIENT_NODES` para `10.10.1.5`–`10.10.1.8` em [distributed_orchestrator.py:12](cloudlab/distributed_orchestrator.py#L12) **e** em [run_fault_injection_view_change.py:25](cloudlab/run_fault_injection_view_change.py#L25). Conferir os IPs reais no nó com `getent hosts` ou `/etc/hosts`.
- [ ] Impedir que o auto-save trave a varredura: no topo de `cloudlab/run_scenarios.sh` e `cloudlab/run_cluster_scale.sh`, `export GIT_TERMINAL_PROMPT=0` e `export GIT_SSH_COMMAND="ssh -o BatchMode=yes"`. Assim, sem credencial, o `git pull`/`git push` falham na hora em vez de esperar senha (ver etapa 1).
- [ ] Commitar tudo antes de rodar e anotar o hash. A campanha nova precisa mapear para um commit, como C1–C4.

---

## 1. Setup na máquina (~45 min)

- [ ] Nós: réplicas em `10.10.1.1–4`, geradores de carga em `10.10.1.5–8` e o 9º nó como coordenador.
- [ ] **Java 17 em todos os nós** (`cloudlab/install_java.sh` ou `bootstrap.sh`), conferindo `java -version` em cada um. Atenção: o `profile.py` antigo instala o Java 11, e todas as campanhas usaram o 17.
- [ ] `git pull` no commit da etapa 0 e depois `./gradlew installDist`.
- [ ] **O repositório é privado desde 10/11.** No clone do nó, rodar `git pull` e `git push` à mão; nenhum dos dois pode pedir senha. Se pedir, configurar uma chave SSH ou um token (PAT) do GitHub. Sem isso, o auto-save do `run_scenarios.sh` fica esperando a senha no terminal do tmux e a varredura para, mesmo com a saída do git redirecionada.
- [ ] Manter o Bouncy Castle 1.77, para comparar com as campanhas anteriores.
- [ ] Em `build/install/QBFT-Smart/config/system.config`, definir `system.totalordermulticast.timeout = 15000`.
- [ ] Smoke test: `python3 cloudlab/distributed_orchestrator.py 1 ML-DSA-44 400`. Espera-se bem mais que os ~2,0 mil op/s da C1 (a projeção é ~3,9 mil).
- [ ] Checagem do cluster: `python3 cloudlab/distributed_orchestrator.py 0 ECDSA 1600`. Na C1 deu 66,1 mil op/s; uma diferença acima de ~10% indica cluster diferente, e deve ser anotada.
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

- [ ] Commitar as saídas.
- [ ] Conferir: o M3 não deve ter pontos acima do ideal nem exceções, e o speedup com 40 threads deve ficar por volta de 26× ou menos. O M1 deve ficar próximo dos valores atuais.

## 4. Modo 1, N=4, repetição 2 (~2 h)

É o mesmo comando da etapa 2.

## 5. Modos 0 e 2 com 1.600 clientes (~30 min)

```bash
MODES="0 2" CLIENTS="1600" ./cloudlab/run_scenarios.sh                                      # 14 execuções
# opcional, só se fizer a 0.3:
ALGOS="Falcon-512 ECDSA ML-DSA-44" MODES="0 2" CLIENTS="800 1200 1600" ./cloudlab/run_scenarios.sh   # 18 execuções
```

- Para que serve: os Modos 0 e 2 não carregam chaves por requisição, então devem reproduzir a C1. Isso prova que a mudança no Modo 1 vem da correção, e não do cluster.
- Opcional: verificar se o Falcon forma lotes maiores no Modo 2 do que no Modo 0, que é a hipótese das Seções 6.4.2 e 6.6.2.

## 6. C4: sempre por último (~40 min)

```bash
python3 cloudlab/run_fault_injection_view_change.py    # já com os ajustes da 0.4
```

- Esperado: detecção entre 4 e 6 s em todos os esquemas. Com o temporizador de 2 s, a primeira expiração só reencaminha a requisição e a segunda envia o STOP.
- [ ] Ao final, restaurar `timeout = 15000`.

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

- [ ] Cache só no `PQCKeyLoader` ou em `Configuration` para todos (0.1)? Recomendo `Configuration`.
- [ ] Instrumentar o tamanho dos lotes (0.3)? Recomendo, se der tempo: é barato e pode confirmar ou refutar a hipótese do Falcon.
- [ ] Refazer a C4 (0.4 e etapa 6)? Recomendo, por último.
- [ ] Aplicar já o pacote de texto (seção 8)?

## 10. Registro da campanha (preencher)

- Início e fim:
- Commit:
- Nós (IPs):
- `java -version`:
- Bouncy Castle: 1.77
- Temporizador: 15000 (2000 só na C4)
- Falhas e observações:
