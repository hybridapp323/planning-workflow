# Esqueleto da spec

Copie a estrutura, não o conteúdo. Corte seções que a feature não usa, e diga que cortou.
Só existe no caminho arquitetural; sonda e limitada não ganham arquivo de spec.

---

```markdown
# <Feature> — spec de design

**Data:** AAAA-MM-DD · **Status:** rascunho | fechada em AAAA-MM-DD (todas as decisões fechadas) | em validação desde AAAA-MM-DD (implementada, falta a prova do §12) | validada em AAAA-MM-DD
**Plano:** `<caminho do plano, preenchido quando ele existir>`

## 0. Como ler esta spec

Requisito tem id (`FR-n`) e cenário de aceitação. Critério de sucesso tem id (`SC-n`) e
número. Decisão tem autoria. Fato tem etiqueta de procedência. O plano cita os ids: um
requisito removido fica marcado *removido*, nunca renumera os outros.

## 1. Problema

O que dói hoje, para quem, em que condição, e por que agora. Com a medição que sustenta:
`[MEDIDO: <query ou comando> -> <resultado cru>]`. Sem medição, `[SUPOSTO: <o que
provaria que não é assim>]`.

## 2. Critérios de sucesso

Como se mede que funcionou, do ponto de vista de quem usa, não do sistema. Número, prazo,
taxa ou contagem, com a baseline de hoje.

| ID | Critério | Baseline hoje | Como se mede |
| --- | --- | --- | --- |
| SC-1 | <ex.: "a primeira resposta chega em menos de 60 s"> | <ex.: "p50 = 4 min"> | <query, métrica, evento> |

## 3. Fora de escopo

O que esta feature explicitamente NÃO faz, um item por linha. Item que alguém pode achar
que está incluído vem com a razão.

- <o que não faz>: <por quê>

## 4. Requisitos

Um por bloco, testável, com id estável, e pelo menos um cenário de aceitação cada.

Dois casos pedem mais que um cenário de uma linha (categorias da varredura de cobertura):

- **Requisito atrás de chave ou opção:** um cenário com ela ligada por caminho que ela alcança,
  e um com ela desligada.
- **Requisito de vários passos** (conta, repete, espera, muda de estado entre interações): a
  tabela de casos do termo que classifica a entrada, o roteiro passo a passo e o cenário com as
  entradas literais.

| Entrada real | Conta como <termo>? | Decidido por |
| --- | --- | --- |
| "<fala ou evento tirado do histórico>" | sim / não | usuário, rodada <n> |

| Passo | Estado na entrada | O que chega | Quem decide (código ou modelo) | O que é contado | Estado na saída |
| --- | --- | --- | --- | --- | --- |

### FR-1 — <título>

<o que o sistema faz, em uma frase que dá para testar>

- **Dado** <estado inicial>, **quando** <ação>, **então** <resultado observável>.
- **Dado** <outro estado>, **quando** <ação>, **então** <resultado>.

### FR-2 — <título>

...

## 5. Casos de borda e caminho ruim

Erro, vazio, offline, timeout, sem permissão, dado que já existe, duplicado, concorrência,
limite. Cada caso diz o que acontece, ou aponta o FR que já cobre.

| Caso | O que acontece | FR |
| --- | --- | --- |
| <ex.: "a integração externa não responde"> | <comportamento> | FR-n |

## 6. Estado anterior

O que acontece com quem já usa a versão de hoje: dado legado, migração,
retrocompatibilidade, flag, janela em que o velho e o novo convivem.

## 7. Quem mais consome (bidirecional)

Quem **lê** o dado, campo, tela ou arquivo que isto muda; e quem mais **escreve ou emite**
o comportamento que isto altera. Feature nova morre em consumidor esquecido; feature que
remove comportamento morre em emissor esquecido.

| Quem | Lê / emite | O quê | Decisão |
| --- | --- | --- | --- |
| <job, tela, exportação, função> | lê | <campo> | mantido / adaptado / removido porque <razão> |

## 8. Design

Arquitetura, componentes, tratamento de erro. Uma unidade por bloco: o que faz, como se
usa, de que depende.

### 8.1 Fluxo do dado

    onde nasce  ->  quem transporta  ->  quem decide  ->  quem emite  ->  quem consome

Cada salto é um lugar que pode descartar o que você criou.

### 8.2 Contrato de dados

Formato no nível do comportamento: campos, tipos, semântica, o que é obrigatório, o que
pode ser nulo e o que nulo significa. O plano congela o literal em código a partir daqui.
Esta seção é a fonte do contrato congelado, não o substitui.

### 8.3 Referência e comportamento visual (só se houver interface afetada)

Condição que vale (uma das três): `<referência aprovada e exercitada pelo usuário em AAAA-MM-DD |
decisões visuais fechadas na entrevista, listadas abaixo | referência dispensada pelo usuário
porque …>`.

**Com aprovação, o protótipo define a interface.** Registre original, versão, variantes, guia visual lido e decisões do §9 que autorizam desvios. Atualize se o aprovado mudar. Vincule o mapa existente ou preencha abaixo, sem manter duas cópias. Marque no protótipo as peças que a demonstração apenas simula. Por ID indique reprodução fiel, representação nativa ou adaptação aprovada. Delimite o que pode variar por plataforma, o que permanece obrigatório e o vínculo com a decisão. O protótipo apenas simula controles nativos da plataforma: o guia visual define quais peças devem ser nativas, exceções pedem justificativa técnica aprovada, e a conferência nunca rebaixa peça nativa nem aceita substituto customizado sem exceção. A simulação de um material não altera o contrato de tamanho, gesto ou movimento.

| ID / FR | Região, estado e gatilho | Medida e origem | Controle real por plataforma | Movimento e prova |
| --- | --- | --- | --- | --- |
| <ID e FR> | <elemento, posição, visibilidade> | <geometria, texto, estilo e fonte> | <peça nativa ou motivo para adaptação> | <par estático ou janela, tempos, curva e efeitos> |
Se houver transição: `<origem -> etapas -> destino; o que confirma a conclusão e o que
pode aparecer junto>`. Interromper, sair e reabrir: `<estado preservado e quando repetir
é permitido>`. Movimento reduzido: `<resultado equivalente>`. Tempos e tolerâncias vêm
da referência medida ou de decisão explícita; não são inventados para preencher a seção.

## 9. Decisões, com autoria

| # | Decisão | Autoria | Rodada / razão |
| --- | --- | --- | --- |
| D1 | <decisão> | usuário | <rodada n> |
| D2 | <decisão> | assumida por mim | <por quê, e o que muda se for outra> |

As assumidas são a lista de revisão do usuário.

Conferência do construtor: <data>, <n> perguntas do leitor de contexto limpo, <n> de produto
(respondidas pelo usuário na rodada <n>).

## 10. Alternativas descartadas

Sempre inclui a mais simples e a de não fazer.

| Alternativa | Por que foi descartada |
| --- | --- |
| Não fazer / fazer menos: <o que seria> | <razão> |
| <abordagem B> | <razão> |

## 11. Premissas

Fato de que o design depende, um por linha, com `[MEDIDO:]`, `[LIDO: arquivo:linha]` ou
`[SUPOSTO: <o que o falsifica>]`. Premissa `[SUPOSTO:]` de que um FR depende vira medição
na fase de evidência do plano.

## 12. Como se prova

Para cada FR: tipo de prova (unitário, integração, ponta a ponta, medição em produção) e o
que ela tem que demonstrar. Prova que só existe escrita é hipótese.

| FR | Tipo de prova | O que demonstra | Limite da prova |
| --- | --- | --- | --- |
| FR-1 | <tipo> | <o que tem que falhar se o FR não valer> | <o que fica simulado ou não observado> |

## 13. Decisões em aberto

Só existe se o usuário mandou parar com decisão aberta. Cada linha: a decisão, o default
assumido, o que muda se for outro.
```

---

## Notas sobre o esqueleto

**Ids são estáveis.** `FR-n` e `SC-n` são o que o plano, o gate e o teste vão citar. Requisito
que sai fica marcado *removido* com a razão; renumerar quebra toda referência que já existe.

**Cenário de aceitação é de onde nasce o "Pronto quando".** Cada tarefa do plano termina num
critério verificável, e o lugar mais barato de escrevê-lo é aqui, antes de existir tarefa. Um
FR sem cenário é um requisito que ninguém sabe como provar.

**Contrato aqui, contrato no plano: são dois níveis, não duplicação.** §8.2 fixa o contrato no
nível do comportamento (o que o campo significa, quando é nulo). O plano congela o literal em
código (tipo, interface, fixture) antes da primeira onda. Não tente fundir os dois: o da spec
sobrevive a uma mudança de linguagem; o do plano é o que dois workers em paralelo precisam.

**§5 e §7 são a matriz de consumidores que o plano hoje conserta a posteriori.** Escritas aqui,
elas chegam ao plano prontas, em vez de aparecerem na validação da spec como lacuna.

**§7 nomeia o ponto de inserção; ela não audita o hospedeiro.** "`X.tsx` — novo consumidor: uma
linha de inserção" registra onde a peça entra e não diz nada sobre o que a tela já faz com os
valores que a peça vai consumir. Uma peça nova pode nascer correta e herdar a data errada, o fuso
errado ou a unidade errada de quem a hospeda. Quando a linha da matriz for "insere aqui", leia o
hospedeiro antes de fechar a spec.

**A etiqueta de procedência é a mesma do plano** (`[MEDIDO:]`, `[LIDO:]`, `[SUPOSTO:]`, ver
`power-plans`). Uma spec que já etiqueta as premissas diz à fase de evidência do plano o que
ainda precisa ser medido, sem obrigar a reler tudo.

**Seção que não se aplica é cortada, e o corte é dito.** Seção preenchida com enchimento para
"completar o template" é o defeito que este esqueleto existe para evitar: ela parece rigor e
esconde o que faltou perguntar. Duas linhas honestas ("não há estado anterior: a tabela é nova")
valem mais que um parágrafo genérico.

**Três coisas do esqueleto não são opcionais** (requisito com id e cenário, critério com número e
baseline, e a matriz de quem consome e emite), porque em prosa a regra não segurou. Medido em
2026-09-02: de duas specs arquiteturais do mesmo ciclo, uma saiu com 14 seções e a outra com 4, sem
decisão com autoria nem alternativa descartada.

**Exemplo é asserção, não ilustração.** Toda tabela de valores de referência é calculada a partir da
regra que a spec enuncia, com a coluna intermediária à mostra. Medido em 2026-09-03: uma tabela de 6
perfis de referência trazia 3 linhas que nenhuma regra única de arredondamento produzia; passou pela
leitura do usuário e só caiu na implementação, quando um worker calculou os 6 e escalou em vez de
dobrar o código para caber na tabela.
