# Conferência das referências do TCC II

Data: 10/11/2026 · 46 referências · 11 vêm do TCC I e 35 foram adicionadas no TCC II.

> **Atualização 13/11/2026:** a bibliografia foi reduzida para **28 referências** (11 do TCC I + 17 do TCC II). Saíram 18 entradas: schneider1990implementing, cachin2011introduction, castro2002practical, sousa2012byzantine, gueta2019sbft, boneh2001short, grover1996fast, gidney2021factor, mosca2018cybersecurity, bernstein2017post, ducas2018dilithium, bernstein2019sphincs, fernandez2020towards, parida2023post, nash2025sok, kent1987fragmentation, little1961proof, amdahl1967validity. As linhas abaixo dessas entradas ficam só como registro.

**O que foi conferido.**
- **Todas as 46 referências:** autores, título, veículo, ano e páginas, comparados com o registro oficial (Crossref pelo DOI, arXiv, OpenAlex, NIST ou o documento original).
- **Os 11 trabalhos descritos no Capítulo 3:** o que o texto afirma sobre cada um foi comparado com o resumo e, quando necessário, com o texto completo.

**O que foi alterado.**
- **Cortes:** 7 citações dispensáveis foram retiradas (avizienis2004basic, cachin2009yet, alagic2022status, dierks2008rfc5246, eddy2022rfc9293), ou trocadas por outra já presente no texto: lazowska1984quantitative → jain1991art e johnson2001ecdsa → nist2023fips186.
- **Bib:** foi incluído o autor que faltava em raavi2021security, e nash2025sok ganhou páginas e DOI.
- **Capítulo 3:** as descrições de Raavi, Paquin, Schemitt e Gomes foram corrigidas, e a frase de que "as revisões convergem em apontar a escassez de avaliações experimentais" foi substituída por uma afirmação que os artigos sustentam.

**Sugestão de amostragem (≈10 min).**
- Abra o link das referências alteradas: 34 (Raavi), 33 (Paquin) e 40 (Nash).
- Abra também uma de cada tipo: 26 (NIST IR 8547), 10 (Bessani 2013) e 20 (Gidney 2025).

Siglas da coluna "Citada em": Intro, Fund (fundamentação), Trab (trabalhos relacionados), Integ (integração), Metod (metodologia), Result (resultados), Concl (conclusão).

### Consenso, tolerância a falhas e replicação de máquina de estados

| # | Referência | Citada em | Origem | Conferida em | Link | Observação |
|---|---|---|---|---|---|---|
| 1 | Lamport et al. (1982). *The Byzantine Generals Problem*. ACM Transactions on Programming Languages and Systems <br>`lamport1982byzantine` | Fund, Intro | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.1145/357172.357176) | Confere. |
| 2 | Fischer et al. (1985). *Impossibility of Distributed Consensus with One Faulty Process*. Journal of the ACM <br>`fischer1985impossibility` | Fund | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.1145/3149.214121) | Confere. |
| 3 | Dwork et al. (1988). *Consensus in the Presence of Partial Synchrony*. Journal of the ACM <br>`dwork1988consensus` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/42282.42283) | Confere. |
| 4 | Schneider (1990). *Implementing Fault-Tolerant Services Using the State Machine Approach: A Tutorial*. ACM Computing Surveys <br>`schneider1990implementing` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/98163.98167) | Confere. |
| 5 | Cachin et al. (2011). *Introduction to Reliable and Secure Distributed Programming*. Springer <br>`cachin2011introduction` | Fund ×2 | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1007/978-3-642-15260-3) | Confere. |
| 6 | Castro e Liskov (1999). *Practical Byzantine Fault Tolerance*. Symposium on Operating Systems Design and Implementation (OSDI) <br>`castro1999practical` | Fund, Intro ×2 | TCC I | OpenAlex | [abrir](https://scholar.google.com/scholar?q=%22Practical+Byzantine+Fault+Tolerance%22+Castro+Liskov+OSDI+1999) | Confere. |
| 7 | Castro e Liskov (2002). *Practical Byzantine Fault Tolerance and Proactive Recovery*. ACM Transactions on Computer Systems <br>`castro2002practical` | Fund ×2 | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/571637.571640) | Confere. |
| 8 | Bessani et al. (2014). *State Machine Replication for the Masses with BFT-SMaRt*. IEEE/IFIP International Conference on Dependable Systems and Networks (DSN) <br>`bessani2014state` | Fund, Intro ×2 | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.1109/dsn.2014.43) | Confere. |
| 9 | Sousa e Bessani (2012). *From Byzantine Consensus to BFT State Machine Replication: A Latency-Optimal Transformation*. European Dependable Computing Conference (EDCC) <br>`sousa2012byzantine` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1109/edcc.2012.32) | Confere. |
| 10 | Bessani et al. (2013). *On the Efficiency of Durable State Machine Replication*. USENIX Annual Technical Conference (USENIX ATC) <br>`bessani2013efficiency` | Concl | TCC I | OpenAlex | [abrir](https://www.usenix.org/conference/atc13/technical-sessions/presentation/bessani) | No TCC I (`bft_state_transfer`) o título estava errado; o atual está correto. |
| 11 | Clement et al. (2009). *Making Byzantine Fault Tolerant Systems Tolerate Byzantine Faults*. USENIX Symposium on Networked Systems Design and Implementation (NSDI) <br>`clement2009making` | Fund | TCC II | OpenAlex | [abrir](https://www.usenix.org/legacy/event/nsdi09/tech/full_papers/clement/clement.pdf) | Confere. |
| 12 | Yin et al. (2019). *HotStuff: BFT Consensus with Linearity and Responsiveness*. ACM Symposium on Principles of Distributed Computing (PODC) <br>`yin2019hotstuff` | Fund, Concl, Result, Trab | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/3293611.3331591) | Confere. |
| 13 | Gueta et al. (2019). *SBFT: A Scalable and Decentralized Trust Infrastructure*. IEEE/IFIP International Conference on Dependable Systems and Networks (DSN) <br>`gueta2019sbft` | Fund, Trab | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1109/dsn.2019.00063) | Confere. |
| 14 | Boneh et al. (2001). *Short Signatures from the Weil Pairing*. Advances in Cryptology – ASIACRYPT 2001 <br>`boneh2001short` | Fund, Trab | TCC II | Crossref + CryptoDB (IACR) | [abrir](https://doi.org/10.1007/3-540-45682-1_30) | LNCS 2248 confirmado. |

### Criptografia clássica e ameaça quântica

| # | Referência | Citada em | Origem | Conferida em | Link | Observação |
|---|---|---|---|---|---|---|
| 15 | Rivest et al. (1978). *A Method for Obtaining Digital Signatures and Public-Key Cryptosystems*. Communications of the ACM <br>`rivest1978method` | Fund, Intro | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.1145/359340.359342) | Confere. |
| 16 | NIST (2023). *Digital Signature Standard (DSS)*. U.S. Department of Commerce FIPS PUB 186-5 <br>`nist2023fips186` | Fund ×2, Intro | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.6028/nist.fips.186-5) | Confere. |
| 17 | Shor (1997). *Polynomial-Time Algorithms for Prime Factorization and Discrete Logarithms on a Quantum Computer*. SIAM Journal on Computing <br>`shor1997polynomial` | Fund, Intro | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1137/s0097539795293172) | Confere. |
| 18 | Grover (1996). *A Fast Quantum Mechanical Algorithm for Database Search*. ACM Symposium on Theory of Computing (STOC) <br>`grover1996fast` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/237814.237866) | Confere. |
| 19 | Gidney e Ekerå (2021). *How to Factor 2048 Bit RSA Integers in 8 Hours Using 20 Million Noisy Qubits*. Quantum <br>`gidney2021factor` | Fund, Intro | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.22331/q-2021-04-15-433) | Confere. |
| 20 | Gidney (2025). *How to Factor 2048 Bit RSA Integers with Less than a Million Noisy Qubits*. Preprint arXiv:2505.15917 <br>`gidney2025factor` | Fund, Intro | TCC II | arXiv | [abrir](https://arxiv.org/abs/2505.15917) | Confere. |
| 21 | Mosca (2018). *Cybersecurity in an Era with Quantum Computers: Will We Be Ready?*. IEEE Security & Privacy <br>`mosca2018cybersecurity` | Fund, Concl | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1109/msp.2018.3761723) | Confere. |
| 22 | Bernstein e Lange (2017). *Post-Quantum Cryptography*. Nature <br>`bernstein2017post` | Fund ×2 | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1038/nature23461) | Confere. |

### Padrões e esquemas pós-quânticos

| # | Referência | Citada em | Origem | Conferida em | Link | Observação |
|---|---|---|---|---|---|---|
| 23 | NIST (2024). *Module-Lattice-Based Key-Encapsulation Mechanism Standard*. U.S. Department of Commerce FIPS PUB 203 <br>`nist2024fips203` | Fund, Concl, Result | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.6028/nist.fips.203) | Confere. |
| 24 | NIST (2024). *Module-Lattice-Based Digital Signature Standard*. U.S. Department of Commerce FIPS PUB 204 <br>`nist2024fips204` | Fund ×2, Intro ×2 | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.6028/nist.fips.204) | Confere. |
| 25 | NIST (2024). *Stateless Hash-Based Digital Signature Standard*. U.S. Department of Commerce FIPS PUB 205 <br>`nist2024fips205` | Fund ×2, Intro ×2 | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.6028/nist.fips.205) | Confere. |
| 26 | Moody et al. (2026). *Transition to Post-Quantum Cryptography Standards*. National Institute of Standards and Technology NIST IR 8547 <br>`nist2026ir8547` | Fund, Intro | TCC II | Crossref + página do NIST | [abrir](https://doi.org/10.6028/nist.ir.8547) | Versão final de out./2026. A Crossref lista só 1 autor; a página do NIST lista os 5 do bib. |
| 27 | Ducas et al. (2018). *CRYSTALS-Dilithium: A Lattice-Based Digital Signature Scheme*. IACR Transactions on Cryptographic Hardware and Embedded Systems <br>`ducas2018dilithium` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.46586/tches.v2018.i1.238-268) | O DOI atual usa o prefixo 10.46586. |
| 28 | Fouque et al. (2020). *Falcon: Fast-Fourier Lattice-Based Compact Signatures over NTRU*. National Institute of Standards and Technology <br>`fouque2020falcon` | Fund ×2 | TCC II | PDF da especificação | [abrir](https://falcon-sign.info/falcon.pdf) | Especificação v1.2 de 01/10/2020; mesmos 10 autores. |
| 29 | Bernstein et al. (2019). *The SPHINCS+ Signature Framework*. ACM SIGSAC Conference on Computer and Communications Security (CCS) <br>`bernstein2019sphincs` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/3319535.3363229) | Confere. |
| 30 | Castle (2023). *Bouncy Castle Crypto APIs for Java*. Versão 1.77 <br>`bouncycastle` | Integ | TCC II | build.gradle + blog do BC | [abrir](https://www.bouncycastle.org/resources/advancing-quantum-ready-security-pqc-fips-standards-interoperability-and-api-enhancements-in-bc-1-77/) | 1.77 é a versão do build.gradle; o texto sobre os rascunhos dos FIPS 204/205 confere. |

### Desempenho de PQC em protocolos e sistemas distribuídos (trabalhos relacionados)

| # | Referência | Citada em | Origem | Conferida em | Link | Observação |
|---|---|---|---|---|---|---|
| 31 | Schemitt et al. (2025). *Assessing the Impact of Post-Quantum Digital Signature Algorithms on Blockchains*. Preprint arXiv:2510.09271 <br>`schemitt2025assessing` | Intro, Result, Trab ×2 | TCC I | arXiv + texto completo | [abrir](https://arxiv.org/abs/2510.09271) | **Descrição no Cap. 3 ajustada:** os autores não mediram tamanhos (citam outros trabalhos) e desaconselham o SLH-DSA quando o desempenho é prioritário. |
| 32 | Sikeridis et al. (2020). *Post-Quantum Authentication in TLS 1.3: A Performance Study*. Network and Distributed System Security Symposium (NDSS) <br>`sikeridis2020post` | Intro, Trab ×2 | TCC II | Crossref + texto completo | [abrir](https://doi.org/10.14722/ndss.2020.24203) | Descrição conferida no texto completo (Dilithium e Falcon; initcwnd do TCP). |
| 33 | Paquin et al. (2020). *Benchmarking Post-Quantum Cryptography in TLS*. Post-Quantum Cryptography (PQCrypto 2020) <br>`paquin2020benchmarking` | Intro, Trab ×2 | TCC II | Crossref + ePrint 2019/1447 | [abrir](https://doi.org/10.1007/978-3-030-44223-1_5) | **Descrição no Cap. 3 corrigida:** o resultado central é o efeito de perdas acima de 3–5%; a latência real esconde o custo de computação. |
| 34 | Raavi et al. (2021). *Security Comparisons and Performance Analyses of Post-Quantum Signature Algorithms*. Applied Cryptography and Network Security (ACNS 2021) <br>`raavi2021security` | Trab ×2 | TCC II | Crossref + PDF dos autores + NSF PAR | [abrir](https://doi.org/10.1007/978-3-030-78375-4_17) | **Corrigido:** faltava o 5º autor (Xiaobo Zhou). **Descrição no Cap. 3 corrigida:** o artigo analisa só os 3 finalistas (Dilithium, Falcon, Rainbow), não os alternativos. |
| 35 | Holcomb et al. (2021). *PQFabric: A Permissioned Blockchain Secure from Both Classical and Quantum Attacks*. IEEE International Conference on Blockchain and Cryptocurrency (ICBC) <br>`holcomb2021pqfabric` | Concl, Trab ×2 | TCC II | Crossref + texto completo | [abrir](https://doi.org/10.1109/icbc51069.2021.9461070) | Descrição conferida no texto completo (desempenho comparável dependendo do algoritmo; custo de *hashing*). |
| 36 | Fernández-Caramés e Fraga-Lamas (2020). *Towards Post-Quantum Blockchain: A Review on Blockchain Cryptography Resistant to Quantum Computing Attacks*. IEEE Access <br>`fernandez2020towards` | Intro, Trab ×2 | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1109/access.2020.2968985) | Descrição conferida no resumo. |
| 37 | Allende et al. (2023). *Quantum-Resistance in Blockchain Networks*. Scientific Reports <br>`allende2023quantum` | Trab ×2 | TCC II | Crossref + texto completo | [abrir](https://doi.org/10.1038/s41598-023-32701-6) | Descrição conferida (LACChain: rede permissionada sobre Hyperledger Besu). |
| 38 | Gomes et al. (2023). *Fortifying the Blockchain: A Systematic Review and Classification of Post-Quantum Consensus Solutions for Enhanced Security and Resilience*. IEEE Access <br>`gomes2023fortifying` | Intro, Trab ×2 | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.1109/access.2023.3296559) | Descrição ajustada ("lacunas que persistem"). 29 estudos de 1.192: confere. |
| 39 | Parida et al. (2023). *Post-Quantum Distributed Ledger Technology: A Systematic Survey*. Scientific Reports <br>`parida2023post` | Trab ×2 | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1038/s41598-023-47331-1) | Descrição conferida no resumo. |
| 40 | Nash et al. (2025). *SoK: Blockchain Consensus in the Quantum Age*. ACM International Symposium on Blockchain and Secure Critical Infrastructure (BSCI) <br>`nash2025sok` | Trab ×2 | TCC II | Crossref + IACR ePrint 2025/1564 | [abrir](https://doi.org/10.1145/3709016.3737798) | **Completado:** páginas 1–12 e DOI. Revisão de 2019 a 2024: confere. |
| 41 | Ko e Choi (2026). *Consensus Authorization Digest (CAD) Enables Quantum-Resistant Blockchains for Any PQC Signature*. Preprint Research Square, DOI: 10.21203/rs.3.rs-8890873/v1 <br>`ko2026cad` | Concl, Trab ×2 | TCC I | Crossref (DOI) | [abrir](https://doi.org/10.21203/rs.3.rs-8890873/v1) | Descrição conferida no resumo; *preprint* sem revisão por pares (dito no texto). |

### Redes, infraestrutura experimental e análise de desempenho

| # | Referência | Citada em | Origem | Conferida em | Link | Observação |
|---|---|---|---|---|---|---|
| 42 | Kent e Mogul (1987). *Fragmentation Considered Harmful*. ACM SIGCOMM Workshop on Frontiers in Computer Communications Technology <br>`kent1987fragmentation` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/55483.55524) | Confere. |
| 43 | Duplyakin et al. (2019). *The Design and Operation of CloudLab*. USENIX Annual Technical Conference (USENIX ATC) <br>`duplyakin2019cloudlab` | Metod | TCC II | OpenAlex | [abrir](https://www.usenix.org/conference/atc19/presentation/duplyakin) | O CloudLab pede que este artigo seja citado. |
| 44 | Jain (1991). *The Art of Computer Systems Performance Analysis: Techniques for Experimental Design, Measurement, Simulation, and Modeling*. John Wiley & Sons <br>`jain1991art` | Fund ×2 | TCC II | OpenAlex (resenhas de 1991) | [abrir](https://openlibrary.org/isbn/0471503363) | Confere. |
| 45 | Little (1961). *A Proof for the Queuing Formula: L = λ W*. Operations Research <br>`little1961proof` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1287/opre.9.3.383) | Confere. |
| 46 | Amdahl (1967). *Validity of the Single Processor Approach to Achieving Large Scale Computing Capabilities*. AFIPS Spring Joint Computer Conference <br>`amdahl1967validity` | Fund | TCC II | Crossref (DOI) | [abrir](https://doi.org/10.1145/1465482.1465560) | A Crossref só registra a página inicial (483); 483–485 confere com o anais. |
