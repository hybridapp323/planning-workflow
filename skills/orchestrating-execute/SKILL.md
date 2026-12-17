---
name: orchestrating-execute
description: >-
  Executa um plano de implementação multi-agente já escrito: distribui entre os
  modelos que o usuário listou (modelo e esforço por tarefa, sem perguntar), roda os passos que só o
  coordenador pode rodar, sobe os workers onda por onda respeitando o grafo,
  aceita cada entrega com casos próprios e para no gate antes de qualquer passo
  irreversível. Use quando existir um plano pronto e o usuário disser "vamos
  executar", "executa o plano", "sobe os workers", "dispara os agentes",
  "começa a onda 1", "roda isso em paralelo", "toca o plano X". Usa a skill
  `orchestration` do Orca para a mecânica. Se o plano ainda não existe, a skill
  é `power-plans`. Mudança delimitada que um agente faz sozinho não passa por
  aqui. Nunca é continuação automática de `power-plans`: só roda com pedido
  explícito do usuário.
---

# Executar um plano multi-agente

**Só com pedido explícito.** Plano escrito, revisado ou commitado não é pedido de implementação.

**Este arquivo é o roteiro; o detalhe de cada fase mora em `references/`.** Ao entrar numa fase,
leia a referência dela. Depois de uma compactação de contexto só o começo deste arquivo volta
sozinho: releia a referência da fase em que você está antes de continuar.

| Fase | Leia |
| --- | --- |
| 1. Preflight | `references/preflight-e-controle.md` |
| 2. Atribuição de modelo | `references/atribuicao-de-modelo.md` |
| 3. Despacho | `references/despacho.md`, índice de `references/orca-traps.md` |
| 4. Ondas e aceite | `references/aceite.md`, `references/ondas-em-worktrees.md` |
| 5. Gate, correção e advisor | `references/gate.md`, `references/correcao-pos-gate.md`, `references/advisor-regra.md`, `references/advisor.md` |
| 6. Medição que decide | `references/medicao.md` |
| 7. Fecho | `references/fecho.md` |

## Regras que valem a execução inteira

1. **O time é do usuário, a distribuição é sua.** O usuário só lista os modelos; você decide tarefa e esforço sem perguntar, reparos inclusive. Nunca introduza modelo fora da lista: sem cobertura, pergunte.
2. **O coordenador é o engenheiro-chefe; o irreversível é seu.** Você decide o que entra, o que vira backlog e o que escala ao usuário. Git, mudança de schema, deploy e publicação são seus (worker não roda git). **Homologação e laboratório rodam automaticamente; deploy em produção NUNCA é padrão** — só ocorre sob instrução explícita do usuário no pedido.
3. **Aceite cada operação crítica pelo efeito.** Peça estado inicial, mudança e resultado observado. Varie o caso e confira o destino real.
4. **Interface aprovada.** Abra o guia de design local e o original antes do despacho. No aceite, confronte os pares de cada ID. Arquivo presente com prova incompleta bloqueia integração e publicação. Antes de distribuir modelos, confira a classificação e prepare o Verificador de Fidelidade Visual de `references/fidelidade-visual.md`.
5. **Proibido gate extra fora do plano.** Só rode os gates previstos no plano, cada um em **uma única rodada**. Sequência fixa: **gate roda uma vez → triagem de engenheiro-chefe e correções com teste → aprovação na suíte, laboratório e homologação → deploy** (produção só se o usuário pediu). **Nunca** dispare R2, R3… nem espere carimbo `APROVA` do gate. Gate extra só existe como **exceção**, quando o escopo mudar muito fora do plano, após explicar o motivo e receber autorização explícita do usuário.
6. **Rumo e limite do advisor:** decisão de negócio ou expansão de escopo vai ao usuário (com recomendação). Freio técnico (2ª falha real da mesma família em testes/E2E/lab, ou limite de candidatas/tentativas) vai ao advisor, no modelo do gate, com registro `ADV-n`. **O advisor não tem poder de pedir gate extra, exigir carimbo `APROVA` nem ampliar escopo**: só sugere o menor mecanismo seguro dentro do escopo atual; o coordenador descarta recomendações fora desse limite.
7. **Espera longa é visível.** Em espera > 15 min, avise em uma linha o que espera, de quem e quando olha de novo, e adiante o que não depende dela.
8. **Sonda externa não se adia em silêncio.** Se o usuário adiar medição externa antes do código, registre o que fica sem prova e marque `[SUPOSTO:]` nas tarefas dependentes.
9. **Reparo é do modelo da tarefa.** Conserte no aceite só o trivial sem decisão de comportamento; o resto volta ao worker no mesmo terminal.
10. **Worker escala, não improvisa** — trate escalação na hora.
11. **Código integrado sai de "a fazer" no mesmo commit:** mova plano, spec e anexos, atualize a linha de estado e declare o destino no relatório final.

## 1. Preflight

- **Perfil, regras e memória do projeto primeiro:** leia `CLAUDE.md` / `AGENTS.md`, **`.claude/plan-profile.md` (se existir)** e a **memória unificada do projeto** (quando disponível) antes de qualquer despacho. Em correção de defeito reproduzível em runtime, capture a **prova vermelha na base** em C0 antes de despachar workers.
- Leia o plano inteiro: precisa ter nível por tarefa, matriz de ownership, contratos literais, grafo com passos do coordenador e `Pronto quando` copiado da spec. Faltou um → pare e volte para `power-plans`.
- **Rode `plan-lint.py <plano> --spec <spec> --check-dirty`** (da pasta de `power-plans`): valida o perfil do projeto, acusa âncoras deslocadas e cruza `git status` do checkout contra a matriz de ownership antes do primeiro despacho.
- Tarefa do grafo que revisa o próprio plano não é execução: pule e diga que pulou.
- **Tarefa ou portão de criar/aprovar protótipo no plano bloqueia o início da execução:** pare e volte para `spec-interview` (aprovar protótipo durante a execução reabre a spec e invalida contratos).
- **Controle de avanço:** registre aceitação observável, freio de candidatas/tentativas (sem teto de tokens) e saldo pago autorizado num estado corrente único. Trocar SHA, worker ou sessão não zera tentativas.
- Lote com modelo estocástico não fecha em 100% por amostra: classifique cada vermelho (defeito vs variação) antes de abrir candidata, e leia as respostas dos verdes.

## 2. Atribuição de modelo

- **Antes de criar qualquer terminal**, monte a atribuição a partir dos modelos listados pelo usuário (**não pergunte modelo nem esforço**; pergunte só se nenhum modelo foi nomeado; atribuição fixa do usuário vale como está). Divida tarefas entre os modelos listados por força, custo, cota e risco e registre no documento do ciclo.
- **Esforço:** nomeado pelo usuário (ou fixado para um modelo) vale no ciclo todo. Sem nome, escolha entre `medium` e `xhigh` (baixa/média `medium`, `high` se produz contrato; complexa `high`, `xhigh` só se carrega risco não resolvido). Gate/advisor: nomeado ou maior esforço do CLI.
- **Smoke e remanejamento intra-roster:** rode smoke de 1 linha no CLI de cada modelo e confira cota antes da onda 1. Se conta/cota esgotar no meio do ciclo, redistribua tarefas pendentes apenas entre os demais modelos já listados pelo usuário, preservando capacidade do nível, registre e avise (sem cobertura → pergunte; nunca introduza modelo fora da lista — `references/atribuicao-de-modelo.md`).
- **`--model` dentro de `--command` + conferência no rodapé do TUI** antes de despachar. Subiu errado → feche e recrie. Descobriu tarde → pare, salve diff, restaure e refaça no modelo certo.

## 3. Despacho

- A mecânica (run, task com dependências, terminal, espera) é da skill `orchestration`: não a
  redocumente. Antes da primeira onda, leia o índice e a lista "leia sempre" de
  `references/orca-traps.md`; abra a armadilha quando o sintoma aparecer. Sem Orca, execute com o
  mecanismo de subagente que houver, mantendo ownership, ordem e gates.
- **Portão de capacidade:** nunca escreva no brief que o worker não pode algo sem ter provado.
  Rode o comando, leia a configuração do agente **do worker**, e escreva no brief a capacidade e o
  comando exato. Executou pelo worker o mesmo tipo de comando duas vezes: conserte o acesso dele.
- Ferramenta que você entrega ao worker lê só o segredo de que precisa.
- **Todo dispatch leva:** os caminhos da spec e do plano; a tarefa, pelo identificador; os
  arquivos dela, listados, e "nenhum fora desta lista"; os contratos que ela consome, colados
  literal; o que o projeto proíbe delegar; quem roda a verificação pesada; "escale em vez de
  improvisar" e o `Pronto quando` copiado do plano. Peça que a devolução mostre a mudança de
  estado e a prova do efeito nas operações críticas.
- Dado que um teste vai ler entra versionado antes do despacho.
- **A prova de neutralização só toca arquivo que o worker possui.** Se o alvo é de outro dono, a
  prova é sua, numa cópia isolada. Worker que morreu deixa a árvore suja até prova em contrário.

## 4. Ondas e aceite

- Suba no mesmo momento todos os workers cuja dependência já foi aceita. Uma tarefa sobe assim que
  o que ela espera foi aceito, sem aguardar as vizinhas.
- **A cada `worker_done`, sem esperar que peçam (`references/aceite.md`):** (1) leia relatório,
  diff e **abra diretamente arquivos novos ou críticos** (scripts verificadores, migrações,
  contratos), conferindo escopo contra o brief (fora da lista é devolução); (2) aceite com casos
  seus e **saída real executada em cópia limpa** (nunca relato sem comando provado) mais prova de
  neutralização: **teste negativo pareado com chamada positiva na mesma sessão viva** conferindo o
  código exato da camada sob teste (401/400 externo nunca prova guard interno), e **todo script de
  validação (visual, funcional ou SQL) retornando `exit != 0`** em qualquer asserção obrigatória
  falsa (nunca código 0 gravando `false` em JSON/log); (3) confira a task; (4) feche terminal e aba;
  (5) confirme na lista que sumiu. Não passou → task nova (`T<n>b`) no mesmo terminal.
- **Na integração (antes do gate):** execute obrigatoriamente o **teste integrado real de costura**
  (produtor ↔ consumidor sem mock espelhado, semeado com estado não-virgem).
- **Interface (`references/aceite.md`).** Cada responsável recebe o original versionado, guia
  visual, mapa, capturas e critérios da tarefa. Confira você mesmo `comparacao-T<n>.md`, as
  duas mídias de cada estado e os vídeos sincronizados quadro a quadro. Registre medidas e
  diferenças. Sem par válido, corrija ou deixe pendente. Desvio exige aval escrito do usuário.
- Rode você mesmo os passos do coordenador de cada onda, e verifique antes de abrir a próxima.
- Com ondas em worktrees: você é o principal; só você integra, publica, roda ponta a ponta, migra
  e escreve em dado. O coordenador de onda entrega o branch local já em rebase, sem PR.

## 5. Gate, correção e advisor

- **Aceite** é contínuo e sem orçamento. **Gate** é cartada única: revisor em outro modelo
  forte (`Gate / Advisor`, nunca modelo leve em mega-diff), sobre o candidato integrado, antes do
  passo irreversível, **sempre despachado em terminal visível do Orca** (nunca em processo de shell
  oculto como `claude -p`, nem inventando flags de modo estritamente somente leitura no CLI — basta
  instruir modo somente leitura no brief e conferir a árvore antes/depois). Em entregas grandes
  (> ~50 arquivos ou múltiplas superfícies), rode **1 único gate fatiado em leitores paralelos por
  superfície** (Banco/Schema · Servidor/Workers · Interface · Provas/Scripts), cada um no seu
  terminal visível do Orca com **livro de cobertura** (`arquivo | modo | status`) conferido pelo
  coordenador contra **100% de `git diff --name-only`** (`references/gate.md`).
- **PASSA** segue para a validação final prevista. **BLOQUEIA** exige conferir IDs e versão com `scripts/triagem.py` (`references/gate.md`) e aplicar a **triagem de engenheiro-chefe em 3 baldes**: (a) **corrigir agora** (regressão do PR, falha de teste/lab/homologação, risco grave de dado/privacidade ou contrato quebrado do plano), (b) **backlog/adiar** (bug pré-existente sem sintoma ativo ou paráfrase sintética de borda inventada pelo revisor) e (c) **escalar ao usuário** antes de agir (reescrita arquitetural não prevista ou expansão de escopo). Aproveite a revisão prevista do PR para o que mudou. Falha volta para correção via `systematic-debugging`, **jamais** repetindo o gate: quem fecha a correção e libera o deploy é a suíte, o laboratório/homologação e o aceite do coordenador.
- **Fidelidade visual independente** (`references/fidelidade-visual.md`). Mesmo sem gate, após aceite e correções técnicas e antes de integrar definitivamente ou publicar, despache uma única sessão limpa quando indicada. Só o coordenador corrige e comprova. O revisor nunca penaliza controle nativo por limitação do protótipo e audita o inverso (peça customizada onde o guia exige nativo). Exija o fechamento automático.
- **Trava pós-revisão de PR (`references/gate.md`):** qualquer correção nascida de revisão de PR que
  altere lógica de produção ou contrato exige **conferência cruzada de funções/rotinas irmãs** e
  **re-execução do teste integrado real de costura** sobre a árvore integrada antes do merge
  (proibido corrigir em subagentes isolados e mergear sem revalidar o conjunto).
- **Correção pós-gate** (`references/correcao-pos-gate.md`): mesma família em arquivos diferentes
  pede um ponto de estrangulamento, não remendo por call site; contraexemplos do brief são piso,
  não teto; revisor que acusa o instrumento do teste pede arreio, não correção; teste negativo
  precisa de controle positivo; mudou enum, campo ou estado, o entregável inclui o inventário dos
  consumidores; toda afirmação sua sobre entrega alheia leva o comando que a provou.
- **Advisor**, só em três pontos: a correção pretendida muda o mecanismo; um achado ou uma
  escalação contradiz contrato congelado ou afirmação de carga; ou um freio técnico disparou. Uma
  consulta por veredito ou episódio, como task `ADV-n`, com o brief dizendo a direção que você
  pretende. Registre no documento do ciclo o que ele recomendou, o que você decidiu e a
  divergência, e mostre toda divergência ao usuário. O advisor nunca manda rodar gate extra nem
  amplia escopo; a palavra final é do engenheiro-chefe (com rastro).

## 6. Medição que decide

- **Vermelho na versão antiga integrada, verde no candidato.** Cenário que não falha na versão
  antiga não prova o fix; registre-o como regressão, nunca como vermelho e verde.
- Use o comando exato e o recorte de suíte que o gate ou o script de publicação roda: leia o
  script, não a memória.
- Meça onde o deploy instala: cópia limpa só do versionado mais os arquivos do candidato, com as
  dependências pelo lock, base e candidato no mesmo ambiente. Arquivo ignorado dá verde emprestado.
- Teste que vai ser congelado se lê contra o que a próxima tarefa vai mudar, antes de congelar.
- Lista fechada (o que publicar, quem chama) se recalcula por um segundo método independente, e
  as duas têm de bater.

## 7. Fecho

- Identificador de ordem escolhido no plano (versão de migração, número de sequência) envelhece:
  leia o último aplicado no destino antes do passo irreversível e renomeie se ficou atrás.
- **Smoke real obrigatório antes de ligar a chave em produção (`references/fecho.md`):** antes de
  ativar qualquer feature flag ou chave nova, execute **1 transação ponta a ponta viva em cada fluxo
  principal novo** (nunca só no fluxo adjacente) e registre a evidência.
- Estage caminho por caminho e confira o que está estagiado. Nunca "adicione tudo".
- **Cron de verificação: nunca pendente.** Ele entra agendado no mesmo commit do fecho, com a
  prova de que a janela abre na data. Mudança que envia algo a pessoas reais leva também a leitura
  curta de 7 dias; se o plano não trouxe, acrescente e diga.
- **Portão de fecho — mover plano e spec (obrigatório):** antes de declarar o ciclo encerrado ou
  integrado, mova plano, spec e anexos (arquivo de estado, comparações) para a pasta do estado
  real ("em validação" ou "feito", nunca deixando em "a fazer" depois de integrar), atualize a
  linha de estado e as referências no mesmo commit, e declare no relatório final de onde para onde
  foram movidos. Faltou mover, o ciclo não fechou.
- **No fecho:** lint e testes você mesmo; commit; responder os portões de entrega do projeto;
  documentação exigida no mesmo commit; fechar tasks e terminais; conferir que toda `ADV-n` tem
  registro; dizer o que ficou de fora.
- **Preencha a parte de execução do `## Registro do ciclo` do plano** (o bloco e as regras estão
  nas referências da skill `power-plans`, arquivo `registro-do-ciclo.md`): emendas de contrato, escalações, veredito e achados do gate,
  comparação de tela, sonda externa e tokens medidos. Desconhecido é `nd`. Abrir PR mantém
  `entregue: nd` até comprovar a entrega prevista.
- Depois de entregue, quem atender uma rodada de correção pedida pelo usuário soma em
  `depois_de_entregue` no mesmo bloco.
- Uma linha por skill do ciclo: o que entra em qual arquivo, ou "nada entra, porque X".

## Documentação viva

Furo desta skill que **custou** entra no mesmo trabalho (conceito, não caso — `AGENTS.md` do plugin). Teto de 19 mil caracteres neste arquivo (`scripts/check-skills.sh`); detalhes em `references/`. Armadilha nova de orquestrador ou CLI vai para `references/orca-traps.md` com linha no índice (armadilha de projeto vai para o `AGENTS.md` dele). Escreva no clone git do plugin (esta pasta ou `~/.config/planning-workflow/clone`), rode `scripts/check-skills.sh`, commite só os caminhos alterados, dê push e rode `scripts/sync-harnesses.sh`.
