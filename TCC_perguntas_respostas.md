# Perguntas e respostas sobre o TCC

Duas perguntas por seção, com as respostas tiradas da versão atual da tese (13/11/2026). Tente responder antes de abrir cada resposta. Para ver as respostas recolhidas, abra o arquivo no preview de Markdown do VSCode (Ctrl+Shift+V).

---

## Guia rápido: os modos e as operações A1, V1, A2 e V2

Leia isto antes das perguntas. Quase tudo nos resultados depende de saber **qual assinatura é feita ou verificada, por quem e em qual *thread***.

### O caminho de uma requisição no BFT-SMaRt

1. O **cliente** monta a requisição e a envia a todas as réplicas.
2. Cada **réplica** recebe a requisição nas ***threads* do Netty**, as *threads* de rede. São várias, então requisições de clientes diferentes são tratadas **em paralelo**.
3. O **líder** junta as requisições pendentes em um **lote** e envia o lote completo às outras $N-1$ réplicas, na mensagem **PROPOSE**.
4. Cada réplica envia a todas o **WRITE**, que contém só o *hash* do lote.
5. Cada réplica envia a todas o **ACCEPT**, assinado. Com um quórum de ACCEPTs, o lote está decidido.
6. A ***thread* de entrega**, que é **uma só** por réplica, entrega à aplicação as requisições do lote, uma por vez e na ordem decidida. Esse trecho é **sequencial**.
7. A **aplicação**, aqui o servidor de *benchmark*, executa cada requisição e responde ao cliente.

```
Cliente --A1--> [Netty: V1] --> PROPOSE (lote completo) --> WRITE (hash) --> ACCEPT (A2) --> [Entrega: V2] --> resposta
 1 por req.      paralelo        líder -> N-1 réplicas       todos-todos      1 por lote       sequencial
```

### As quatro operações

**A** significa *assinar* e **V**, *verificar*. **Cuidado:** o número **não** indica a mesma assinatura.
- A1 e V1 são as duas pontas da **mesma** assinatura, a da requisição.
- A2 é **outra**, a do ACCEPT.
- V2 verifica uma **terceira**, a que está dentro da carga útil.

| Sigla | O que é | Quem faz | Em qual *thread* | Quantas vezes | Paralela? |
|---|---|---|---|---|---|
| **A1** | O cliente assina a requisição no nível do protocolo, na biblioteca cliente do BFT-SMaRt (`TOMSender`) | Cliente | *Thread* do próprio cliente | 1 por requisição | Sim: cada cliente assina na sua *thread* |
| **V1** | A réplica verifica a assinatura A1 assim que recebe a requisição | Cada réplica | *Threads* do Netty | 1 por requisição, em cada réplica | **Sim** |
| **A2** | A réplica assina a sua mensagem ACCEPT | Cada réplica | *Thread* dedicada, de forma especulativa | **1 por instância**, ou seja, por lote | Amortizada pelo lote |
| **V2** | A aplicação verifica a segunda assinatura, que está **dentro da carga útil** | Cada réplica | ***Thread* de entrega** | 1 por requisição | **Não: sequencial** |

Três detalhes que a banca pode explorar:
- **A assinatura verificada na V2 é gerada uma única vez**, quando cada cliente de *benchmark* inicia, e é reaproveitada em todas as requisições dele. Por isso ela não tem sigla "A": o custo de gerá-la não aparece na medição. O que pesa é verificá-la **em toda requisição**, na *thread* de entrega. Isso está no código ([ThroughputLatencyClient.java](src/main/java/bftsmart/demo/microbenchmarks/ThroughputLatencyClient.java)), e não no texto da tese.
- **A V2 é onde estava o problema do `PQCKeyLoader`.** A cada requisição, o servidor cria um objeto `Signature` e pede a chave pública (`getPublicKey()`). Sem o *cache*, isso relia e decodificava a chave do arquivo toda vez, dentro da etapa sequencial.
- **A A2 está sempre presente**, em todos os modos. É a assinatura das provas de consenso, e só o Modo 0 a mede isoladamente.

### Os quatro modos

O parâmetro `useSignatures` do BFT-SMaRt define três modos (0, 1 e 2). O Modo 3 foi criado neste trabalho e **não é um valor do `useSignatures`**: é o Modo 1 com o cliente de *benchmark* configurado para não colocar a segunda assinatura na carga útil.

#### Modo 0: só as provas de consenso
- **Configuração:** `useSignatures = 0`; a carga útil não tem assinatura.
- **O que acontece:**
  - o cliente não assina nada;
  - a réplica não verifica nada ao receber a requisição;
  - a única assinatura é a **A2**, uma por lote.
- **Bytes de assinatura na requisição:** 0.
- **Pergunta que responde:** quanto custa proteger as provas de consenso com o esquema escolhido?
- **Resultado:**
  - os pós-quânticos ficam com **59% a 88%** do ECDSA, com 1.600 clientes;
  - a ordem segue o **custo de assinar**, porque a A2 fica no caminho crítico de cada instância.

#### Modo 1: autenticação completa
- **Configuração:** `useSignatures = 1`; a carga útil tem uma segunda assinatura.
- **O que acontece:**
  - **A1:** o cliente assina cada requisição;
  - **V1:** as réplicas verificam ao receber, em paralelo;
  - **A2:** o ACCEPT é assinado;
  - **V2:** a aplicação verifica a segunda assinatura na *thread* de entrega, uma requisição por vez.
- **Bytes de assinatura na requisição:** $2|\sigma|$. O líder repassa isso a $N-1$ réplicas, o que dá o modelo $(N-1)\cdot 2|\sigma|$.
- **A ideia:** imitar um serviço que, além do protocolo, valida transações assinadas pelos usuários.
- **Pergunta que responde:** qual é o custo da autenticação completa, com tudo ligado?
- **Resultado:**
  - os pós-quânticos ficam com **27% a 54%** do ECDSA; com o *cache* de chaves, **36% a 111%**;
  - o limite é a **V2**: vazão ≈ 1/(uma verificação + um pequeno custo fixo);
  - o RSA, que tem a verificação mais barata, fica em primeiro, com 3,3 vezes o ECDSA.

#### Modo 2: verificação paralela, sem bytes
- **Configuração:** `useSignatures = 2`, que é um modo de *benchmark* já existente no BFT-SMaRt; a carga útil não tem assinatura.
- **O que acontece:**
  - o cliente **não assina** e nenhuma assinatura viaja;
  - mesmo assim, cada réplica, para cada requisição recebida, verifica nas *threads* do Netty uma **assinatura fixa**, gerada na inicialização, com objetos de verificação separados por *thread*. É uma V1 "de mentira", com o mesmo custo de processamento e sem o tamanho;
  - **A2:** o ACCEPT é assinado.
- **Bytes de assinatura na requisição:** 0.
- **Pergunta que responde:** quanto custa só **processar** a verificação, em paralelo, sem nenhum efeito do tamanho?
- **Resultado:**
  - os pós-quânticos ficam com **54% a 104%** do ECDSA;
  - o ML-DSA-87 fica limitado pelo processador, com cerca de 18,6 núcleos ocupados;
  - os dois Falcon ficam acima do próprio Modo 0, uma anomalia ainda sem explicação.

#### Modo 3: uma assinatura, verificada em paralelo
- **Configuração:** `useSignatures = 1`, com a carga útil **sem** assinatura.
- **O que acontece:**
  - **A1:** o cliente assina cada requisição;
  - **V1:** as réplicas verificam em paralelo;
  - **A2:** o ACCEPT é assinado;
  - **não há V2**.
- **Bytes de assinatura na requisição:** $|\sigma|$.
- **A ideia:** é como a maioria dos sistemas reais, com uma assinatura por requisição verificada na chegada.
- **Pergunta que responde:** o que acontece quando a verificação **sai do caminho sequencial**, mas as assinaturas grandes **continuam viajando** nas requisições?
- **Resultado:**
  - o ECDSA vai a 55 mil operações por segundo, 12 vezes o Modo 1 com *cache*;
  - os pós-quânticos ganham só de 3,6 a 5,9 vezes e ficam com **18% a 42%** do ECDSA;
  - o novo limite é o **processamento do volume de cada instância**, de 20 a 30 ms por MB de lote, e não o enlace.

### Resumo em uma tabela

| | Modo 0 | Modo 1 | Modo 2 | Modo 3 |
|---|---|---|---|---|
| `useSignatures` | 0 | 1 | 2 | 1 |
| Assinatura na carga útil | não | **sim** | não | não |
| A1: cliente assina a requisição | — | sim | — | sim |
| V1: verificação nas *threads* do Netty | — | sim | sim, da assinatura fixa | sim |
| A2: ACCEPT assinado, 1 por lote | sim | sim | sim | sim |
| V2: verificação na *thread* de entrega | — | **sim** | — | — |
| Bytes de assinatura por requisição | 0 | $2\lvert\sigma\rvert$ | 0 | $\lvert\sigma\rvert$ |
| O que limita | consenso (custo de assinar a A2) | **V2 sequencial** | consenso ou processador | processamento do volume de cada lote |

### Como as comparações isolam cada custo

| Comparação | O que muda entre os dois | O que isola |
|---|---|---|
| **Modo 0 → Modo 2** | entra a verificação paralela, sem bytes | o custo de **verificar em paralelo** |
| **Modo 2 → Modo 3** | as assinaturas passam a viajar nas requisições | o efeito de **transmitir** as assinaturas |
| **Modo 2 → Modo 1** | as assinaturas viajam, em dobro, e entra a V2 | **transmitir + verificar em sequência** |
| **Modo 3 → Modo 1** | entra a segunda assinatura com a sua V2 | o efeito da **etapa sequencial** (e de $|\sigma|$ a mais) |

A última linha não está escrita na tese desse jeito, mas decorre da definição do Modo 3.

Frase pronta para a defesa: *"No Modo 1, o gargalo é a V2, porque ela roda na thread de entrega, que é única. A máquina fica quase ociosa e a rede também, mas o sistema não passa de uma verificação por vez."*

---

## Cap. 1 — Introdução

### Abertura

**1. Por que um protocolo BFT precisa de assinaturas digitais, e não só de MACs? Em quais três papéis elas aparecem no BFT-SMaRt?**
<details><summary>Resposta</summary>

Um MAC autentica a mensagem só para quem compartilha a chave, e por isso não serve como prova para um terceiro. Um protocolo BFT precisa de provas transferíveis em vários pontos: os certificados de quórum, a troca de líder e o envio de decisões a uma réplica atrasada. Também precisa que todas as réplicas concordem sobre a validade de uma requisição de cliente.

No BFT-SMaRt, as assinaturas aparecem em três papéis:
1. nas requisições de clientes, quando `useSignatures` está ativo;
2. nas provas de consenso, porque cada réplica assina seu ACCEPT;
3. na troca de líder, porque as mensagens STOP, STOPDATA e SYNC carregam provas assinadas.

</details>

**2. Por que trocar RSA/ECDSA por esquemas pós-quânticos "não é neutro" em desempenho? Quais dimensões mudam, e em que direção?**
<details><summary>Resposta</summary>

O **tamanho** cresce de uma a duas ordens de grandeza. Uma assinatura ECDSA tem cerca de 64–72 B; uma ML-DSA-65 tem 3.309 B; uma SLH-DSA chega a 17 kB.

Os **custos** mudam em direções diferentes:
- a **verificação** fica no mesmo patamar, e o Falcon-512 chega a ser mais rápido que o ECDSA;
- a **assinatura** fica até cerca de 20 vezes mais cara no Falcon-1024, e quatro ordens de grandeza mais cara no SLH-DSA-128s.

Como protocolos BFT trocam mensagens entre todas as réplicas e acumulam assinaturas em certificados de quórum, a suspeita inicial era de que esses efeitos se amplificariam no sistema.

</details>

### 1.1 Problema de pesquisa

**3. Qual lacuna da literatura o trabalho preenche, em uma frase?**
<details><summary>Resposta</summary>

Faltava uma medição de ponta a ponta das primitivas pós-quânticas padronizadas dentro de um protocolo BFT real, sob carga, que identificasse **qual recurso** passa a limitar o desempenho. Os trabalhos anteriores medem primitivas isoladas, estudam o TLS ou simulam *blockchains*.

</details>

**4. Qual era a hipótese do TCC I e o que aconteceu com ela?**
<details><summary>Resposta</summary>

A hipótese era que a rede seria o gargalo: assinaturas grandes, multiplicadas pela comunicação entre todas as réplicas, inflariam os certificados de quórum, fragmentariam pacotes e reduziriam a vazão.

Ela foi **testada e refinada**:
- o volume cresce como previsto, linearmente em $(N-1)\cdot 2|\sigma|$, mas o enlace nunca passou de 8,4% de uso no Modo 1 e de 12% no Modo 3;
- não há fragmentação IP, porque o TCP segmenta as mensagens;
- os certificados de quórum não crescem no caso normal, porque WRITE e ACCEPT levam só *hashes*;
- o gargalo é de processamento: a verificação sequencial no Modo 1 e o processamento do volume de cada instância no Modo 3.

</details>

### 1.2 Objetivos

**5. Qual é o objetivo geral? Qual objetivo específico foi o mais difícil de cumprir, e por quê?**
<details><summary>Resposta</summary>

O objetivo geral é **quantificar e explicar** o impacto de desempenho de adotar assinaturas pós-quânticas no consenso do BFT-SMaRt, identificando os gargalos e os cenários em que a migração é viável.

Resposta sugerida para a segunda parte, que é sua: o mais difícil foi "explicar os resultados com base no código e em modelos simples, distinguindo rede, processamento e serialização". Isso exigiu:
- inspecionar o código, o que revelou o problema do `PQCKeyLoader`;
- usar modelos como a lei do gargalo, os bytes por operação e $C/(2T)$;
- rodar campanhas extras (C4 a C7) para testar as explicações.

</details>

**6. Por que "explicar" os resultados é um objetivo à parte de "medir"? O que isso exigiu além das execuções?**
<details><summary>Resposta</summary>

Medir produz números; explicar exige **atribuir causa**. Para isso foram necessários:
- duas hipóteses concorrentes, H1 e H2, cada uma com previsões verificáveis;
- modos de operação que isolam cada custo;
- métricas de recursos: processador por núcleo e tráfego por máquina;
- modelos: lei de Little, lei do gargalo e bytes por operação;
- inspeção do código;
- campanhas que testaram as explicações. Na C5, o *cache* confirmou a projeção a menos de 5%. O registro de lotes refutou a hipótese inicial para o Falcon no Modo 2.

</details>

### 1.3 Contribuições

**7. Quais são as contribuições, e qual você considera a principal?**
<details><summary>Resposta</summary>

São cinco:
1. integração modular dos esquemas por perfil criptográfico;
2. a metodologia de modos de operação;
3. a avaliação em *bare-metal*: 7 algoritmos, 4 modos, de 4 a 1.600 clientes, de 4 a 10 réplicas, mais de 700 execuções, além de microbenchmarks;
4. a análise de gargalo, que mostra que o limite é o processamento, e não a rede, e valida o modelo de bytes por operação;
5. as recomendações de projeto.

Sugestão de principal: a análise de gargalo. Ela mostra que o limite depende de **onde** a verificação é executada, e não do tamanho das assinaturas nem da rede, o que contraria a intuição inicial.

</details>

**8. De onde vem cada termo do modelo $(N-1)\cdot 2|\sigma|$?**
<details><summary>Resposta</summary>

- **$2|\sigma|$:** no Modo 1, cada requisição carrega duas assinaturas, a do protocolo (A1) e a da carga útil.
- **$(N-1)$:** o líder retransmite cada requisição às outras $N-1$ réplicas na mensagem PROPOSE.

Há ainda um termo fixo, das respostas e dos cabeçalhos. A inclinação medida diferiu de $2|\sigma|$ em 1% (ML-DSA-44) a 11% (Falcon-512).

</details>

---

## Cap. 2 — Fundamentação

### 2.1 Modelos de falha e de sincronia

**9. Qual a diferença entre falha por parada e falha bizantina? Por que a bizantina é a adequada contra atacantes?**
<details><summary>Resposta</summary>

- **Falha por parada:** o processo simplesmente para de responder.
- **Falha bizantina:** o comportamento é arbitrário. O processo pode enviar mensagens contraditórias a destinatários diferentes, omitir mensagens seletivamente ou agir em conluio com outros.

Um atacante que comprometeu um nó pode fazer qualquer coisa com ele. Por isso, só o modelo bizantino cobre intrusões, além de erros de software.

</details>

**10. O que diz o resultado FLP? Como a sincronia parcial o contorna? O que é garantido sempre e o que só nos períodos estáveis?**
<details><summary>Resposta</summary>

**FLP:** em um sistema assíncrono, nenhum protocolo determinístico garante consenso se um único processo puder falhar por parada.

**Sincronia parcial** (Dwork, Lynch e Stockmeyer): o sistema pode se comportar de forma assíncrona por períodos arbitrários, mas eventualmente passa a respeitar limites de tempo desconhecidos.

- A **segurança** (nunca decidir valores conflitantes) é garantida sempre.
- A **vivacidade** (continuar decidindo) é garantida só nos períodos estáveis.

</details>

### 2.2 Consenso e replicação de máquina de estados

**11. Quais são as três propriedades do consenso? Dê um exemplo de violação de cada uma.**
<details><summary>Resposta</summary>

- **Acordo:** dois processos corretos não decidem valores diferentes. Violação: duas réplicas corretas executam requisições diferentes na mesma posição.
- **Validade:** o valor decidido satisfaz um predicado, como ter sido proposto ou ser uma requisição legítima. Violação: decidir uma requisição forjada.
- **Terminação:** todo processo correto acaba decidindo. Violação: o sistema trava sem decidir, como aconteceu com o SLH-DSA e o temporizador de 2 s.

</details>

**12. Por que $N = 3f+1$ e quóruns de $2f+1$? Explique o argumento de interseção com $N=4$.**
<details><summary>Resposta</summary>

Para tolerar $f$ réplicas bizantinas em sincronia parcial, são necessárias pelo menos $3f+1$ réplicas.

O argumento é de interseção: dois quóruns de $2f+1$ réplicas, num conjunto de $3f+1$, compartilham pelo menos $f+1$ réplicas. Logo, há pelo menos uma réplica correta em comum, e ela nunca votaria em dois valores conflitantes.

Com $N=4$ e $f=1$, o quórum é de 3 réplicas. Dois quóruns de 3 dentro de 4 compartilham pelo menos 2 réplicas. No máximo uma delas é bizantina, então pelo menos uma é correta.

</details>

### 2.3 O protocolo PBFT

**13. Descreva as três fases do caso normal e a complexidade de mensagens de cada uma.**
<details><summary>Resposta</summary>

- **Pre-prepare:** o primário atribui um número de sequência à requisição e a envia às réplicas. São $O(N)$ mensagens.
- **Prepare:** cada réplica difunde a todas que aceitou a proposta. Com $2f$ mensagens concordantes, além da proposta, ela sabe que nenhuma outra ordem pode ser preparada na mesma visão. São $O(N^2)$ mensagens.
- **Commit:** cada réplica difunde que a requisição está preparada. Com $2f+1$ mensagens de commit, a requisição é executada. São $O(N^2)$ mensagens.

</details>

**14. Por que o PBFT usa MACs no caso normal? Por que, mesmo assim, as assinaturas continuam necessárias? Cite o problema apontado por Clement et al.**
<details><summary>Resposta</summary>

MACs usam criptografia simétrica e são ordens de grandeza mais baratos que assinaturas. Mas não são transferíveis: uma réplica não consegue provar a uma terceira o que recebeu. Por isso a troca de visão e os certificados precisam de assinaturas.

Clement et al. mostraram outro problema, desta vez com os clientes. Um cliente malicioso pode enviar MACs válidos para algumas réplicas e inválidos para outras, e as réplicas passam a discordar sobre a validade da requisição. Assinar as requisições resolve isso.

</details>

### 2.4.1 BFT-SMaRt: protocolo de ordenação

**15. O que trafega em PROPOSE, em WRITE e em ACCEPT: requisições completas ou resumos?**
<details><summary>Resposta</summary>

- **PROPOSE:** o líder envia o lote com as requisições **completas**, inclusive as assinaturas dos clientes.
- **WRITE:** cada réplica envia a todas o **hash** da proposta.
- **ACCEPT:** ao reunir um quórum de WRITEs iguais, cada réplica envia a todas um ACCEPT assinado. Com um quórum de ACCEPTs, o lote está decidido.

As fases em que todas as réplicas falam com todas carregam só resumos.

</details>

**16. Por que decidir lotes, e não requisições isoladas? Que efeito isso tem sobre o custo de uma assinatura por instância?**
<details><summary>Resposta</summary>

O lote amortiza o custo do protocolo entre muitas operações: as mensagens e a assinatura do ACCEPT valem para o lote inteiro. Uma única assinatura por instância atende a todas as requisições, então, quanto maior o lote, menor o custo por operação. É por isso que o Falcon-1024, com assinatura 20 vezes mais cara que a do ECDSA, perde só 41% da vazão no Modo 0.

</details>

### 2.4.2 Uso de assinaturas

**17. Cada papel das assinaturas exercita qual dimensão de custo: assinar, verificar ou transmitir?**
<details><summary>Resposta</summary>

- **Requisições de clientes:** o cliente assina, as réplicas verificam, e a assinatura é transmitida dentro do lote, multiplicada por $N-1$. Exercita as três dimensões.
- **Provas de consenso:** uma assinatura por instância, amortizada pelo lote. Exercita principalmente o custo de assinar.
- **Troca de líder:** o novo líder verifica as provas recebidas. É uma operação rara.

</details>

**18. O que significa a assinatura do ACCEPT ser "especulativa"? Quando ela continua no caminho crítico?**
<details><summary>Resposta</summary>

A assinatura é calculada em uma *thread* dedicada assim que a proposta chega, em paralelo com a fase WRITE. Mas o ACCEPT só pode ser enviado quando a assinatura estiver pronta.

Se assinar demorar mais que a fase WRITE, que leva uma fração de milissegundo em rede local, a assinatura entra no caminho crítico. Isso acontece com o RSA e com todos os esquemas pós-quânticos, que levam 0,75 ms ou mais.

</details>

### 2.4.3 Arquitetura de execução

**19. Quais *threads* existem (Netty, consenso, entrega)? Por que a de entrega é única?**
<details><summary>Resposta</summary>

- ***Threads* do Netty:** recebem e validam requisições dos clientes em paralelo. É onde ocorre a verificação V1.
- ***Thread* de consenso:** conduz uma instância por vez.
- ***Thread* de entrega:** repassa os lotes decididos à aplicação, na ordem decidida.

A *thread* de entrega é única para garantir execução determinística: todas as réplicas executam as requisições na mesma ordem.

</details>

**20. Por que essa característica é central para interpretar o Modo 1?**
<details><summary>Resposta</summary>

Todo trabalho feito durante a execução de uma requisição roda em uma única *thread*, e no Modo 1 isso inclui a verificação V2 da assinatura na carga útil. Pela lei do gargalo, a vazão fica limitada a $1/D$.

O resultado é que o processador como um todo fica quase ocioso (uma *thread* equivale a 2,5% de 40) e a rede também, mas o sistema está saturado.

</details>

### 2.5 Assinaturas digitais e a ameaça quântica

**21. O que Shor quebra? Por que Grover é bem menos grave?**
<details><summary>Resposta</summary>

O algoritmo de Shor (1994) resolve a fatoração e o logaritmo discreto em tempo polinomial em um computador quântico. Isso quebra o RSA e o ECDSA: a chave privada passa a poder ser derivada da pública.

O algoritmo de Grover acelera a busca exaustiva só de forma **quadrática**. Ele afeta pouco as cifras simétricas e as funções de *hash*, e basta usar parâmetros maiores, sem mudar de paradigma.

</details>

**22. Para assinaturas, qual é o risco real, falsificação ou decifração retroativa? Por que isso justifica migrar já? Qual é o cronograma do NIST?**
<details><summary>Resposta</summary>

O risco é a **falsificação**, e não a decifração retroativa. Mesmo assim, há motivo para migrar já:
- chaves de longa duração, como as identidades das réplicas, e provas que precisam valer por anos deixam de ser seguras no momento em que um computador quântico capaz de quebrá-las existir;
- migrar um sistema leva anos;
- as estimativas de recursos caem: cerca de 20 milhões de qubits em 2019 e menos de 1 milhão em 2025.

Cronograma do NIST (IR 8547): os algoritmos vulneráveis serão descontinuados a partir de 2030 e proibidos a partir de 2035.

</details>

### 2.6 Assinaturas pós-quânticas padronizadas

**23. O que são as categorias de segurança 1 a 5, e com o que cada uma é comparada?**
<details><summary>Resposta</summary>

São definidas por comparação com ataques a primitivas simétricas:
- **1:** busca de chave no AES-128;
- **3:** AES-192;
- **5:** AES-256;
- **2 e 4:** busca de colisão no SHA-256 e no SHA-384.

Na tese:
- Falcon-512 e SLH-DSA-128: categoria 1;
- ML-DSA-44: 2;
- ML-DSA-65: 3;
- ML-DSA-87 e Falcon-1024: 5.

</details>

**24. Quais padrões o NIST publicou em 2024, e qual é a situação do Falcon?**
<details><summary>Resposta</summary>

Em 2024 saíram três padrões: FIPS 203 (ML-KEM, para estabelecimento de chaves), FIPS 204 (ML-DSA) e FIPS 205 (SLH-DSA).

O Falcon foi selecionado e está em padronização como FN-DSA, ainda sem padrão publicado. Por isso a tese cita a especificação do Falcon.

</details>

### 2.6.1 ML-DSA

**25. Explique o "Fiat-Shamir com abortos" e por que ele torna o tempo de assinatura variável.**
<details><summary>Resposta</summary>

O assinante segue estes passos:
1. sorteia um vetor de mascaramento;
2. calcula um compromisso;
3. deriva um desafio do *hash* da mensagem e do compromisso;
4. combina o desafio com a chave secreta.

Se o resultado puder revelar informação sobre a chave, ele é **descartado** e o processo recomeça. Esse é o "aborto", uma amostragem por rejeição. Como o número de tentativas varia, o tempo de assinatura também varia.

A verificação recalcula o compromisso e confere o *hash*. As operações usam NTT e são rápidas.

</details>

**26. O ML-DSA assina de forma determinística. Que cuidado isso exigiu no microbenchmark M1?**
<details><summary>Resposta</summary>

No BC 1.77, a mesma mensagem sempre leva ao mesmo número de tentativas. Assinar sempre a mesma mensagem mediria uma única "sorte" da rejeição; com mensagem fixa, o ML-DSA-87 variou de 0,55 a 1,9 vez a média.

Por isso o M1 assina uma mensagem **diferente** a cada operação (250 bytes) e usa a média de duas execuções.

</details>

### 2.6.2 Falcon

**27. O que é *hash-and-sign* com armadilha em reticulados NTRU? Por que as assinaturas são as menores?**
<details><summary>Resposta</summary>

A chave privada é uma base curta do reticulado NTRU, a "armadilha". Assinar é usar essa base para amostrar, a partir do *hash* da mensagem, um vetor curto com distribuição gaussiana discreta, pela amostragem rápida de Fourier.

A assinatura é esse vetor curto, comprimido. Por isso é a menor entre os esquemas pós-quânticos: cerca de 666 B no Falcon-512, e 655 B medidos.

</details>

**28. Por que a assinatura do Falcon é lenta e delicada de implementar com segurança?**
<details><summary>Resposta</summary>

A amostragem gaussiana exige aritmética de ponto flutuante de precisão dupla. Implementar isso de forma resistente a ataques de canal lateral é difícil, e em implementações portáveis, como a do Bouncy Castle em Java, fica lento: 1,64 ms no Falcon-512, praticamente o tempo do RSA, e 3,3 ms no Falcon-1024. A verificação, por outro lado, é simples e rápida.

</details>

### 2.6.3 SLH-DSA

**29. Por que a segurança do SLH-DSA é considerada conservadora, e qual é o preço disso?**
<details><summary>Resposta</summary>

A segurança depende **só** de propriedades da função de *hash*, sem problemas algébricos como os de reticulados. É a hipótese mais fraca possível.

O preço:
- assinaturas grandes: 7.856 B na variante "s" e 17.088 B na "f";
- assinatura cara, com milhares de avaliações de *hash*: 1,79 s na 128s e 79 ms na 128f.

A chave pública tem só 32 B.

</details>

**30. Qual a diferença entre as variantes "s" e "f"?**
<details><summary>Resposta</summary>

- **"s" (*small*):** otimizada para tamanho. A assinatura tem 7.856 B, mas leva 1,79 s.
- **"f" (*fast*):** otimizada para velocidade. Assina em 79 ms, mas a assinatura tem 17.088 B.

As duas combinam WOTS+ e FORS em uma hiperárvore de Merkle; o que muda são os parâmetros da árvore.

</details>

### 2.7 Mensagens grandes em redes TCP/IP

**31. Qual a diferença entre fragmentação IP e segmentação TCP? Por que a ideia de "fragmentação" do TCC I não se aplica ao BFT-SMaRt?**
<details><summary>Resposta</summary>

- **Fragmentação IP:** um datagrama maior que a MTU é dividido em fragmentos, que só são remontados no destino. Perder um fragmento invalida o datagrama inteiro.
- **Segmentação TCP:** o TCP trata os dados como um fluxo e o divide em segmentos do tamanho do MSS, que cabem na MTU. Não há fragmentação IP.

O BFT-SMaRt usa TCP. Logo, mensagens maiores significam mais bytes, mais pacotes e mais processamento, e não fragmentação.

</details>

**32. Quantos segmentos ocupa uma mensagem de 3,3 kB com MTU de 1.500 bytes? Qual é, então, o efeito real de mensagens maiores?**
<details><summary>Resposta</summary>

O MSS fica em cerca de 1.460 B (1.500 menos 40 B de cabeçalhos IP e TCP). Como $3.300/1.460 \approx 2,3$, a mensagem ocupa **3 segmentos**.

O efeito real é mais bytes, mais pacotes e mais processamento por mensagem.

</details>

### 2.8 Conceitos de avaliação de desempenho

**33. Enuncie a lei de Little para um sistema fechado. Como ela serve para checar as medições?**
<details><summary>Resposta</summary>

Em um sistema fechado sem tempo de espera, $C = X \cdot R$: o número de clientes é igual à vazão vezes a latência média.

Usos na tese:
- **Checar as medições:** na C1, com 1.600 clientes, $X\cdot R$ ficou entre 1.508 e 1.606, a até 6% do esperado.
- **Descartar uma métrica:** com o contador da réplica, o produto dava só 40% a 68% de $C$, então ele foi descartado.
- **Prever a latência depois da saturação:** $R = C/X$. Para o ML-DSA-87, a previsão foi 1,48 s e a medição, 1,47 s.

</details>

**34. O que é a lei do gargalo ($X \le 1/D$)? Como ela permite inferir uma etapa sequencial a partir da vazão?**
<details><summary>Resposta</summary>

Se uma etapa que atende uma operação por vez exige $D$ segundos por operação, a vazão não passa de $1/D$. No sentido inverso, $D = 1/X_{\mathrm{sat}}$.

O raciocínio é: se $D$ coincide com o custo de uma operação conhecida executada em uma *thread*, e o processador como um todo e a rede estão longe de saturar, então a etapa limitante é sequencial.

Exemplo, ECDSA no Modo 1: $X_{\mathrm{sat}} = 3.993$, logo $D = 250$ µs. A verificação custa 200 µs.

</details>

---

## Cap. 3 — Trabalhos relacionados

### 3.1 Custo isolado das primitivas

**35. O que Raavi et al. e Schemitt et al. mediram? O que esses trabalhos não capturam?**
<details><summary>Resposta</summary>

- **Raavi et al.:** compararam os três finalistas de assinatura do NIST (Dilithium, Falcon e Rainbow) em segurança e desempenho, inclusive no TLS 1.3. Não há esquema dominante: o Dilithium foi o mais rápido, e o Falcon gerou os menores certificados.
- **Schemitt et al.:** mediram sete esquemas, nos níveis 1 a 5, contra o ECDSA, e projetaram os custos em uma simulação de *blockchain*. O ML-DSA verificou mais rápido que o ECDSA, e os autores desaconselham o SLH-DSA quando o desempenho é prioridade.

O que eles não capturam: em que *thread* cada operação roda, quantas vezes cada assinatura é transmitida e os custos fixos de cada chamada à biblioteca.

</details>

**36. Dê um exemplo do seu trabalho de efeito invisível em microbenchmark.**
<details><summary>Resposta</summary>

Há três bons exemplos:
1. **O `PQCKeyLoader`**, que relia e decodificava a chave a cada requisição. Isso somava de 267 a 349 µs por operação na etapa sequencial.
2. **A verificação V2 na *thread* única de entrega.** O hardware verifica de 31 a 79 mil assinaturas por segundo com 20 *threads*, mas o Modo 1 entregou só de 1 a 2 mil operações por segundo.
3. **O processamento proporcional ao volume no Modo 3**, de 20 a 30 ms por MB de lote.

</details>

### 3.2 Protocolos de rede

**37. O que Paquin et al. e Sikeridis et al. concluíram sobre TLS 1.3 pós-quântico?**
<details><summary>Resposta</summary>

- **Paquin et al.:** perdas de pacotes acima de 3% a 5% afetam muito os algoritmos cujas mensagens ocupam muitos pacotes. Em condições reais de rede, a latência esconde a maior parte do custo dos algoritmos lentos de computar.
- **Sikeridis et al.:** Dilithium e Falcon são os candidatos mais viáveis. Cadeias de certificados grandes podem exceder a janela inicial de congestionamento do TCP e acrescentar viagens de ida e volta ao *handshake*.

</details>

**38. Por que essas conclusões não se transferem diretamente ao BFT-SMaRt?**
<details><summary>Resposta</summary>

Esses estudos tratam do **estabelecimento de sessão**. No BFT-SMaRt, as conexões entre réplicas são de longa duração e as mensagens assinadas circulam continuamente. O custo que importa é o do processamento e da transmissão em **regime permanente**, e não o do *handshake* ou da janela inicial.

</details>

### 3.3 *Blockchains* e registros distribuídos

**39. O que é o PQFabric, e qual custo indireto ele revelou?**
<details><summary>Resposta</summary>

É um Hyperledger Fabric com assinaturas híbridas, uma clássica e uma pós-quântica (Holcomb et al.). Com o algoritmo adequado, o desempenho foi comparável ao do Fabric original.

O custo indireto: chaves e assinaturas grandes aumentaram o tempo de *hashing* a ponto de, em alguns casos, ele ficar comparável ao tempo de assinar ou verificar. É um custo que não aparece em microbenchmarks.

</details>

**40. Em que seu trabalho difere de Gomes et al. e de Allende et al.?**
<details><summary>Resposta</summary>

- **Gomes et al.:** é uma revisão sistemática de 29 estudos sobre consenso pós-quântico. Consolida a literatura, sem medições novas.
- **Allende et al.:** implantaram uma arquitetura pós-quântica em uma *blockchain* permissionada baseada em Ethereum, com assinaturas pós-quânticas nas transações e canais pós-quânticos, e mostraram que ela é viável. O foco é em transações e canais.
- **Este trabalho:** mede, sob carga controlada, as assinaturas pós-quânticas nas mensagens do **próprio protocolo de ordenação**. Separa as provas de consenso da autenticação de clientes e atribui a degradação a recursos específicos.

</details>

### 3.4 Mitigações arquiteturais

**41. Por que agregação ou assinatura de limiar (HotStuff) não resolve o problema pós-quântico hoje?**
<details><summary>Resposta</summary>

Essas técnicas representam $2f+1$ votos com um único artefato de tamanho constante, o que deixa a comunicação linear. Mas dependem de esquemas baseados em emparelhamentos sobre curvas elípticas, como o BLS, que o algoritmo de Shor quebra. Ainda não existem equivalentes pós-quânticos padronizados e compactos.

Por isso, protocolos com assinaturas individuais, como o BFT-SMaRt, são o caso relevante hoje.

</details>

**42. O que propõe o CAD? Por que seu trabalho é "complementar" a ele?**
<details><summary>Resposta</summary>

O CAD (Ko e Choi, *preprint*) cria, na camada de execução, um resumo de tamanho fixo dos resultados da admissão de transações. O consenso passa a concordar só sobre a raiz desse resumo, e os validadores deixam de registrar permanentemente o material de assinatura. Segundo os autores, isso vale para qualquer esquema de assinatura.

O trabalho é complementar porque mede a **substituição direta**, que é a linha de base. Ela mostra qual recurso precisa ser aliviado. No Modo 1, por exemplo, reduzir só os bytes não bastaria, porque o gargalo é a verificação sequencial.

</details>

### 3.5 Síntese

**43. Quais são os três elementos que diferenciam seu trabalho dos anteriores?**
<details><summary>Resposta</summary>

1. a integração dos esquemas padronizados em um protocolo BFT real;
2. a medição de ponta a ponta sob carga crescente, em infraestrutura dedicada (*bare-metal*);
3. uma análise que atribui a degradação a recursos específicos: rede, processamento paralelo ou etapa sequencial.

</details>

**44. Se um avaliador disser "isso é só um *benchmark*", como você defende a contribuição?**
<details><summary>Resposta</summary>

Não é só medir. Há quatro argumentos:
1. **Desenho experimental:** modos que isolam cada custo, e hipóteses concorrentes com previsões verificáveis.
2. **Explicações testadas:**
   - a projeção do *cache* foi confirmada a menos de 5%;
   - a hipótese inicial sobre o Falcon foi refutada;
   - o modelo de bytes foi validado com erro de 1% a 11%;
   - o modelo $C/(2T)$ do Modo 3 errou cerca de 1%.
3. **Resultado contraintuitivo:** o limite não é a rede, e sim **onde** a verificação roda.
4. **Recomendações:** os resultados levam a recomendações de projeto concretas.

</details>

---

## Cap. 4 — Integração

### 4.1 Seleção do esquema por perfil criptográfico

**45. Por que criar o `cryptoProfile` em vez de usar os parâmetros originais do BFT-SMaRt?**
<details><summary>Resposta</summary>

Os parâmetros originais (algoritmo, provedor e carregador de chaves) são independentes, o que permite combinações inconsistentes, como um algoritmo com um carregador de outro tipo.

O perfil define os três itens de forma coerente: o nome na JCA, o provedor e o carregador. Isso torna a troca de esquema segura e reprodutível; os *scripts* só mudam uma linha.

</details>

**46. Por que o nível do ML-DSA (44/65/87) vem da chave, e não do nome do algoritmo na JCA? Por que usar o BC 1.77, que segue os rascunhos dos padrões, não invalida os resultados?**
<details><summary>Resposta</summary>

No provedor BC, o algoritmo se chama sempre "Dilithium". O conjunto de parâmetros (dilithium2, dilithium3 ou dilithium5) faz parte da chave, e o mesmo objeto `Signature` produz ML-DSA-44, 65 ou 87 conforme a chave usada. Por isso o nível é escolhido na geração das chaves.

O BC 1.77 segue os rascunhos do FIPS 204 e do FIPS 205, mas os parâmetros e os tamanhos são os finais (2.420, 3.309 e 4.627 B). As pequenas diferenças de formato não alteram os custos de forma relevante.

</details>

### 4.2 Provedores criptográficos

**47. O que é um provedor JCA? Por que foi preciso registrar o BC e o BCPQC?**
<details><summary>Resposta</summary>

Um provedor é uma implementação plugável dos algoritmos que fica por trás das interfaces padrão da JCA, como `Signature` e `KeyFactory`.

Os provedores nativos da JVM não implementam esquemas pós-quânticos. Por isso foram registrados:
- o **BC**, que também oferece ECDSA sobre a curva secp256k1;
- o **BCPQC**, com Falcon, Dilithium e SPHINCS+.

O registro é feito com `Security.addProvider`, na inicialização da `TOMUtil`.

</details>

**48. Por que alterar a `TOMUtil` bastou para todo o protocolo passar a usar o novo esquema?**
<details><summary>Resposta</summary>

A `TOMUtil` centraliza as operações criptográficas. O método `getSigEngine` cria os objetos de assinatura com o par (algoritmo, provedor) do perfil, e `signMessage` e `verifySignature` são usados por todo o protocolo. Mudar esse ponto propaga a troca para o código inteiro, sem alterar a lógica do consenso. É isso que a tese chama de substituição direta.

</details>

### 4.3 Geração e carregamento de chaves

**49. Como funcionam o `PQCKeyGenerator` e o `PQCKeyLoader`?**
<details><summary>Resposta</summary>

- **`PQCKeyGenerator`:** roda antes da implantação. Gera os pares de chaves de réplicas e clientes para um perfil e os grava em `config/keysPQC/<perfil>/`, com as chaves públicas em X.509 e as privadas em PKCS#8.
- **`PQCKeyLoader`:** implementa a interface `KeyLoader` do BFT-SMaRt. Lê esses arquivos, reconstrói as chaves com a `KeyFactory` do BCPQC e informa o nome do algoritmo na JCA. É instanciado por reflexão a partir do perfil.

</details>

**50. Qual era o defeito do `PQCKeyLoader`? Por que só apareceu no Modo 1, e como foi corrigido?**
<details><summary>Resposta</summary>

**O defeito:** ele não guardava as chaves em memória. Cada chamada a `getPublicKey` relia o arquivo e decodificava a chave de novo.

**Por que só no Modo 1:** em quase todo o protocolo, as chaves são obtidas uma única vez. Mas o servidor de *benchmark* do Modo 1 obtém a chave pública a **cada requisição**, para a verificação V2, que roda na *thread* de entrega. Isso somava de 267 a 349 µs por operação justamente na etapa sequencial.

**A correção:** um *cache* de chaves na classe `Configuration`, controlado por `system.communication.keyCache`, usado a partir da C5. Com ele, a vazão do Falcon-512 e do ML-DSA-44 dobrou.

</details>

### 4.4 Pontos de uso das assinaturas e modos de operação

**51. Descreva os quatro modos em termos de A1, V1, A2, V2 e bytes por requisição.**
<details><summary>Resposta</summary>

| Modo | O que exercita | Bytes de assinatura por requisição |
|---|---|---|
| **0** | só A2 (ACCEPT assinado por instância) | 0 |
| **1** | A1 (cliente assina), V1 (verificação paralela no Netty), A2 e V2 (segunda assinatura, na carga útil, verificada na *thread* de entrega) | $2\lvert\sigma\rvert$ |
| **2** | V1 sobre uma assinatura fixa gerada na inicialização, com objetos por *thread*, mais A2; os clientes não assinam | 0 |
| **3** | A1, V1 e A2, sem V2 | $\lvert\sigma\rvert$ |

</details>

**52. Qual comparação entre modos isola (a) a verificação paralela, (b) o efeito de transmitir, (c) transmitir somado a verificar em sequência?**
<details><summary>Resposta</summary>

- **(a)** Modo 0 contra Modo 2.
- **(b)** Modo 2 contra Modo 3.
- **(c)** Modo 2 contra Modo 1.

</details>

### 4.5 Instrumentação

**53. Por que o cliente roda por tempo (60 s, descartando os 30 primeiros), e não por número de operações?**
<details><summary>Resposta</summary>

Rodar por tempo dá a mesma duração e uma janela estável comparável para esquemas com vazões muito diferentes, de 1 mil a 66 mil operações por segundo. Os 30 s iniciais são descartados porque incluem o aquecimento: o compilador JIT da JVM, as conexões e a formação de filas e lotes.

A vazão é o número de operações concluídas na janela dividido pela sua duração. A latência é medida por um cliente amostrador.

</details>

**54. O que o registro de lotes das campanhas C5 a C7 permitiu concluir que antes não era possível?**
<details><summary>Resposta</summary>

O registro guarda, a cada segundo, as instâncias concluídas e o tamanho médio dos lotes. Ele permitiu:
1. **Refutar a hipótese inicial para o Falcon no Modo 2.** Os lotes eram **menores** que no Modo 0 (cerca de 720 contra 800 requisições), mas havia mais instâncias por segundo (87 contra 60).
2. **Medir a duração das instâncias no Modo 3:** de 54 a 83 ms com ML-DSA, contra 8,7 ms com ECDSA. Com isso, o modelo $C/(2T)$ foi validado com erro de cerca de 1%.
3. **Confirmar diretamente** que a réplica 0 foi a líder durante toda a medição.

Na C4, as réplicas também passaram a registrar o instante de cada etapa da troca de líder.

</details>

### 4.6 Validação funcional

**55. Como a integração foi validada, inclusive no caminho de recuperação?**
<details><summary>Resposta</summary>

A validação usou o contador replicado de exemplo do BFT-SMaRt, com 4 réplicas em uma máquina. Com RSA, ECDSA, Falcon-512 e ML-DSA-65, os incrementos foram ordenados e executados de forma consistente em todas as réplicas.

Ainda no TCC I, com Falcon-512, foi provocada a falha do líder. As réplicas detectaram a falha pelo temporizador, trocaram as mensagens assinadas de sincronização, elegeram um novo líder e retomaram o processamento.

</details>

**56. Por que o SLH-DSA não completou nem a primeira operação?**
<details><summary>Resposta</summary>

No SLH-DSA-128s, cada assinatura leva cerca de 1,8 s, perto do temporizador padrão de requisições, que é de 2 s. As réplicas suspeitaram do líder antes de a instância terminar e iniciaram trocas de regência sucessivas. Essas mensagens também precisam ser assinadas, cada uma ao custo de mais 1,8 s. O cliente desistiu depois de 40 s.

Por isso o SLH-DSA foi avaliado à parte, na C7, com o temporizador em 15 s.

</details>

---

## Cap. 5 — Metodologia

### 5.1 Hipóteses

**57. Enuncie H1 e H2, com as previsões verificáveis de cada uma.**
<details><summary>Resposta</summary>

**H1, gargalo de rede.** Se fosse verdadeira:
- a vazão cairia com o tamanho da assinatura e com $N$;
- o enlace do líder se aproximaria da capacidade na saturação;
- a diferença entre o Modo 1 e o Modo 2 cresceria com $N$.

**H2, gargalo de processamento.** Se fosse verdadeira:
- a vazão de saturação acompanharia o custo criptográfico, mesmo com mensagens de tamanho igual;
- o enlace ficaria longe da saturação.

</details>

**58. Por que H1 e H2 não são mutuamente exclusivas?**
<details><summary>Resposta</summary>

Os dois efeitos existem ao mesmo tempo, e cada um pode dominar em um modo ou em uma escala diferente. Em um enlace lento, ou depois de reduzir o custo por byte, a rede poderia limitar o sistema. O objetivo era descobrir qual efeito domina em cada caso.

O Modo 3 mostrou um caso intermediário: o tamanho importa, mas pelo processamento, e não pela rede.

</details>

### 5.2 Ambiente experimental

**59. Por que *bare-metal*? O que poderia dar errado com máquinas virtuais?**
<details><summary>Resposta</summary>

*Bare-metal* dá acesso exclusivo às máquinas, sem virtualização e sem vizinhos. Em máquinas virtuais, a disputa de processador, *cache* e rede com outras VMs, o *hypervisor* e o compartilhamento excessivo de recursos causariam variações que poderiam ser confundidas com o efeito das primitivas.

</details>

**60. Por que réplicas e clientes ficam em máquinas separadas?**
<details><summary>Resposta</summary>

Para que a geração de carga não disputasse processador nem rede com as réplicas. Isso pesa porque assinar requisições é caro com RSA e com Falcon. A organização ficou assim:
- cada réplica em uma máquina exclusiva;
- os clientes divididos entre 4 máquinas;
- uma máquina separada para coordenar os experimentos.

</details>

### 5.3 Configuração do sistema

**61. Por que a carga útil é vazia? Que limitação essa escolha traz?**
<details><summary>Resposta</summary>

Com a carga útil vazia, o tamanho das mensagens é quase só o das assinaturas, o que **maximiza a sensibilidade** ao efeito estudado. E como o servidor não executa lógica de aplicação, todo o custo medido é do protocolo e da criptografia.

A limitação é de validade de construto: cargas úteis reais diluiriam o efeito do tamanho, inclusive a perda relativa observada no Modo 3.

</details>

**62. Por que um único par de chaves por esquema não altera o custo medido?**
<details><summary>Resposta</summary>

O custo de assinar e de verificar depende dos parâmetros do esquema, como as dimensões e o nível de segurança, e não da chave específica. O carregamento de chaves é um custo separado, discutido na questão 50.

</details>

### 5.4 Fatores, níveis e campanhas

**63. Por que não foi feito um fatorial completo? Quantas combinações ele teria?**
<details><summary>Resposta</summary>

Seriam 7 algoritmos × 4 modos × 9 níveis de clientes × 3 valores de $N$ = **756 combinações**, cada uma com vários minutos de execução, mais as repetições. Era inviável, e por isso os experimentos foram organizados em campanhas complementares.

</details>

**64. Qual a diferença de propósito entre C1–C3 e C4–C7? Dê um exemplo de campanha que testou uma explicação.**
<details><summary>Resposta</summary>

**C1 a C3 caracterizam o sistema:**
- C1: carga crescente com $N=4$;
- C2: escalabilidade com $N$ de 4, 7 e 10;
- C3: curva de saturação com $N=7$.

**C4 a C7 testam explicações e projeções:**
- C5: testou o problema do carregador de chaves, e a projeção bateu a menos de 5%; também introduziu o registro de lotes;
- C6: testou a previsão de que, sem o gargalo sequencial, o tamanho passaria a importar (Modo 3 mais o controle);
- C4: falha do líder;
- C7: SLH-DSA com o temporizador em 15 s.

</details>

### 5.5 Métricas

**65. Por que a vazão é medida nos clientes, e não no contador da réplica?**
<details><summary>Resposta</summary>

A vazão nos clientes reflete o serviço efetivamente entregue. O contador da réplica subestimava a vazão em taxas altas: nos Modos 0 e 2, com 1.600 clientes, o produto entre ele e a latência dava só de 40% a 68% de $C$, violando a lei de Little. Com a vazão dos clientes, o produto ficou a até 6% de $C$.

</details>

**66. Como você calcula os "bytes por operação" do líder e o tempo de serviço $D$?**
<details><summary>Resposta</summary>

- **Bytes por operação:** taxa de transmissão do líder na interface experimental (média na janela estável) dividida pela vazão.
- **Tempo de serviço:** $D = 1/X$ na saturação, ou seja, o tempo que cada operação consumiria de uma etapa sequencial para produzir a vazão observada.

</details>

### 5.6 Qualidade dos dados

**67. Quais são as três verificações de qualidade? O que a lei de Little revelou sobre o contador da réplica?**
<details><summary>Resposta</summary>

1. **Lei de Little:** com 1.600 clientes, $X\cdot R$ ficou entre 1.508 e 1.606. A mesma verificação mostrou que o contador da réplica subestima a vazão, dando de 40% a 68% de $C$.
2. **Variação entre repetições na C1:** mediana de 1,7%, máximo de 11,5%, e no máximo 7,8% a partir de 400 clientes.
3. **Variação entre campanhas:**
   - a C2 deu vazões de 2% a 12% menores que a C1, com mediana de 4,6%;
   - a C5 reproduziu os Modos 0 e 2 da C1 a no máximo 2,6%.

   Por isso, as comparações entre valores de $N$ são feitas sempre dentro da mesma campanha.

</details>

**68. Como você sabe que não houve troca de líder nas medições? E o que aconteceu com a primeira série do Modo 2?**
<details><summary>Resposta</summary>

**Troca de líder:**
- **C1 a C3:** só o líder difunde os lotes completos, então é a réplica que mais transmite. Nas 394 execuções válidas, a réplica 0, líder inicial, foi a que mais transmitiu durante toda a janela, sem interrupções de tráfego.
- **C5 a C7:** o registro de lotes mostra a réplica 0 propondo instâncias durante toda a medição.

**Primeira série do Modo 2:** um erro no *script* de orquestração iniciava as réplicas esperando requisições assinadas, mas, no Modo 2, os clientes não assinam. Houve exceções de verificação e uso de recursos perto de zero. A série foi descartada e repetida depois da correção.

</details>

---

## Cap. 6 — Resultados

### 6.1 Custo isolado das primitivas

**69. Quais são as três observações sobre tamanho, verificação e assinatura? Qual esquema pós-quântico verifica mais rápido que o ECDSA?**
<details><summary>Resposta</summary>

1. **Tamanho:** os esquemas de reticulados têm assinaturas de 9 vezes (Falcon-512) a 64 vezes (ML-DSA-87) maiores que a do ECDSA. O SLH-DSA chega a 237 vezes.
2. **Verificação:** fica no mesmo patamar da clássica.
   - O Falcon-512 verifica 11% mais rápido que o ECDSA (177,7 contra 200 µs).
   - O ML-DSA-44 é só 4% mais lento.
   - O ML-DSA-87 fica abaixo de 3 vezes o ECDSA.
   - O RSA tem a verificação mais barata de todas (63 µs).
3. **Assinatura:** varia muito e não acompanha o tamanho.
   - ML-DSA-44: 755 µs, 4,6 vezes o ECDSA.
   - Falcon-512: 1,64 ms, praticamente o mesmo que o RSA.
   - Falcon-1024: 3,3 ms.

O esquema pós-quântico que verifica mais rápido que o ECDSA é o **Falcon-512**.

</details>

**70. Por que o SunEC foi cerca de 10 vezes mais lento que o BC, e o que isso implica para a escolha de implementação?**
<details><summary>Resposta</summary>

O SunEC, com a curva P-256, foi 6,3 vezes mais lento para assinar e 9,9 vezes para verificar que o BC com secp256k1. As duas curvas têm o mesmo nível de segurança clássico, então a diferença vem da **implementação**.

Implicações:
- a escolha do provedor pode pesar tanto quanto a do algoritmo;
- os resultados refletem o BC em Java;
- implementações nativas podem mudar as proporções, sobretudo na assinatura do Falcon.

</details>

### 6.2 Tamanho da mensagem versus custo de verificação

**71. O que a linha "sem criptografia" isola? Quanto custaram os 4,6 kB a mais?**
<details><summary>Resposta</summary>

Ela isola o custo puro do tamanho. Acrescentar 4,6 kB elevou o custo de 1,5 para 5,3 µs por mensagem, ou seja, cerca de 3,8 µs a mais. Para comparar, transmitir 4.877 B a 10 Gbit/s leva 3,9 µs. Os dois valores são de uma a duas ordens de grandeza menores que verificar uma assinatura, que custou de 59 a 585 µs.

</details>

**72. Por que, no Falcon-512 e no ML-DSA-44, a mensagem preenchida foi mais rápida, e o que você conclui disso?**
<details><summary>Resposta</summary>

A diferença entre as mensagens naturais e as preenchidas variou de −20% a +24%, sem relação com o número de bytes acrescentados. Isso mostra que, nessa escala, o efeito do tamanho é **encoberto** pelo custo da verificação e pelo ruído de medição.

A conclusão é que, mensagem a mensagem, o processamento domina. O tamanho só pesa quando é multiplicado pelo número de destinatários e pelo volume do lote.

</details>

### 6.3 Paralelismo e verificação em lote

**73. Como o *speedup* se comportou? Por que a comparação entre esquemas usa a faixa de 1 a 16 *threads*?**
<details><summary>Resposta</summary>

O *speedup* foi:
- quase linear até 16 *threads*: de 14,8 a 16,3 em todos os esquemas;
- com 20 *threads*, uma por núcleo físico: de 17,5 (ECDSA) a 18,3 (ML-DSA-87);
- com 40 *threads*, usando o *hyper-threading*: de 21 a 25.

A exceção foi o **Falcon-512**, que ficou acima da linha ideal a partir de 20 *threads* e chegou a 47 com 40. O efeito se repetiu em outra máquina e está ligado ao compartilhamento dos núcleos físicos. Frequência, coleta de lixo e efeitos de NUMA foram descartados, mas o mecanismo não foi identificado.

Por isso a comparação entre esquemas usa a faixa de 1 a 16 *threads*, em que todos escalam da mesma forma.

</details>

**74. Por que verificar um lote em sequência é um problema? Use o exemplo de 2.048 assinaturas ML-DSA-87.**
<details><summary>Resposta</summary>

A biblioteca não tem verificação em lote com custo amortizado. Uma etapa que verifica um lote em sequência paga o custo integral de cada assinatura, e o tempo cresce linearmente: 500 assinaturas ML-DSA-87 levaram 294,6 ms, ou 589 µs cada.

Um lote completo de 2.048 requisições levaria mais de 1 s. Em paralelo, o custo se divide entre os núcleos.

</details>

### 6.4.1 Modo 0: assinatura das provas de consenso

**75. Por que a ordem dos esquemas segue o custo de assinatura, e não o tamanho?**
<details><summary>Resposta</summary>

As instâncias são executadas uma de cada vez, e a assinatura do ACCEPT, embora especulativa, fica no caminho crítico sempre que demora mais que a fase WRITE. Assim, a duração da instância, e com ela a vazão, segue o custo de assinar:

ECDSA (166 µs) > ML-DSA-44 (755) > ML-DSA-65 (1.197) > ML-DSA-87 (1.455) > Falcon-512 ≈ RSA (1.644 e 1.717) > Falcon-1024 (3.302).

O tamanho não explica essa ordem, e a verificação também não: o Falcon-512 tem assinatura menor e verificação mais rápida que todas as variantes do ML-DSA e mesmo assim ficou atrás delas.

</details>

**76. Por que o Falcon-1024, com assinatura 20 vezes mais cara, perde só 41%? Por que a perda é maior com 40 clientes?**
<details><summary>Resposta</summary>

Por causa da **amortização**: uma assinatura por instância atende ao lote inteiro, e com 1.600 clientes os lotes são grandes e diluem o custo. O Falcon-1024 fica com 59% da vazão do ECDSA, e não com 5%.

Com 40 clientes, os lotes são pequenos e o custo por operação sobe:

| Esquema | 40 clientes | 1.600 clientes |
|---|---|---|
| ML-DSA-44 | 39% do ECDSA | 88% |
| Falcon-1024 | 18% do ECDSA | 59% |

</details>

### 6.4.2 Modo 2: verificação paralelizada

**77. Como você estima quantos núcleos a verificação ocupa? Por que o ML-DSA-87 fica limitado e o ML-DSA-44 não?**
<details><summary>Resposta</summary>

A estimativa é: núcleos ≈ vazão × tempo de uma verificação no M1.

- **ML-DSA-87:** 33.141 × 561 µs ≈ **18,6 núcleos**, quase os 20 físicos. O processador do líder chegou a 78%, o maior valor da C1. O esquema está limitado pelo processamento.
- **ML-DSA-65:** 15,7 núcleos, com 72% de uso.
- **ECDSA, ML-DSA-44 e Falcon-512:** de 11 a 12 núcleos, com folga. A vazão fica no patamar do Modo 0, limitada pelo consenso; o ML-DSA-44 obteve 102% da sua vazão no Modo 0.

A estimativa é otimista, porque o custo por *thread* sobe quando todos os núcleos estão ocupados.

</details>

**78. Qual foi a anomalia do Falcon no Modo 2? Que hipótese foi refutada, e com qual dado?**
<details><summary>Resposta</summary>

**A anomalia:** os dois Falcon tiveram vazão **maior** no Modo 2 que no Modo 0, com ganhos de 30% e 33%, embora o Modo 2 faça mais trabalho. O efeito se repetiu na C2 e na C5, então não é acidente de medição.

**A hipótese:** a verificação na admissão levaria o líder a formar lotes maiores, que amortizariam melhor a assinatura cara do Falcon.

**O dado que a refutou:** o registro de lotes da C5. Com Falcon-512 e 1.600 clientes:

| | Modo 0 | Modo 2 |
|---|---|---|
| Tamanho do lote | ~800 | ~720 |
| Instâncias por segundo | 60 | 87 |

O ganho vem de instâncias mais curtas, e não de lotes maiores. O RSA, que assina tão devagar quanto o Falcon-512, não teve ganho (96% do Modo 0). O mecanismo não foi identificado.

</details>

### 6.4.3 Modo 1: autenticação completa

**79. Por que as curvas ficam verticais? O que a lei de Little prevê depois da saturação?**
<details><summary>Resposta</summary>

A vazão para de crescer cedo: o ECDSA fica em cerca de 4 mil operações por segundo já com 40 clientes, e os esquemas pós-quânticos saturam entre 40 e 100 clientes. A partir daí, clientes adicionais só aumentam a latência, e a curva fica vertical.

Com $X$ constante, a lei de Little dá $R = C/X$: a latência cresce linearmente com o número de clientes. No ML-DSA-87 com 1.600 clientes, $1.600/1.079 \approx 1{,}48$ s previstos, contra 1,47 s medidos.

</details>

**80. Por que o RSA é o melhor esquema aqui? Por que processador baixo e rede ociosa indicam um gargalo sequencial?**
<details><summary>Resposta</summary>

**O RSA:** tem a verificação mais barata (63 µs) e chega a 13 mil operações por segundo, 3,3 vezes o ECDSA. É o único modo em que ele supera o ECDSA, o que já indica que o limite aqui é a verificação.

**O gargalo sequencial:** o processador do líder ficou entre 7,4% e 19,2% e a rede abaixo de 3% do enlace, e mesmo assim a vazão não subia. Uma única *thread* ocupada o tempo todo equivale a só 2,5% das 40 *threads* de hardware. É o padrão de uma etapa sequencial saturada dentro de uma máquina quase ociosa.

</details>

### 6.5 O gargalo do Modo 1

**81. Por que, nos esquemas clássicos, $D$ é aproximadamente uma verificação, e nos pós-quânticos fica entre 1,6 e 2,6 vezes?**
<details><summary>Resposta</summary>

**Clássicos:** $D$ é quase exatamente uma verificação mais um pequeno custo fixo:
- RSA: 77 µs, contra 63 µs de verificação;
- ECDSA: 250 µs, contra 200 µs.

A vazão é a de uma *thread* fazendo uma verificação por requisição. Essa etapa é a V2, na *thread* de entrega. Ela é o limite porque a V1 roda em paralelo e os clientes têm processador sobrando.

**Pós-quânticos:** $D$ excede a verificação em 267 a 349 µs. A cada requisição, o servidor cria um objeto de assinatura e busca a chave pública:
- nos clássicos, a chave é decodificada de uma constante em memória, o que custa de 14 a 50 µs;
- nos pós-quânticos, o `PQCKeyLoader` lê o arquivo e decodifica a chave com a `KeyFactory` do BCPQC.

Esse custo extra é parecido em todos os esquemas pós-quânticos, porque depende da leitura do arquivo e da decodificação, e não da verificação.

</details>

**82. Como a C5 testou essa explicação? O que significa "$D$/verificação de 1,08 a 1,17"?**
<details><summary>Resposta</summary>

**A projeção:** se o custo extra caísse para cerca de 30 µs, a vazão seria aproximadamente 1/(verificação + 30 µs). Para o Falcon-512, isso dá cerca de 4,8 mil operações por segundo; para o ML-DSA-44, cerca de 4,2 mil.

**O teste:** a C5 repetiu o Modo 1 com o *cache* de chaves.
- As vazões ficaram a menos de 5% do projetado.
- O custo extra caiu para 20 a 43 µs.
- $D$/verificação ficou entre 1,08 e 1,17. Ou seja, $D$ passou a ser uma verificação mais um pequeno custo fixo em todos os esquemas, e a etapa limitante é exatamente uma verificação sequencial por requisição.

**Controles:** uma execução sem o *cache* reproduziu a C1, e, com $N=7$, as vazões com *cache* ficaram a menos de 3% das de $N=4$.

</details>

### 6.6.1 Bytes transmitidos por operação

**83. Derive o modelo $(N-1)\cdot 2|\sigma|$. Por que o crescimento é linear, e não quadrático, em $N$?**
<details><summary>Resposta</summary>

**Derivação:** cada requisição do Modo 1 carrega duas assinaturas, ou seja, $2|\sigma|$. O líder envia o lote às $N-1$ réplicas no PROPOSE. Isso dá $(N-1)\cdot 2|\sigma|$ por operação, mais um termo fixo das respostas e dos cabeçalhos.

**Por que linear:**
- as fases em que todas as réplicas falam com todas (WRITE e ACCEPT) carregam só *hashes*;
- as assinaturas do ACCEPT são uma por instância, diluídas no lote;
- nos Modos 0 e 2, o líder transmitiu de 364 a 738 B por operação, com diferença de no máximo 105 B entre esquemas para o mesmo $N$;
- só o líder dissemina as requisições, e o termo que cresce é proporcional a $N-1$.

</details>

**84. Por que, nos esquemas clássicos, a inclinação medida se afasta mais do modelo?**
<details><summary>Resposta</summary>

Como as assinaturas clássicas são pequenas (72 e 256 B), os cabeçalhos do protocolo, do TLS e do TCP/IP pesam relativamente mais. Por isso a inclinação medida se afasta do modelo:

| Esquema | Inclinação medida (kB) | Modelo $2\lvert\sigma\rvert$ (kB) |
|---|---|---|
| ECDSA | 0,20 | 0,14 |
| RSA | 0,58 | 0,51 |
| ML-DSA-44 | 4,90 | 4,84 |

Nos esquemas pós-quânticos, a assinatura domina e o modelo bate quase exatamente.

</details>

### 6.6.2 Efeito do número de réplicas

**85. Por que a vazão do Modo 1 não muda de $N=4$ para $N=10$, e por que isso derruba H1?**
<details><summary>Resposta</summary>

A vazão variou de −2% a +5%, dentro da variação experimental, embora os bytes por operação quase triplicassem e o líder chegasse a transmitir 105 MB/s, só 8,4% do enlace. Se a rede fosse o gargalo, a vazão cairia com $N$.

O gargalo, a verificação na *thread* de entrega, está dentro de cada réplica e não depende de $N$.

</details>

**86. No Modo 2, por que o Falcon perdeu de 19% a 24% e o ML-DSA-87 ficou estável?**
<details><summary>Resposta</summary>

- **Falcon:** no Modo 2 ele é limitado pelo consenso, e já tinha se beneficiado do efeito das instâncias curtas. Um $N$ maior significa quóruns maiores e mais mensagens por instância, o que atinge justamente as configurações limitadas pelo consenso.
- **ML-DSA-87:** é limitado pela verificação. Cada réplica verifica cada requisição uma única vez, qualquer que seja $N$, então o esquema ficou estável (+1%).

</details>

### 6.6.3 Sem o gargalo sequencial: Modo 3

**87. Por que o ECDSA ganhou 12 vezes e os esquemas pós-quânticos só de 3,6 a 5,9 vezes? Explique $X \approx C/(2T)$.**
<details><summary>Resposta</summary>

**ECDSA:** sem a verificação V2 sequencial, a vazão subiu de 4,6 mil (Modo 1 com *cache*) para 55 mil operações por segundo, perto do Modo 0.

**Pós-quânticos:** o novo limite é o processamento do **volume de cada instância**, porque as assinaturas grandes viajam no lote.

**O modelo:** metade dos clientes espera a instância em andamento enquanto a outra metade forma o próximo lote. Assim, o lote tem cerca de $C/2$ requisições (por volta de 800), e $X \approx (C/2)/T = C/(2T)$, em que $T$ é a duração da instância. Com ML-DSA, $T$ ficou entre 54 e 83 ms, contra 8,7 ms com ECDSA. O modelo reproduziu as vazões com erro de cerca de 1%.

</details>

**88. O que o controle mostrou? Para onde apontam os 20 a 30 ms por MB?**
<details><summary>Resposta</summary>

**O controle:** Modo 0, sem assinaturas de clientes, mas com as requisições preenchidas até o tamanho de uma requisição assinada. As vazões ficaram próximas das do Modo 3:

| Esquema | Controle | Modo 3 |
|---|---|---|
| ML-DSA-44 | 13.109 | 14.963 |
| Falcon-512 | 24.178 | 23.162 |

Isso mostra que o fator determinante é o **tamanho das requisições**, e não a verificação.

**Os 20 a 30 ms por MB:** cada megabyte a mais no lote acrescentou de 20 a 30 ms à instância. É um ritmo muito inferior à capacidade do enlace, e aponta para etapas **sequenciais** proporcionais ao volume no caminho do consenso: serialização, cópias, cálculo do *hash* do lote e cifragem do TLS. A etapa exata não foi identificada; a análise de perfil ficou como trabalho futuro.

</details>

### 6.6.4 Quando a rede passaria a importar

**89. Calcule $X_{\mathrm{rede}}$ para ML-DSA-44, $N=4$, 10 Gbit/s e $k=1$. Por que o sistema não chega lá?**
<details><summary>Resposta</summary>

$X_{\mathrm{rede}} \approx L / ((N-1)\cdot k\cdot|\sigma|) = 1{,}25\times10^9 / (3 \times 2.420) \approx$ **172 mil operações por segundo**.

O sistema fica em cerca de 15 mil, porque o limite é o processamento de cada instância, de 6 a 11 vezes abaixo do limite do enlace, e esse teto praticamente não depende de $N$. A rede só passaria a importar depois que esse custo por byte fosse reduzido.

</details>

**90. O que muda num enlace de 1 Gbit/s?**
<details><summary>Resposta</summary>

Os limites ficam 10 vezes menores, cerca de 17 mil operações por segundo para o ML-DSA-44 com $N=4$. Os 118 MB/s que o líder transmitiu no Modo 3 nessa configuração já seriam 95% do enlace, e os 215 MB/s com $N=7$ o excederiam. Nesse caso, a rede passaria a ser o limite.

Esses valores são limites superiores, porque ignoram os cabeçalhos e o restante do tráfego do líder.

</details>

### 6.7 Troca de líder

**91. Por que a detecção leva de 4 a 6 s com temporizador de 2 s, qualquer que seja o esquema?**
<details><summary>Resposta</summary>

O temporizador é verificado periodicamente.
1. Na primeira vez em que uma requisição pendente o excede, a réplica **só a reencaminha** ao líder.
2. Na verificação seguinte, se a requisição continuar pendente, a réplica inicia a troca de líder, enviando o STOP.

Com o temporizador de 2 s, o reencaminhamento ocorreu entre 1,9 e 4,0 s após a falha, e o STOP entre 4,0 e 6,1 s, em todos os esquemas. O tempo de detecção é dominado pelos temporizadores, e não pela criptografia.

</details>

**92. O M4 mede milissegundos, mas os esquemas pós-quânticos acrescentaram de 0,3 a 0,8 s. Qual é a explicação provável, e por que ela ainda é hipótese?**
<details><summary>Resposta</summary>

O custo criptográfico medido no M4 foi de 2,4 a 10,6 ms. Mas a recuperação real ficou mais lenta com os esquemas pós-quânticos:

| | Clássicos | Pós-quânticos |
|---|---|---|
| Sincronização do novo líder | 27–72 ms | 69–228 ms |
| Retomada das propostas | 0,9–1,0 s | 1,1–1,9 s |

A explicação provável: as mensagens de troca de líder transportam as **requisições pendentes, com suas assinaturas**, que as réplicas precisam verificar e reincorporar. Continua sendo hipótese porque não foi medida diretamente; faltam a análise de perfil e o tamanho das mensagens STOP e STOPDATA.

</details>

### 6.8 O caso do SLH-DSA

**93. O que é uma "falha de vivacidade induzida por desempenho"?**
<details><summary>Resposta</summary>

Com a variante 128s, cada instância leva pelo menos 1,79 s por causa do ACCEPT assinado, o que é perto do temporizador de 2 s. Acontece o seguinte:
1. as réplicas suspeitam do líder antes de a primeira instância terminar;
2. iniciam trocas de regência, cujas mensagens também precisam ser assinadas, a 1,79 s cada;
3. o sistema deixa de progredir.

A terminação é violada sem que haja falha real, só porque os temporizadores foram calibrados para custos criptográficos várias ordens de grandeza menores.

Na C7, com o temporizador em 15 s, cada instância durou cerca de 1,9 s. A vazão foi de 1,1 operação por segundo com 4 clientes e de 107 com 400, com latência de cerca de 3,6 s.

</details>

**94. Por que aumentar o temporizador não resolve? Onde o SLH-DSA faz sentido?**
<details><summary>Resposta</summary>

Aumentar o temporizador evita as suspeitas indevidas, mas retarda a detecção de falhas reais, que já é dominada pelos temporizadores (de 4 a 6 s com 2 s). E a variante 128s continuaria limitada a uma instância a cada 1,9 s, ou seja, no máximo cerca de 1,1 mil operações por segundo com lotes cheios.

A 128f é compatível com o temporizador, mas impõe um piso de 79 ms por instância: 7,6 mil operações por segundo no Modo 0, 11% do ECDSA.

O SLH-DSA faz sentido em **assinaturas raras e de longa duração**, como mudanças de configuração ou certificados das chaves das réplicas. Nesses casos, a segurança conservadora vale a pena e o custo é pago raramente.

</details>

### 6.9.1 Respostas às perguntas de pesquisa

**95. Responda a Q1 em 30 segundos, modo a modo.**
<details><summary>Resposta</summary>

Depende do papel da assinatura:

| Modo | Esquemas pós-quânticos em relação ao ECDSA | Destaque |
|---|---|---|
| **0**, só provas de consenso | 59% a 88% | ML-DSA-44 no topo |
| **2**, verificação paralela | 54% a 104% | ML-DSA-44 e Falcon-512 empatam com o ECDSA |
| **1**, autenticação completa | 27% a 54%; com *cache*, 36% a 111% | limitado pela etapa sequencial e pelo problema de integração |
| **3**, uma assinatura verificada em paralelo | 18% a 42% | Falcon-512 no topo; a vazão absoluta é de 3,6 a 5,9 vezes maior que no Modo 1, mas a perda relativa é a maior |

O SLH-DSA é inviável no caminho crítico.

</details>

**96. Liste as seis evidências de que o gargalo é de processamento.**
<details><summary>Resposta</summary>

1. No Modo 0, a vazão segue o custo de assinatura, e não o tamanho.
2. No Modo 1, a vazão não muda com $N$, embora os bytes por operação tripliquem, e o enlace não passa de 8,4%.
3. O $D$ do Modo 1 é uma verificação mais um custo fixo, em uma *thread*, e o *cache* confirmou isso.
4. No M2, 4,6 kB a mais custam cerca de 3,8 µs, contra 59 a 585 µs de verificação.
5. No Modo 2, o limite é o consenso ou o processamento da verificação.
6. No Modo 3, a vazão quase não muda de $N=4$ para $N=7$ (−4% a −7%), embora a transmissão do líder quase dobre.

</details>

### 6.9.2 Recomendações

**97. Por que ML-DSA-44 nas provas e Falcon-512 nas requisições?**
<details><summary>Resposta</summary>

**Provas de consenso:** há uma assinatura por instância no caminho crítico, então o que pesa é o custo de **assinar**. O ML-DSA-44 tem a assinatura pós-quântica mais rápida (755 µs): fica com 88% do ECDSA no Modo 0 e verifica como o ECDSA (97% no Modo 2).

**Requisições:** a assinatura viaja no lote e é verificada por todas as réplicas, então pesam o **tamanho e a verificação**. O Falcon-512 tem a menor assinatura e a verificação mais rápida entre os pós-quânticos, e foi o melhor nos Modos 1 (com *cache*), 2 e 3; no Modo 3, ficou com 42%, contra 27% do ML-DSA-44.

**A ressalva:** a assinatura do Falcon é lenta em Java, e a implementação é delicada, por depender de ponto flutuante.

</details>

**98. Qual recomendação teve o maior impacto medido, e qual seria a próxima?**
<details><summary>Resposta</summary>

**Maior impacto:** tirar a verificação do caminho sequencial e eliminar a assinatura redundante. No Modo 3, isso multiplicou a vazão por 2 a 12 em relação ao Modo 1 com *cache*. O *cache* de chaves também dobrou a vazão do Falcon-512 e do ML-DSA-44.

**Próxima:** reduzir o custo por byte no caminho do consenso (serialização, cópias, *hash* e cifragem), ou separar a disseminação das requisições da ordenação, com o líder propondo só os resumos.

</details>

### 6.10 Ameaças à validade

**99. Dê uma ameaça de cada tipo (interna, de construto, externa e de conclusão) e diga como foi tratada.**
<details><summary>Resposta</summary>

- **Interna:** o problema do `PQCKeyLoader` foi identificado, quantificado e eliminado na C5, que confirmou a projeção. Trocas de líder foram descartadas pelo tráfego e pelo registro de lotes. Na C3, o temporizador pode ter ficado em 2 s, mas o maior p99 foi de 714 ms e não houve troca de líder.
- **De construto:**
  - o Modo 1 carrega duas assinaturas, enquanto sistemas reais costumam usar uma; o Modo 3 cobre esse caso;
  - o Modo 2 é uma idealização;
  - a carga útil vazia maximiza o efeito do tamanho.
- **Externa:**
  - BC 1.77 em Java, sem aceleração nativa;
  - rede local de 10 Gbit/s;
  - até 10 réplicas, em um único protocolo;
  - canais com TLS clássico.

  Isso está discutido na Seção 6.6.4 e nos trabalhos futuros.
- **De conclusão:** há poucas repetições, e a variação entre campanhas chegou a 12%. Por isso as comparações são feitas dentro da mesma campanha, e as conclusões se apoiam em diferenças de várias vezes ou em padrões reproduzidos.

</details>

**100. Por que diferenças menores que cerca de 10% não devem ser interpretadas?**
<details><summary>Resposta</summary>

A variação entre repetições teve mediana de 1,7% e chegou a 11,5% na C1, e ficou em até 4,4% na C5. A variação entre campanhas chegou a 12%. Com poucas repetições, diferenças abaixo de cerca de 10% podem ser só ruído.

As conclusões principais se apoiam em diferenças de várias vezes, como a queda de 16 a 47 vezes do Modo 0 para o Modo 1.

</details>

---

## Cap. 7 — Conclusão

### Conclusão

**101. Responda a questão central da pesquisa em três frases.**
<details><summary>Resposta</summary>

O impacto depende do papel da assinatura e, nas escalas avaliadas, é determinado pelo processamento, e não pela rede. Nas provas de consenso a perda é moderada (os pós-quânticos mantêm de 59% a 88% do ECDSA) e segue o custo de assinar; com verificação paralela, o ML-DSA-44 e o Falcon-512 igualam o ECDSA; e a autenticação completa fica presa a uma verificação sequencial na *thread* de entrega. Quando a verificação sai do caminho sequencial, o tamanho das assinaturas passa a limitar o sistema pelo processamento do volume de cada instância (18% a 42% do ECDSA), e não pelo enlace.

</details>

**102. Se só pudesse dar uma recomendação a quem vai migrar um protocolo BFT, qual seria?**
<details><summary>Resposta</summary>

Sugestão: não verificar assinaturas em uma etapa sequencial. Verifique em paralelo, antes da ordenação, e evite assinaturas redundantes; foi a mudança de maior impacto medido, de 2 a 12 vezes.

Outra resposta boa: escolher o esquema conforme o papel da assinatura.

</details>

### Trabalhos futuros

**103. Qual trabalho futuro você atacaria primeiro, e por quê?**
<details><summary>Resposta</summary>

Sugestão: fazer a análise de perfil do Modo 3, para identificar as etapas responsáveis pelos 20 a 30 ms por MB, e testar a separação entre a disseminação das requisições e a ordenação. É o limite atual dos esquemas pós-quânticos e o que decide se, e quando, a rede passa a importar.

</details>

**104. Por que os canais TLS 1.2 impedem chamar o sistema de "resistente a ataques quânticos"?**
<details><summary>Resposta</summary>

Os canais entre réplicas usam TLS 1.2 com troca de chaves ECDHE e certificados ECDSA, e o algoritmo de Shor quebra os dois. Com um computador quântico, um atacante poderia decifrar tráfego gravado hoje ou se passar por uma réplica no canal.

Para completar a migração, é preciso trocar o estabelecimento de chaves (ML-KEM, FIPS 203) e a autenticação dos canais, por exemplo com TLS 1.3 e certificados pós-quânticos.

</details>

---

## Apêndices

### A — Resultados detalhados da C1

**105. Na tabela do Modo 1, em que número de clientes cada esquema satura, e como isso aparece nos números?**
<details><summary>Resposta</summary>

A saturação aparece quando a vazão para de crescer e a latência passa a crescer linearmente. No ECDSA, por exemplo, a latência vai de 26 ms com 100 clientes a 399 ms com 1.600.

| Satura em | Esquemas (vazão nesse ponto) |
|---|---|
| ~40 clientes | ECDSA (3.955), ML-DSA-44 (2.036), ML-DSA-87 (1.098) |
| ~100 clientes | Falcon-512 (2.285), Falcon-1024 (1.783), ML-DSA-65 (1.692) |
| ~800 clientes | RSA (12.696, e depois 13.006 e 13.074) |

</details>

**106. Com 4 clientes no Modo 0, por que o ECDSA responde em 2,1 ms e o Falcon-1024 em 10,2 ms?**
<details><summary>Resposta</summary>

Em carga baixa, a latência é dominada pela duração das instâncias. Uma requisição espera a instância em andamento terminar e depois espera a sua, e cada uma tem uma assinatura de ACCEPT no caminho crítico.

No RSA e no Falcon, a diferença em relação ao ECDSA é de aproximadamente **duas vezes** a diferença no custo de assinar. No Falcon-1024, $2 \times (3{,}3 - 0{,}17) \approx 6{,}3$ ms, contra 8,1 ms medidos.

No ML-DSA, a diferença é de 2 a 3 vezes maior do que o custo de assinatura sugere, e isso ficou em aberto: depende de uma análise de perfil.

</details>

### B — Artefatos e reprodução

**107. Que passos alguém seguiria para reproduzir uma configuração isolada?**
<details><summary>Resposta</summary>

1. Compilar com `./gradlew installDist`.
2. Gerar as chaves do perfil com `./smartrun.sh bftsmart.tom.util.PQCKeyGenerator <perfil> <quantidade>`.
3. Escolher o perfil e o modo em `config/system.config`, nos parâmetros `cryptoProfile` e `useSignatures`.
4. Rodar `python3 cloudlab/distributed_orchestrator.py <modo> <perfil> [clientes] [réplicas]`, ou o *script* de uma campanha.

O resultado é acrescentado a `cloudlab/results/latency_throughput.csv`. Os microbenchmarks rodam com `./smartrun.sh bftsmart.tom.util.<classe>`.

</details>

**108. Quais classes você criou ou modificou, e qual é o papel de cada uma?**
<details><summary>Resposta</summary>

| Classe ou *script* | Papel |
|---|---|
| `Configuration` | interpreta o `cryptoProfile` e mantém o *cache* de chaves |
| `TOMUtil` | registra os provedores BC e BCPQC e cria os objetos de assinatura |
| `PQCKeyGenerator` | gera as chaves pós-quânticas |
| `PQCKeyLoader` | carrega as chaves pós-quânticas |
| `ThroughputLatency*` | cliente e servidor de carga, com duração fixa, para os Modos 0 a 3 |
| `CryptoCpuBenchmark` | microbenchmark M1 |
| `PaddingDecouplingExperiment` | microbenchmark M2 |
| `MultiThreadAndBatchCryptoBenchmark` | microbenchmark M3 |
| `ViewChangeCryptoBenchmark` | microbenchmark M4 |
| *scripts* em `cloudlab/` | orquestração, campanhas e monitoramento |

</details>
