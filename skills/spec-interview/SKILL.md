---
name: spec-interview
description: >-
  Transforma uma ideia ainda aberta em uma spec fechada, através de uma
  entrevista em rodadas: mapeia a árvore de decisões, pergunta em lote tudo que
  já dá para decidir agora com a resposta recomendada em cada pergunta, busca
  sozinha os fatos que estão no código ou no banco, e só para quando não sobra
  decisão em aberto; só então escreve a spec, sem pedir aprovação. Use para
  feature nova grande, subsistema novo ou pedido com escopo ainda aberto, e ao
  ouvir "tenho uma ideia", "me entrevista", "me pergunta", "não sei bem o que eu
  quero", "fecha o escopo comigo", "escreve a spec", "brainstorm". NÃO use para
  mudança delimitada que o usuário já descreveu por inteiro, nem para protótipo
  ou investigação: isso se faz direto. É o estado de entrada do ciclo completo:
  termina invocando `power-plans`. Nenhuma linha de código sai daqui sem pedido
  explícito de implementação.
---

# Da ideia à spec fechada

## O que sai daqui

Decisões de produto fechadas antes de construir: em obra grande viram spec escrita; em obra pequena, design curto no chat. Nunca worker no ar. Escreva no idioma do usuário.

<PORTAO-DURO>
Não invoque skill de implementação, não escreva código, não crie arquivo de projeto e não execute nenhuma ação de implementação até o usuário pedir explicitamente a implementação. Spec e plano prontos não são esse pedido. Isso vale para TODA tarefa em TODO caminho abaixo: a cerimônia escala; o portão nunca.

Segundo portão: **nada se escreve, nem spec nem código, enquanto houver decisão de produto em aberto, galho sem resposta ou protótipo pendente de aprovação.** Em troca, a spec não espera aprovação: decisões e protótipo (quando houver) fechados, spec escrita e conferida, `power-plans` direto.
</PORTAO-DURO>

## Duas decisões separadas: quanto perguntar e quanto escrever

**Quanto perguntar não depende do tamanho.** Decisão de produto (muda o que o usuário vê, o dado gravado ou o custo) vira pergunta em todo caminho até a fronteira esvaziar. Decisão técnica e condução do trabalho você toma e avisa. Pedido curto não é pedido fechado ("adiciona login" esconde uma dúzia de decisões).

**Quanto escrever depende do tamanho da obra.** Diga o caminho em voz alta antes da primeira pergunta e confirme o tamanho final quando as decisões fecharem.

| Caminho | O que é | O que produz |
| --- | --- | --- |
| **Sonda** | Viabilidade ou protótipo ("dá pra…", "faz um protótipo de…"). | Resposta ou protótipo descartável. Diga em 2–3 frases o que vai testar e reporte como recomendação. |
| **Direta** | Mudança em código existente neste repositório, sem decisão de produto aberta: você lista arquivos e prova antes de começar. | Nada desta skill. Diga em 3–5 linhas o que vai fazer e como prova, e faça. |
| **Limitada** | Obra pequena com decisão de produto aberta: um agente numa sessão, desfaz com revert. | As rodadas necessárias, design curto no chat dizendo o assumido e implementação pelos portões do projeto. Sem arquivo de spec nem plano. |
| **Arquitetural** | Projeto ou subsistema novo, capacidade nova com fluxo próprio, vários donos/contratos ou dado irreversível. | Processo inteiro: contexto, rodadas até esvaziar a fronteira, varredura de cobertura, spec, auto-revisão, conferência do construtor e `power-plans` direto. |

**O que separa limitada de arquitetural é o tamanho da obra, não o número de perguntas.** Suba quando o design passar de dez linhas de chat ou surgir segundo dono, e diga por quê. Direta e limitada medem código que existe neste repositório (`references/profundidade.md`).

## Fase 1 — contexto, antes da primeira pergunta

1. **Base atualizada e perfil primeiro:** antes da primeira pergunta, confira `git fetch` / `HEAD` contra a branch principal remota (se atrás ou suja por outra sessão, trabalhe em worktree/cópia limpa da remota); só então leia `CLAUDE.md` / `AGENTS.md`, `.claude/plan-profile.md` (se existir) e o que eles mandam consultar.
2. **Pesquisa é de subagente; a sua janela é da entrevista.** Explorar código, docs, histórico e web vai para subagentes de contexto limpo em paralelo, cada um com pergunta estreita e retorno com `arquivo:linha`. Você lê direto só as regras acima e a linha que sustenta uma decisão (resumo de subagente é pista). Sem subagente no harness, leia só o necessário.
3. **Fato é trabalho seu, decisão é do usuário.** Nunca pergunte ao usuário o que você pode medir no código ou no banco. Não bloqueie a rodada inteira por uma busca: pergunte agora o que já está pronto.
4. **Fato externo é sonda, não premissa.** Comportamento de API externa ou modelo de que o desenho depende mede-se com chamada real agora ou como passo inicial do plano.
5. **Feature com tela só fecha com referência visual (`§8.3`) — nenhum protótipo vai para o plano ou a execução:** antes de fechar spec ou design curto com interface, tem de valer uma das três condições detalhadas em `references/coverage-scan.md` — (1) protótipo ou tela existente aprovada e **exercitada** pelo usuário; (2) decisões visuais fechadas na entrevista (apenas quando não há tela nova nem protótipo exigido); ou (3) dispensa registrada. Se houver tela nova, mudança visual relevante ou regra do projeto pedindo protótipo antes de implementar, **crie, valide e aprove o protótipo aqui na entrevista antes de fechar a spec** — nunca delegue protótipo ou aprovação de protótipo para uma tarefa do plano ou da execução (qualquer ajuste no protótipo altera a spec e os contratos; `spec-lint.py` reprova `prototipo-adiado`). Com referência aprovada, extraia dela o que governa e pergunte só lacunas ou conflitos.

### Questione o caminho antes de abrir a árvore

O pedido costuma chegar como **caminho**, não **objetivo**. Escreva em uma linha o objetivo por trás do pedido (se não der, essa é a primeira pergunta aberta) e confira se o caminho pedido é o mais barato e respeita decisões registradas. Havendo caminho muito mais barato ou conflito, apresente trade-off e recomendação **antes** de perguntar o como. Se o usuário reafirmar, registre com a alternativa descartada e siga. Mesmo tema: uma spec e um plano em ondas paralelas (um leitor por trilha); separe só subsistema ou defeito sem relação (`references/profundidade.md`).

## Fase 2 — as rodadas

Trate o problema como **árvore de decisões**. A **fronteira** é o que já dá para perguntar agora sem chutar resposta. Pergunte a fronteira inteira numa rodada, cada pergunta com recomendação, e espere. Respostas abrem novos galhos; **pergunta dependente de outra ainda aberta pertence à rodada seguinte.**

### Formato das perguntas

- **Modal nativo do harness** (`AskUserQuestion` no Claude Code): até 4 perguntas por chamada (mais de 4 → duas chamadas; nunca funda duas decisões). Cada pergunta com 2–3 opções, a recomendada primeiro com `(Recomendado)` e o custo de cada opção em uma linha (`preview` se visual/código).
- **Sem modal no harness:** texto numerado (`❓ **Q1** — **<título>**: <pergunta>` seguido de `➡️ <recomendação e por quê>`).
- **Toda pergunta traz recomendação** aceitável com "sim", e **toda opção oferecida precisa caber na máquina existente** (confirme no código, rotas, limites de API e permissões antes de colocar no modal — `references/profundidade.md`).

### O que perguntar

Propósito, restrição, critério de sucesso e o que costuma ficar oculto: **fora de escopo**, **quem mais consome/emite**, **caminho ruim** (erro, vazio, offline, permissão, dado existente), **estado anterior** (migração, retrocompatibilidade, dado legado) e **como se mede sucesso**. Corte sem dó o que ninguém pediu (YAGNI).

## Profundidade: quando a entrevista acabou de verdade

**A entrevista não acaba quando você já consegue escrever alguma spec: acaba quando a fronteira esvazia e a varredura de cobertura não acusa categoria ausente.**

### O teste de fechamento

Antes de encerrar, em todo caminho, faça por escrito (na limitada, o passo 4 usa a lista de *O que perguntar*):

1. **Liste toda decisão que você tomou sozinho** (formato, nome, ordem, default, limite, vazio, local).
2. **Cada escolha com efeito no que o usuário vê, dado gravado ou custo vira pergunta na próxima rodada.** Só detalhe interno sem efeito externo fica como `"assumida por mim"`.
3. **Não feche a spec nem avance ao plano com decisão de produto em aberto.** Mesmo que a revisão reabra a questão, pergunte no chat com sua recomendação e aguarde resposta explícita. Silêncio nunca conta como resposta.
4. **Percorra `references/coverage-scan.md` inteiro**, incluindo a **Matriz de convivência com o sistema vivo** (1. colisão com regras, exceções e dados legados ativos em produção; 2. convivência entre versões no rollout e rollback seguro; 3. compatibilidade de versão/SDK entre homologação e produção ao mudar parâmetro de banco/gateway/infra; 4. rotas e pontos de montagem reais antes de especificar modos de tela). Todo **Parcial** ou **Ausente** vira pergunta da próxima rodada ou linha explícita na spec: *"não se aplica porque X"*.

Sobrou item no passo 1 (mais de 2–3 internos) ou categoria aberta no passo 4 → monte nova rodada.

### Rodadas e parada precoce (`references/profundidade.md`)

- **Só pare quando uma rodada inteira não abrir galho novo.** No arquitetural, uma rodada é sempre pouco.
- **Sinais de parada precoce:** "por padrão"/"provavelmente"; duas implementações bem diferentes possíveis; não sabe o que fica fora ou o impacto em quem já usa; resposta "tanto faz" sem fechar recomendação; opção contradizendo requisito já dito sem avisar no próprio texto da opção.
- **"Chega, escreve" ou "pode seguir" com decisão aberta** nunca autoriza spec aberta nem reclassificar decisão de produto como `"assumida por mim"`: liste as restantes com recomendação e peça aval único.

## Fase 3 — o design

No arquitetural, escolher entre 2–3 abordagens entra numa rodada como decisão da árvore. Esvaziada a fronteira e a cobertura, o design vai direto para a spec (sem perguntar "está de pé?"). Surgiu decisão aberta ao desenhar → volta como rodada e a spec espera. Cubra arquitetura, componentes, fluxo do dado, erro e prova. Desenhe unidades pequenas e isoladas; em código existente, siga os padrões locais e deixe refatoração alheia fora.

## Fase 4 — escrever a spec (só no caminho arquitetural)

Salve imitando specs existentes (`docs/specs/`, `docs/**/specs/`, `specs/`); sem nenhuma, crie `docs/specs/AAAA-MM-DD-<topico>-design.md` e avise. Com pastas por estado, a spec nasce em "a fazer" e acompanha o plano.

Use `references/spec-template.md` (corte seções não usadas e registre o corte). Obrigatórios: requisitos com id (`FR-n`) e cenário *dado/quando/então*; critérios de sucesso (`SC-n`) com número e baseline; matriz bidirecional de quem consome e emite; **alternativas descartadas e por quê**; **decisões com autoria** (*usuário* ou *assumida por mim*).

### Auto-revisão, antes da conferência

1. **Verificador mecânico:** rode `python3 <pasta desta skill>/scripts/spec-lint.py <spec.md>` — todo erro se conserta **antes** da conferência do construtor.
2. **Placeholder e ambiguidade:** zero "TBD", "a definir", seção vazia ou termo vago (`references/coverage-scan.md`, *Placeholders*).
3. **Contradição e escopo:** resposta mais nova **substitui** frase anterior; tire subsistema ou defeito alheio ao tema.
4. **Decisão órfã:** qualquer `"assumida por mim"` que muda comportamento, dado ou custo para a escrita e vira rodada.
5. **Rastreabilidade, exemplo e tela:** todo `FR` tem cenário e linha em "como se prova"; todo `SC` tem número e baseline; tabela de valores de referência foi calculada com coluna intermediária (`references/spec-template.md`); se há interface, §8.3 declara qual das três condições da Fase 1 vale.

### Conferência do construtor, antes do plano

Auto-revisão e `spec-lint.py` limpos, despache um subagente de contexto limpo (modelo intermediário) com o brief de `references/conferencia-do-construtor.md` (em spec grande/multi-trilha, um leitor por trilha). Ele lista onde teria de chutar e confere a Matriz de convivência. O já respondido entra na spec; o técnico você decide como assumido; **toda pergunta classificada como `PRODUTO` volta ao usuário numa rodada única e o plano espera — NUNCA a transforme em `"assumida por mim"`, mesmo se o usuário disser `"pode seguir"`.**

### Sem portão de aprovação: direto para o plano

Conferência fechada, mostre no chat em até dez linhas o que o usuário pode contestar (decisões `"assumida por mim"`, fora de escopo e referência visual se houver), informe o caminho da spec e invoque `power-plans` no mesmo turno.

## Estado terminal

- **Sonda, direta e limitada:** fluxo da tabela de caminhos, sem documento de plano.
- **Arquitetural:** spec escrita, lintada e conferida → invoque **`power-plans`** direto, sem esperar aval, e nenhuma skill de implementação ou execução.

## Sinais de que você está se enganando

| Pensamento | Realidade |
| --- | --- |
| "Tem muita pergunta, melhor abrir a spec" | Quem pede spec é o tamanho da obra, não o número de perguntas. |
| "Falta uma decisão, escrevo e ele corrige depois" | Spec não começa aberta e não há portão de aprovação depois: faça a rodada. |
| "Ele disse 'pode seguir', marco produto como assumida" | Decisão de `PRODUTO` nunca vira `"assumida por mim"`: liste recomendações e peça aval único. |
| "Cresceu, mas já estou acabando" | Complexidade escondida sobe o caminho no meio. Pare e diga. |
| "Detalhe, decido na implementação" | Muda o que o usuário vê, dado ou custo → pergunte em qualquer caminho. |
| "Percorri a árvore, então cobri tudo" | A árvore só tem os galhos abertos. Rode `references/coverage-scan.md` e a Matriz de convivência. |
| "A tela eu descrevo em texto" | Decisão de tela se toma vendo: referência exercitada, decisões fechadas ou dispensa. |
| "Crio e aprovo o protótipo numa tarefa do plano antes da tela" | Nenhum protótipo vai para o plano ou a execução: mudança no protótipo reabre a spec e os contratos. Aprove aqui na `spec-interview`. |
| "Ele pediu esse caminho, só detalhar" | Escreva o objetivo e cheque caminho mais barato antes da primeira rodada. |
| "Ele não questionou, concordou" | Silêncio não é aval; ele só viu o que você mostrou. |

## Documentação viva

Pergunta que faltou e **custou** retrabalho entra aqui ou em `references/` no mesmo trabalho (conceito, não caso — siga o `AGENTS.md` da raiz do plugin). Teto de 19 mil caracteres neste arquivo (`scripts/check-skills.sh`); detalhes e medições vão para `references/`. Escreva no clone git do plugin (esta pasta ou `~/.config/planning-workflow/clone`), rode `scripts/check-skills.sh`, commite só os caminhos alterados, dê push e rode `scripts/sync-harnesses.sh`.

---

*Classificação por caminhos, portão duro e auto-revisão adaptados da skill `brainstorming` ([superpowers](https://github.com/obra/superpowers), MIT, Jesse Vincent); rodadas de fronteira da skill `grilling`.*
