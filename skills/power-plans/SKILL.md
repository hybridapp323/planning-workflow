---
name: power-plans
description: >-
  Escreve o plano de implementação de uma feature já especificada quando o
  trabalho tem vários donos, contrato entre tarefas ou passo irreversível:
  níveis de complexidade, um dono por arquivo, contratos congelados, grafo de
  ondas e um gate antes do irreversível, na medida do risco (mínimo, parcial ou
  completo). Use quando a spec ou o design estiver fechado e o próximo passo for
  planejar, e ao ouvir "escreve o plano", "plano de implementação", "como a
  gente paraleliza isso", "divide entre os agentes", "prepara isso pra
  multi-agente". NÃO use para mudança delimitada que um agente faz sozinho, nem
  para protótipo, investigação ou pergunta: isso se faz direto, sem arquivo de
  plano. É o estado terminal de `spec-interview`. Escreve o plano, roda o
  pré-voo, para e pergunta: revisão externa ou commit e push. Quem sobe worker é
  `orchestrating-execute`, só a pedido explícito do usuário.
---

# Plano de implementação

## O que sai daqui

Um plano na medida do risco, e nada mais: nenhuma linha de código, nenhuma migração, nenhum worker no ar. O plano não cita orquestrador nem nomeia modelo. Escreva no idioma do usuário.

**Este arquivo é o roteiro; o detalhe de cada fase mora em `references/`.** Ao entrar numa fase (ou após compactação de contexto), leia a referência dela.

| Fase | Leia |
| --- | --- |
| 1. Escala | `references/escala.md` |
| 2. Evidência | `references/evidencia.md`, `references/classes-de-erro.md` |
| 3. Decompor | `references/decompor.md`, `references/complexity-rubric.md` |
| 4. Grafo | `references/grafo.md` |
| 5. Gate e advisor | `references/gate-e-revisao.md` |
| 6. Fecho e registro | `references/fecho.md`, `references/registro-do-ciclo.md` |
| 7. Pré-voo | `references/pre-voo.md`, `references/auto-revisao.md` |
| 8. Revisão externa ou commit | `references/gate-e-revisao.md`, `references/external-review.md` |
| Esqueleto do plano | `references/plan-template.md` |

## 0. Base atualizada, perfil e memória do projeto (antes da Escala)

Antes da Escala, confira se o checkout está em dia com a branch principal remota (se atrás ou sujo, trabalhe numa worktree limpa dela — `plan-lint.py` reprova base atrasada). Só então leia `CLAUDE.md` / `AGENTS.md`, **`.claude/plan-profile.md` (se existir)** e a **memória unificada do projeto** (quando disponível); `plan-lint.py` executa automaticamente o validador do projeto. Sem esses arquivos, pergunte antes de escrever.

## 1. Escala: o menor aparato que ainda prova

Decida antes de escrever e diga ao usuário qual escolheu e por quê (`references/escala.md`).

| Escala | Quando | O que fazer |
| --- | --- | --- |
| **Direta** | Mudança delimitada, um dono: você lista arquivos e prova antes de começar, e desfaz com revert | Não é plano. Faça (3–5 linhas no chat, se ajudar) |
| **Mínima** | Ajuste único **reversível** (um defeito/família, um dono, sem contrato novo nem risco estrutural, segurança, dinheiro, isolamento ou dado irreversível; deploy reversível só com portão próprio) | Plano mínimo de uma tela. Sem ondas, gate ou revisão externa |
| **Parcial** | Trabalho multi-tarefa **reversível** (2+ donos ou contrato entre tarefas), **sem** mudança estrutural, segurança, dinheiro, isolamento ou dado irreversível | Níveis, ownership e `Pronto quando` por tarefa. Sem ondas nem gate |
| **Completa** | Mudança estrutural, segurança, permissão, dinheiro, isolamento entre clientes, migração ou escrita em dado irreversível (**sempre completa**), **ou** trabalho paralelo em arquivos disjuntos | Fases 2 a 8, com gate único antes do passo irreversível |

- **Proteção forte — nunca rebaixe risco alto para economizar:** mudança estrutural, segurança, dinheiro, isolamento ou dado irreversível **sempre fica em escala completa**; `parcial` é só para multi-tarefa reversível sem esses riscos. Deploy reversível de código com portão próprio não sobe a escala sozinho.
- **Na dúvida entre duas escalas reversíveis, a menor** — e suba assim que aparecer risco alto, segundo dono ou contrato novo. Teto: mínimo ~40 linhas; parcial ~200; plano + evidência maior que o diff indica excesso.
- **Um plano único por tema/subsistema, ondas por trilha.** Não divida um mesmo tema em vários planos em "a fazer": mantenha um único plano em ondas paralelas e escale a verificação por trilha (`references/escala.md`).
- **Recortar nunca é adiar.** Spec fechada sai planejada inteira neste ciclo (todo `FR` tem tarefa antes de executar). Investigação, viabilidade, criação e aprovação do protótipo precedem o plano. O original aprovado acompanha a execução.
- Para interface, classifique a entrega conforme `references/plan-template.md`, inclusive em plano parcial ou mínimo. Preveja uma rodada independente quando aplicável, com custo e ambientes. No caminho direto registre no mapa.

O **plano mínimo** (`arquivo:linha`/consulta): (1) causa provada; (2) arquivos; (3) quem mais lê/emite; (4) teste que falha com o fix neutralizado; (5) camada de prova mais barata que exercita o consumidor real; (6) publicação e rollback. Precisou de dois donos ou contrato novo no item 3 → suba.

## 2. Evidência: do problema e da solução

- Leia a spec inteira, abra os arquivos tocados e consulte o estado real do dado (schema, policy, **contagem**). Snapshot vai fora do repo; evidência é só o reproduzível (consulta, parâmetros, SHA, resultado cru). Bloqueador não reproduzido é hipótese.
- **Valide a spec para paralelismo:** contratos, matriz bidirecional (quem lê e quem emite) e alternativas descartadas. Faltou → conserte a spec e avise; definir/apertar o que o usuário vê é pergunta a ele.
- **Cenário de vários passos percorre-se no código de hoje** antes de virar tarefa (estado a cada passo e dono da transição).
- **Todo fato leva etiqueta:** `[MEDIDO: cmd → resultado]`, `[LIDO: arquivo:linha]` ou `[SUPOSTO: falsificador]`. Fato que sustenta tarefa não fica suposto (meça agora ou vire passo 1 da tarefa com "se der diferente, PARE e escale"); fato que sustenta decisão ao usuário mede-se antes de perguntar; norma em doc vira `[MEDIDO:]` contra o código.
- **Afirmações de carga (§0.1):** toda afirmação estrutural ("nunca", "só", "continua garantido") entra com falsificador em uma frase e a consulta que **conta** o falsificador no universo inteiro (mesmo 0).
- **Confira as 21 classes de erro medidas** (`references/evidencia.md`, `references/classes-de-erro.md`): semântica de campo, no-op, disparo de critério, caminho/comando/schema em verificadores e crons, invariante/isolamento, emissores de remoção (código+dados+chaves), receita copiada, pipeline, vários executores, gatilhos substituídos, hospedeiro, entrada no chamador, produtor real/várias rodadas, leitores por tempo, escritor único, provisionamento global, detector de texto, alvo único, privilégio herdado, pré-lock/CAS em efeito externo, chamada paga fora do teto e janela banco novo × código antigo.
- O que é emergente vai para a **watchlist** com método de verificação. Cenário não executado é hipótese; vermelho/verde só vale com causa inspecionada.
- **Fato externo é sonda, não premissa:** meça API/modelo de terceiro antes do código consumidor (adiar só por decisão registrada do usuário, marcando `[SUPOSTO:]`).

## 3. Decompor

- **Nível por tarefa** (complexa, média, baixa) por custo do erro + profundidade de raciocínio, nunca tamanho (empate → suba). Use placeholders `<MODELO_COMPLEXA>`, `<MODELO_MEDIA>`, `<MODELO_BAIXA>`, `<MODELO_GATE>`.
- **Um arquivo, um dono.** Conflito → junte, parta ou serialize (somente leitura não conflita).
- **A matriz sai do traçado (§3.1):** uma linha por `FR`, colunas por salto (`nasce → transporta → decide → emite → efeito observável`) com `arquivo:linha` (última coluna leva o arquivo que renderiza e o dono). Entram na matriz: testes existentes travando comportamento alterado (reescrever/renomear, nunca apagar), a **fonte** de arquivos gerados (+ comando regenerador) e linhas `NOVO` citando irmão existente e config descobridora. Procure responsabilidade duplicada entre tarefas.
- **Contratos e linha de base vermelha em C0:** congele contratos literais em código pelo coordenador (tipos, request/response, chaves, props, fixtures, ordem de eventos e derivação por origem). Em correção de defeito reproduzível em runtime, C0 também captura a **prova vermelha na base** antes dos workers para ancorar cada tarefa a um alvo objetivo vermelho → verde. Operação de escrita exige as **4 respostas** (autorização por dono/recurso, chave de repetição, resposta perdida pós-confirmação, concorrência simultânea). Leia regras entre si e contra o `FR`: contrato nunca é mais restrito que o requisito.
- **Matriz de chave desligada (`references/decompor.md`):** havendo feature flag, liste cada superfície (cliente, admin, workers, crons, webhooks, textos/UI) e só ative por resposta positiva. Efeito novo fora do público exige decisão explícita sobre a exceção e a falha.
- **`Pronto quando` é cópia literal do cenário da spec** (inclusive em tabelas compactas: colunas `FR` e `Pronto quando` obrigatórias), com a camada de prova mais barata que preserva o mecanismo sob risco (peças reais vs simuladas).
- **Costura real e realidade de dados (`references/decompor.md`):** exija **1 teste integrado real de costura (sem mocks espelhados)** entre cada fronteira produtor ↔ consumidor semeado com **estado não-virgem** (ex.: versão/epoch > 1, dados legados); arreios locais de dados devem montar **todos os gatilhos ativos** das entidades tocadas sob o **papel real do cliente** (nunca só superusuário); invariantes de cardinalidade ("último X", "único Y") exigem **entidade efêmera isolada**, nunca fixture compartilhada pré-seedada.
- **Interface (`references/decompor.md`).** Abra o guia de design local, os links aplicáveis e a versão aprovada do §8.3 antes de dividir tarefas. Aprovação pendente volta à entrevista (`prototipo-no-plano`). Ligue cada ID do mapa a um dono e ao `Pronto quando` da própria tarefa, com controles por plataforma, pares no mesmo estado e vídeo quadro a quadro. O revisor confere o original e a cobertura antes do despacho.

## 4. Grafo

- **Ondas são trilhas, não camadas**, quebrando onde o coordenador age (git, migração, deploy, publicação). Trilha com **3+ tarefas** ganha onda paralela com worktree e coordenador secundário **somente offline** quando seguro (sem editar contratos congelados nem tocar laboratório, homologação, PR ou produção; o principal integra e roda a costura real entre trilhas; quando não seguro, §2.1 diz `"Ondas paralelas: não, porque …"`). Dependência cruzada → contrato em C0, ponto de integração ou mover consumidora (não funda trilhas).
- Escreva sempre: grafo ASCII, o que roda junto, o que **não** roda junto (com razão) e caminho crítico. Sem teto fixo de workers.
- **PR/integração intermediária de uma onda SOMENTE quando 100% inerte e sem código provisório descartável**; caso contrário, mantenha entrega única protegida por **gate único fatiado em leitores paralelos por superfície com livro de cobertura 100%** (`references/grafo.md`).
- **Ordene por dependência de comportamento:** aditivo/inerte → entrega → chave que liga por último (reversível em uma linha). Passo de validação com falha esperada por tarefa futura → reordene.
- **Estimativa em tokens, nunca em dias:** totais, saída (código + testes) e relógio ativo ≈ saída do caminho crítico ÷ ~10–15 tok/s + overhead do coordenador + esperas fixas + reserva pós-gate na completa (`references/grafo.md`).
- Com worktrees: tabela de papéis (só o principal integra, publica, roda ponta a ponta, migra e escreve em dado), arquivos compartilhados com trecho de cada onda, ordem de integração e setup da worktree.

## 5. Gate e advisor

- **Um gate por plano**, sobre o candidato integrado, antes do primeiro passo irreversível (em entregas grandes > ~50 arquivos ou múltiplas superfícies, fatiado em leitores paralelos por superfície com livro de cobertura 100%). Segundo gate só com segundo passo irreversível de superfície própria ou produção em etapas declarada. Nunca um por onda; mínima e parcial sem gate. **Gate extra fora do plano é proibido**: na execução só roda rodada extra em exceção de grande mudança de escopo, depois de o coordenador explicar o motivo e receber autorização explícita do usuário.
- Gate é tarefa com nível, dono e `"bloqueia C<z>"` no título; a sequência é **gate roda uma vez → correções dos achados confirmados com teste → aprovação na suíte, laboratório e homologação → deploy/publicação** (produção só sob instrução explícita do usuário; nunca automática). `BLOQUEIA` nunca abre segunda rodada automática. Jamais escreva `"C<z> não acontece sem a aprovação do gate"` (`plan-lint.py` bloqueia essa frase).
- Declare `Gate / Advisor` na tabela de níveis e em §7 registre aceitação observável, freio de tentativas/patinação (sem teto de tokens) e saldo pago autorizado num estado corrente único. Revisão da spec/plano nunca entra no grafo.

## 6. Fecho do plano

- Passos do coordenador entre ondas e no fecho com comando exato, portões de entrega e documentação no mesmo commit.
- **Saída de "em validação":** tipo de entrega (só interface vs com backend), prazo (14 ou 30 dias) e cron de verificação com sinais de funcionamento e bug (mais leitura curta de 7 dias se envia algo a pessoas reais).
- **Registro do ciclo (`references/registro-do-ciclo.md`):** bloco YAML `## Registro do ciclo` no fim do plano (validado pelo lint; desconhecido é `nd`; sidecars `.estado.md` ficam em subpasta do ciclo, nunca na raiz). Salve seguindo a convenção do projeto (em "a fazer" quando há pastas por estado).

## 7. Pré-voo: antes de mostrar o plano a alguém

Conferência mecânica e de olhos novos, nesta ordem (`references/pre-voo.md`):

1. **`scripts/plan-lint.py <plano> --spec <spec>`** (lê `.claude/plan-profile.md` e executa o validador do projeto). Erro se conserta, não se explica. Mínima com arquivo para aqui.
2. **Verificador de contexto limpo + banco vivo** (parcial e completa; um por trilha em multi-trilha): segue o brief completo de `references/pre-voo.md` (**todos os bloqueantes sem truncar**: conteúdo literal reutilizado, contratos/pré-lock/CAS/orçamento, chave desligada, janela de rollout/fecho/hashes vigiados, provas sem skip e schema em verificadores/crons). Se o verificador rodar sem acesso ao banco/ambiente vivo, o coordenador executa a conferência direta §2.5 antes de fechar o pré-voo.
3. **Corrija no lugar** (substitua o texto contradito, nunca anexe embaixo), re-rode o lint e registre os números no `## Registro do ciclo`.
4. Feche pela lista de julgamento de `references/auto-revisao.md`.

## 8. Pare e pergunte: revisão externa ou commit e push

- Pré-voo limpo e zero decisão aberta: **pare sem commitar**, informe estimativa de tokens e tempo ativo e ofereça duas opções (recomendada primeiro):
  - **Completa:** recomende **revisão externa** (em plano > ~1.000 linhas ou 12+ tarefas, recomende dividir a revisão externa por trilha em paralelo se necessário) e peça o modelo.
  - **Mínima e parcial:** recomende **commit e push**; revisão externa só se pedida.
- Usuário já nomeou modelo → rode sem perguntar. O modelo decide o mecanismo (subagente do harness ou orquestração com terminal visível; nunca headless nem troca silenciosa).
- **Nunca feche, commite ou publique o plano com decisão de produto em aberto.** Se surgir ou voltar na revisão, pergunte no chat com sua recomendação e aguarde resposta explícita. Incorpore a decisão na spec e no plano e valide ambos antes de fechar.
- **Revisão externa roda UMA vez** (nova rodada só com autorização explícita). Confira cada bloqueador, reescreva no lugar o aceito e registre contagens por custo. Com as decisões fechadas, commite e dê push sem novo aval com a estimativa final. Bloqueador de redesenho resolve-se neste ciclo, nunca virando parte adiada. Nenhum worker sobe daqui (`orchestrating-execute` exige pedido explícito).

## Documentação viva

Furo desta skill que **custou** entra no mesmo trabalho: **verificação antes de prosa** (`scripts/plan-lint.py` ou brief do verificador antes de parágrafo). Teto de 19 mil caracteres neste arquivo (`scripts/check-skills.sh`); detalhes e medições em `references/`. Conceito, não caso (`AGENTS.md` do plugin). Escreva no clone git do plugin (esta pasta ou `~/.config/planning-workflow/clone`), rode `scripts/check-skills.sh`, commite só os caminhos alterados, dê push e rode `scripts/sync-harnesses.sh`.
