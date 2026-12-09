# Campanha Bouncy Castle 1.77 × 1.87 (CloudLab, 09–10/12/2026)

**Objetivo:** medir, nas mesmas máquinas, o efeito de trocar o Bouncy Castle 1.77 (usado em todas as campanhas da tese) pelo 1.87. O 1.87 traz o ML-DSA e o SLH-DSA finais (FIPS 204/205), e o Falcon foi reescrito no 1.81. As duas versões rodam no mesmo cluster, alternadas, e a comparação é pareada.

**Código**
- 1.87: branch `experiments-bc187`, que é a `experiments` mais a troca de biblioteca. O protocolo, a instrumentação (cache de chaves, `BATCHSTATS`, Modo 3) e os nomes dos perfis são os mesmos das campanhas C5–C7. `SLH-DSA` é o SLH-DSA-128s e `SPHINCS+-SHA-128f` é o 128f; com o 1.87, os dois são o SLH-DSA final.
- 1.77: branch `experiments`, sem mudanças, compilada num worktree ao lado.
- Resultados: `cloudlab/results/bc_versions/`, com um CSV por versão (`latency_throughput_bc1.87.csv` e `latency_throughput_bc1.77.csv`), logs em `logs/` e microbenchmarks em `micro/`. Os CSVs da tese, em `cloudlab/results/`, não são tocados.
- A versão de cada execução aparece na saída (`Bouncy Castle 1.87 | dist ...`) e na primeira linha de cada `logs/<run>_server0.log` (`# code=... bc=1.87 dist=...`).

## Nós

- **Ideal: 9 nós, como em 11/11.** No perfil, `Number of Replicas = 8`, o que dá `10.10.1.1–8` mais o nó `client` (`10.10.1.17`). Réplicas em `.1–.4`, clientes em `.5–.8` (o padrão do orquestrador) e coordenador no `client`. A reserva garante 5 nós; os outros 4 dependem de haver c220g5 livres na hora.
- **Com 5 nós** (`Number of Replicas = 4`): réplicas em `.1–.4`; clientes e coordenador no `client`. Antes de tudo, rode `export CLIENT_NODES=10.10.1.17`.
  - Limitação: em 11/11, com 4 nós de clientes, o Falcon e o RSA no Modo 1 usaram 25–55% da CPU de cada nó de clientes, e todos os esquemas no Modo 3 usaram 40–90%. Concentrados num nó só, esses casos ficam limitados pelos clientes.
  - Cabem num nó só: os Modos 0 e 2 (até ~53%) e o ECDSA e o ML-DSA no Modo 1 (até ~50%).
  - Confira a coluna `clients_cpu_avg_pct`. Acima de ~85%, a execução mede os clientes, não as réplicas.
  - Não rode o Modo 3 com 5 nós.

## 1. Setup (~45 min)

No nó `client`, dentro do `tmux`:

```bash
cd /proj/ddc-PG0/Marcon
# O clone antigo tem o histórico de antes da correção de autoria: guardar, nunca dar push dele
git -C QBFT-Smart status --short | head
git -C QBFT-Smart log --oneline @{u}..HEAD | head      # commits que não subiram?
URL=$(git -C QBFT-Smart remote get-url origin)
mv QBFT-Smart QBFT-Smart-nov2026

git clone -b experiments-bc187 "$URL" QBFT-Smart     # ~100 MB
cd QBFT-Smart
./cloudlab/bootstrap.sh                              # Java 17, SSH entre os nós e installDist (1.87)
git worktree add ../QBFT-Smart-bc177 experiments
(cd ../QBFT-Smart-bc177 && ./gradlew installDist)    # 1.77
ls build/install/QBFT-Smart/lib/bcprov* ../QBFT-Smart-bc177/build/install/QBFT-Smart/lib/bcprov*
git log -1 --oneline; git -C ../QBFT-Smart-bc177 log -1 --oneline   # anotar no registro
```

- Em 09/12, a home **não** era compartilhada entre os nós. A chave que o `bootstrap.sh` cria no `client` não chegou às réplicas, e por isso nem o Java 17 foi instalado nelas. Correção, a partir do notebook: `ssh -J Marcon@<client> Marcon@10.10.1.X` em cada réplica, acrescentando o `~/.ssh/id_rsa.pub` do `client` ao `~/.ssh/authorized_keys`; depois, `sudo apt-get install -y openjdk-17-jre-headless` em cada uma.
- No `client`, o git usa `credential.helper store` com um token em `~/.git-credentials` (permissão 600), e a identidade é `ArturMarcon <arturzanettemarcon@gmail.com>`. Assim, os commits do auto-save já saem com o autor certo.
- [ ] `java -version` dá 17 em todos os nós: `for ip in 10.10.1.{1..4} 10.10.1.17; do ssh $ip java -version 2>&1 | head -1; done` (com 9 nós, inclua `.5–.8`). O `bootstrap.sh` instala o Java nos IPs do `nodes.json`; se faltar algum nó, rode `cloudlab/install_java.sh`.
- [ ] `git pull` e `git push` funcionam sem pedir senha. O auto-save das varreduras depende disso.
- O `bootstrap.sh` grava o seu usuário no `cloudlab/nodes.json`, e por isso as execuções aparecem como `+dirty`. É só isso; o código Java não muda.

## 2. Smoke test (~10 min)

```bash
python3 cloudlab/distributed_orchestrator.py 1 ML-DSA-44 400
DIST_DIR=/proj/ddc-PG0/Marcon/QBFT-Smart-bc177/build/install/QBFT-Smart \
  python3 cloudlab/distributed_orchestrator.py 1 ML-DSA-44 400
```

- [ ] A primeira linha mostra `Bouncy Castle 1.87` e `Bouncy Castle 1.77`, respectivamente.
- [ ] Não aparece `[WARN] client node ... reported no throughput`.
- [ ] Com 9 nós, o 1.77 deve dar perto dos ~4,4 mil op/s da C5.

## 3. Microbenchmarks (~45 min, com o cluster ocioso)

Com 5 nós, tudo (microbenchmarks e as varreduras A, B, C e E) roda em sequência com `./cloudlab/run_bc_campaign_5nodes.sh`, dentro do `tmux`. À mão, em três painéis do `tmux`, em paralelo, antes de qualquer varredura (cada comando alterna as duas versões no mesmo nó):

```bash
ssh 10.10.1.1 /proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/run_micro_bc.sh M1 2
ssh 10.10.1.2 /proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/run_micro_bc.sh M3 1
ssh 10.10.1.3 '/proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/run_micro_bc.sh M4 2 && /proj/ddc-PG0/Marcon/QBFT-Smart/cloudlab/run_micro_bc.sh M2 1'
```

- As saídas ficam em `cloudlab/results/bc_versions/micro/`.
- [ ] O M1 traz a linha `Sign: a different message per signature`, e o M3 termina com `TEST 1: all verifications succeeded (0 failures)`.

## 4. Varreduras (cada uma alterna 1.87 e 1.77)

Em ordem de prioridade. Cada execução leva ~110 s.

| # | Comando | Execuções | Tempo |
|---|---|---|---|
| A | `MODES="1" REPS=2 ./cloudlab/run_bc_compare.sh` | 7 esquemas × 9 níveis × 2 versões × 2 = 252 | ~7,7 h |
| B | `MODES="0 2" CLIENTS="1600" REPS=2 ./cloudlab/run_bc_compare.sh` | 56 | ~1,7 h |
| C | SLH-DSA (abaixo) | 34 | ~1 h |
| D | Só com 9 nós: `MODES="3" CLIENTS="4 40 200 800 1600" ./cloudlab/run_bc_compare.sh` | 70 | ~2,1 h |
| E | Se sobrar tempo: `MODES="1" REPS=1 ./cloudlab/run_bc_compare.sh` (3ª repetição) | 126 | ~3,9 h |

```bash
# C. SLH-DSA
ALGOS="SPHINCS+-SHA-128f" MODES="0 2" CLIENTS="4 40 200 800 1600" ./cloudlab/run_bc_compare.sh   # 20
ALGOS="SPHINCS+-SHA-128f" MODES="1" CLIENTS="4 20 100 400" ./cloudlab/run_bc_compare.sh          # 8
ALGOS="SLH-DSA" MODES="0" CLIENTS="4 100 400" ./cloudlab/run_bc_compare.sh                       # 6 (128s)
```

- A–C somam ~10,5 h; com o setup e os microbenchmarks, ~12 h. A D e a E usam a folga.
- O RSA usa o provedor do Java (SunRsaSign), não o Bouncy Castle. Ele é o controle: deve dar o mesmo nas duas versões. Uma diferença maior que ~5% indica variação do cluster.
- O auto-save faz commit e push a cada esquema. No fim, `git add cloudlab/results && git commit -m "BC 1.77 x 1.87: final results" && git push`.
- A C4 (troca de líder) não precisa ser refeita: a detecção não envolve criptografia, e o custo criptográfico da troca já sai no M4.

## Registro da campanha (preencher)

- Início e fim:
- Nós (quantos; `CLIENT_NODES`):
- Commits (1.87 e 1.77):
- `java -version`:
- Falhas e observações:
