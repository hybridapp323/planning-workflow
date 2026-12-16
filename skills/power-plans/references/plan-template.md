# Esqueleto do plano

Copie a estrutura, não o conteúdo. Corte seções que a feature não usa, e diga que cortou.

---

```markdown
# <Feature> — plano de implementação (multi-agente)

**Spec:** `<caminho da spec>`
**Evidência:** `<caminho do snapshot da fase 0>` (diagnóstico) + `<fase 0.5>` (prescrição)
**Escala escolhida:** completa | parcial | mínima — <por quê>
**Estado:** a fazer | em validação desde AAAA-MM-DD, sai até AAAA-MM-DD (cron: <nome do cron agendado>) | feito em AAAA-MM-DD (<evidência>)

## 0. Como ler este plano

Cada tarefa é autocontida: dá para executá-la lendo a spec, esta seção e a tarefa.
Nenhuma tarefa toca arquivo de outra (§3). Nenhuma tarefa inventa formato que
já esteja congelado (§4).

Um worker que precisar sair do seu escopo escala, não improvisa.

## 0.1 Afirmações de carga (o que derruba este plano se for falso)

Cada linha é uma afirmação que sustenta uma decisão ESTRUTURAL, com a refutação que foi
tentada e o resultado. Quem executar e descobrir que uma delas é falsa **para e escala**: não
é ajuste de tarefa, é redesenho.

| # | Afirmação | Falsificador, em uma frase | Consulta ou grep que CONTA o falsificador | Contagem | Consequência |
|---|---|---|---|---|---|
| A1 | <ex.: "desativar Z é seguro porque Z é a única porta"> | <ex.: "existe outra porta"> | <a query ou o `grep`, literal> | <número, mesmo que 0> | <o que muda se não for 0> |

A linha só fecha com a contagem do falsificador. Contagem que confirma a afirmação mede outra
coisa e não fecha a linha.

**Pré-voo:** lint <n erros na primeira rodada> · verificador <n achados confirmados> (`pre-voo.md`).

**Revisão externa:** <quem revisou, quando, caminho do relatório> · <N bloqueadores: n documentais, n decisão do usuário, n redesenho; N aceitos>
· <o que foi recusado e por quê>. Se o usuário não pediu revisão, escreva "não solicitada". O
campo é registro, não pendência: revisão da spec ou do plano não é tarefa do grafo (§2).

## 1. Níveis de complexidade

| Nível    | Modelo            | Critério |
| -------- | ----------------- | -------- |
| Complexa | <MODELO_COMPLEXA> | erro caro ou difícil de detectar; precedência, invariante, concorrência, segurança, dado de produção |
| Média    | <MODELO_MEDIA>    | solução conhecida, escopo claro, erro aparece em teste ou na tela |
| Baixa    | <MODELO_BAIXA>    | mecânica, verificável por inspeção, sem decisão de design |
| Gate / Advisor | <MODELO_GATE> | revisão read-only adversarial (S<n>) e consulta de rumo (`ADV-n`, no máximo uma por veredito de gate); um modelo só para os dois papéis |

O usuário preenche a coluna Modelo na hora de executar.

## 2. Grafo de execução

    C0 (principal: congela contratos, cria a worktree da W2)
     |
     +-- W1 · principal, árvore atual ----------------------------------+
     |     T1 [Média] -----> T5 [Complexa]   (T5 sobe quando T1 é aceita) |
     |     T2 [Complexa]                                                  |
     +-- W2 · coordenador secundário, worktree e branch próprios --------+
     |     T3 [Média] -----> T6 [Média]      (T6 espera I1)              |
     |     I1: o principal integra T2; a W2 faz rebase antes de T6        |
     +--------------------------------------------------------------------+
     |
     C1 (principal: integra o branch da W2 na ordem de §2.3, suíte, aceite)
     |
     S1 [gate] --> C2 (migration, deploy)

**Caminho crítico:** C0 → T2 → I1 → T6 → C1 → S1 → C2

**Estimativa (ordem de grandeza):** ~<N> M tokens totais · ~<N> k de saída total (código + testes)
· ~<N> k de saída no caminho crítico → ~<N> min de geração efetiva (~10–15 tok/s com raciocínio e
ciclos de teste) + ~<N> min de coordenação + ~<N> min de esperas fixas (<quais>) [+ ~<N> min de
reserva pós-gate na escala completa]. Domina: <geração | coordenação | esperas>.

O gate é um só, antes do primeiro passo irreversível, sobre tudo que foi integrado até ali.
Nenhuma onda tem gate: quem a guarda é o aceite do coordenador dela e a integração em C1.

### 2.1 O que roda junto

| Onda | Tarefas | Onde | Por quê é seguro |
| ---- | ------- | ---- | ---------------- |
| W1   | T1, T2, T5 | árvore atual, principal | arquivos disjuntos (§3), contratos já congelados em C0 |
| W2   | T3, T6 | worktree própria, coordenador secundário | arquivos disjuntos da W1; a única aresta cruzada (T6←T2) passa por I1 |

Ondas paralelas: <sim: W1 (principal), W2 (secundário, §2.3) | não, porque <razão em uma linha>>.
Dentro de cada onda, uma tarefa sobe assim que as dependências dela foram aceitas.

### 2.2 O que NÃO roda junto

| Par | Razão |
| --- | ----- |
| T5 antes de T1 | T5 consome o contrato que T1 entrega e o principal aceita |
| T6 antes de I1 | T6 chama a regra de T2, que só chega à worktree da W2 pela integração |
| T2 antes de C0 | a fixture é a fonte da verdade da regra; sem ela T2 e T3 inventam regras diferentes |
| <arquivo> em W1 e W2 | só com ondas em worktrees: W1 muda <trecho a>, W2 muda <trecho b>; W2 integra depois e concilia no rebase |

### 2.3 Papéis por worktree (só com ondas paralelas em worktrees separadas)

| Papel | Onde | Pode | Não pode |
| ----- | ---- | ---- | -------- |
| Coordenador principal | árvore atual, onda <k> | integrar na branch principal, publicar (homologação inclusive), teste ponta a ponta, migração, escrita em dado, push | — |
| Coordenador da W<n> | worktree `<caminho fora do checkout>`, branch `<nome>` | despachar e aceitar T<x>..T<y>, suíte por nome, commit no próprio branch, rebase e conflitos | publicar, migrar, escrever em dado, integrar |

Ordem de integração: <W2, depois W3>. Entrega da onda: branch local, sem PR.

## 3. Ownership de arquivo (normativo)

Um arquivo, um dono. Ninguém edita arquivo de outro.

| Arquivo | Dono |
| ------- | ---- |
| `caminho/a.ts` | T2 |
| `caminho/b.tsx` | T9 |
| NOVO `caminho/c.test.ts` (irmão: `caminho/d.test.ts`; descoberto por `config:linha`) | T4 |

**Somente leitura para todos:** `caminho/c.ts`, `caminho/d.ts`.

| `testes/x.test.ts` (afirma o comportamento que FR-4 remove: **reescrever e renomear**) | T3 |

Linha NOVO cita o irmão existente do mesmo tipo e a configuração que o descobre, os dois com
`[LIDO:]`. Caminho novo deduzido de norma escrita é `[SUPOSTO]`. Teste existente que afirma
comportamento que o plano muda ou remove (unitário ou ponta a ponta) é linha desta tabela, com a
decisão escrita.

### 3.1 Traçado por requisito

Uma linha por FR que move dado ou comportamento. Cada célula é `arquivo:linha` com `[LIDO:]`; os
arquivos das células alimentam a matriz acima. Célula vazia é salto sem dono.

| FR | Onde nasce | Quem transporta | Quem decide | Quem emite (código **e** dados) | Efeito observável |
| --- | --- | --- | --- | --- | --- |
| FR-1 | `a.ts:40` | `contexto.ts:210` | `b.ts:88` | `c.ts:15`; template `<tabela>.<chave>` | <o que o usuário ou o teste vê> |

## 4. Contratos congelados

Escritos em C0, antes da onda 1. Ninguém altera sem passar pelo coordenador.

### 4.1 <Tipos / interfaces>

    <bloco de código literal e completo>

### 4.2 <Shape de request e response>

    <bloco de código literal e completo>

### 4.3 <Chaves de i18n / props de fronteira / fixture>

    <bloco de código literal e completo>

### 4.4 <Campo derivado: regra por origem>

    | Origem | Sinal na linha real | Valor do campo |
    | --- | --- | --- |

Todo campo que não é cópia 1:1 de uma coluna tem esta tabela, e cada origem uma medição própria.

### 4.5 <Ordem de eventos, se houver coordenação entre tarefas>

| Estado / evento | Quem inicia e confirma | Condição para avançar | Cancelamento / retorno |
| --- | --- | --- | --- |
| <etapa> | <dono e confirmação observável> | <condição, não só uma flag> | <comportamento> |

Identidade da execução: `<como rejeitar conclusão antiga>`. Para interface, referência:
`<spec §8.3, versão aprovada, link para o mesmo mapa, guias do projeto>`. Registre a visibilidade por etapa quando ela atravessar donos.

Para interface, mantenha uma linha literal com motivo real. Use `simples` para ajuste localizado mesmo repetido ou tela simples. Use `independente` para reformulação de várias telas, fluxo de várias etapas e estados, movimento complexo, transições coordenadas, componente compartilhado de grande impacto ou pedido explícito. Liste chaves por estado e variante, original, exceções, ambiente, meios de captura e custo. Reserve a sessão após aceite e correções técnicas e antes da entrega, com modelo indicado ou <MODELO_MEDIA>. O coordenador comprova as correções sem repetir a sessão.

Fidelidade visual: independente | transições coordenadas

## 5. Tarefas

### T<n> — <título> · **<Nível>** · <dependências ou "sem dependência">

**Arquivos:** `<caminhos que esta tarefa possui>`

**O que fazer:** <objetivo, em uma ou duas frases>

**Cobre:** FR-<n>, FR-<m> — ou *"infra, sem FR"* dito com essas palavras

**Contratos que ela consome:** §4.1, §4.2

**Assume que:** <um fato por linha, cada um com `[MEDIDO: cmd -> resultado]`, `[LIDO:
arquivo:linha]` ou `[SUPOSTO: o que o falsifica]`. Nenhum `[SUPOSTO:]` pode sustentar a
implementação: se sustentar, o primeiro passo desta tarefa e medi-lo, e "se der diferente,
PARE e escale">

**Pronto quando:** <se houver interface, IDs lado a lado, controles, gesto e janela de vídeo> <o cenário de aceitação do FR, COPIADO da spec: dado / quando / então. Não
parafraseie — o worker recebe esta frase literal no briefing. Se não existe cenário para copiar,
o buraco é na spec, e é lá que se conserta. Tarefa que mexe em detector de texto acrescenta aqui
a lista de variações e a amostra real de falso positivo (`references/classes-de-erro.md`, classe 17)>

**Não faça:** <o que pertence a outra tarefa e vai dar vontade de fazer aqui>

**Camada de prova:** <a mais barata que preserva o mecanismo afetado; peças reais,
peças simuladas e o que não comprova>. Se o risco for de interação/ordem, primeira prova
integrada: <percurso, dependências, dono e autorização necessária>, antes de ampliar variantes.

### S<n> — Gate de <o quê> · **Gate / Advisor** (`<MODELO_GATE>`) · depende de T<x>, T<y> · **bloqueia C<z>**

**Mandato:** revisar, não corrigir. Uma rodada. Devolve PASSA ou BLOQUEIA com a lista de achados
provados.

**Cobre:** <o candidato integrado até aqui: tudo que C<z> vai tornar irreversível>

**C<z> só depois de este gate ter rodado e das correções aceitas passarem na suíte e no E2E.
BLOQUEIA não repete o gate: triagem do coordenador, correção, suíte e E2E; teste que reprova volta
para correção. Segunda rodada só com autorização do usuário, para mudança grande fora do plano.**

## 5.1 Rastreabilidade (mecânica, não decorativa)

Preencha **depois** de escrever as tarefas, e **rode o `plan-lint.py`** — não confie na leitura,
que é justamente o que aprova o próprio texto.

| FR | Cenário que vira o "Pronto quando" | Tarefa |
| --- | --- | --- |
| FR-1 | <dado / quando / então, resumido> | T2 |
| FR-2 | <...> | T5 |

```bash
python3 <pasta da skill>/scripts/plan-lint.py <plano> --spec <spec>
```

Requisito que nenhuma tarefa cita é um requisito que nenhum worker vai ver. O lint acusa esse e os
outros defeitos mecânicos (`pre-voo.md`).

E os **casos de borda da spec (§5 de lá) são itens de trabalho, não documentação**: cada linha
recebe uma tarefa dona, ou a marca *"sem código, já coberto por FR-n"*. Linha de borda sem dono é
comportamento que a spec descreveu certo e ninguém implementou.

## 6. Passos exclusivos do coordenador

Só o coordenador roda estes. Nenhum worker.

### C0 — antes da onda 1
0. <E0, só se o desenho depende de fato externo: a chamada real à API ou ao modelo de terceiro, com o resultado cru. Adiar é decisão do usuário, escrita aqui, e as tarefas que dependiam ganham `[SUPOSTO:]`>
1. <verificar árvore limpa>
2. <escrever os contratos congelados de §4>
3. <commitar spec, plano e contratos, com caminhos explícitos>

### C1 — entre as ondas
1. <integrar as entregas da onda 1 e aceitar cada uma com casos seus>
2. <conferir que os contratos de §4 não mudaram>
3. <com ondas em worktrees: integrar o branch de cada onda na ordem de §2.3, com o rebase feito pela onda; suíte por nome depois de cada integração>
4. <com interface aprovada, abrir cada `comparacao-T<n>.md` e confrontar os pares medidos com os IDs do mapa no candidato. Ausência, incompatibilidade ou desvio sem aval bloqueia integração e publicação>

### C2 — depois de S1 (nunca antes)
1. <aplicar migration>
2. <regenerar tipos>
3. <verificar>

### C<n> — fecho
1. <lint, testes>
2. <commit>
3. Portões de entrega do projeto: <deploy? bundle? build nativo? publicação?>
4. Documentação viva que precisa acompanhar: <quais arquivos>
5. Mover plano e spec para <em validação> (pastas de estado do projeto, se houver) e reescrever as referências ao caminho antigo
6. Saída de <em validação> (power-plans, *Saída de "em validação"*):
   - Tipo: só interface (validada pelo usuário, publicada em produção, vai direto para <feito>) | com backend
   - Prazo (só com backend): 14 | 30 dias depois de chegar a produção — <por quê>
   - Cron de verificação (só com backend), agendado quando chegar a produção, roda no prazo:
     - Funcionando: <1 a 3 consultas agregadas de uso real, sem contas de teste>
     - Bug: <onde o erro apareceria e o limite que conta como bug>
     - Saída: relatório com veredito funcionando | bug | sem uso; não move arquivo nem commita
   - Leitura curta de 7 dias (só se a mudança envia algo a pessoas reais), contada de quando for ligada:
     - Dano: <duplicado | fora da janela | idioma errado | ação já feita; limite 0 em cada>
     - Saída: relatório com veredito; mesmo script do cron do prazo, pasta de controle própria

## 7. Riscos de orquestração

Estado corrente único: <fonte; último aceite; falha/família; tentativas; consumo;
evidência; próximo passo>. Atualizar, sem copiar a cronologia inteira.
Freios: <candidatas/tentativas por família quando um worker patina sem avanço; saldo/runs pagos já autorizados (se houver)>.
Sem teto de tokens (a estimativa em §2 serve apenas para dimensão). Freio técnico chama advisor;
produto, residual, ação não autorizada ou verba paga adicional continuam com o usuário.

| Risco | Mitigação |
| ----- | --------- |
| <worker sai do escopo> | ownership normativo em §3 e "não faça" em cada tarefa |
| <contrato divergente> | §4 congelado antes da onda 1 |
| <worktrees divergindo de uma branch principal que recebe outra onda antes> | ordem fixa em §2.3, rebase e conflitos pela onda, suíte por nome depois de cada integração |
| <correção fica no sintoma ou repete a mesma família> | advisor `ADV-n` no modelo/esforço de `Gate / Advisor`; uma consulta por veredito/episódio, com decisão e contraprova offline em §7 |
| <freio técnico de candidatas/tentativas atingido> | consultar advisor automaticamente; não perguntar só pela contagem, zerar tentativas ou elevar quota paga |
| <muitos testes verdes sem jornada aceita> | critério observável e prova integrada explícitos; campanha completa na candidata estabilizada |

## Registro do ciclo

<copie o bloco de `registro-do-ciclo.md`; preencha agora a parte da spec e a do plano, e deixe a de execução para o fecho. Desconhecido é `nd`>
```

---

## Notas sobre o esqueleto

**"Pronto quando" é cópia, não paráfrase.** Verificável não basta: *"quando `<runner> run
caminho/x.test.ts` passar"* é verificável e ainda assim não diz **o que** o teste tem de afirmar —
quem escreve o teste decide isso, pelo que entendeu. Cole o cenário da spec dentro do critério e as
duas coisas viram a mesma. E se você compactar as tarefas numa tabela em vez de um bloco por
tarefa, a tabela precisa carregar as colunas `FR` e `Pronto quando`: **coluna que não existe não é
preenchida**, e foi assim que um plano inteiro saiu com zero critérios de pronto.

**"Não faça" evita mais colisão que qualquer tabela.** O worker que termina cedo procura o que fazer a seguir. Diga a ele o que é dos outros.

**Gate é tarefa e bloqueio ao mesmo tempo.** Escreva o "bloqueia C<z>" no título, não só no corpo, senão ele vira revisão pós-fato. E é um por plano, antes do primeiro passo irreversível: a onda é guardada pelo aceite do coordenador, não por gate.

**Revisão da spec e do plano não é tarefa do grafo.** Ela é opcional, quem decide é o usuário, e
acontece antes de o plano ser entregue (`SKILL.md`, Fase 3). Não existe `S0` que bloqueia a onda 1:
o executor despacha o que está no grafo, e despacharia o revisor sem ninguém ter pedido. `S<n>` é
gate: revisa código escrito, antes de um passo irreversível.

**A seção 7 é onde vai o aprendizado operacional da execução anterior.** Se algo custou caro na última vez, ele mora aqui, com a mitigação junto.
