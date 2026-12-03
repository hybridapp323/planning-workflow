# Exportação de pedidos — spec de design

**Data:** 2026-11-10 · **Status:** fechada em 2026-11-10

## 0. Como ler esta spec

Requisito tem id (`FR-n`) e cenário de aceitação. Critério de sucesso tem id (`SC-n`) e número.
Não usar placeholders como TBD ou "a definir" nas seções normativas.

## 1. Problema

Exportar relatórios demora 45 s no pico `[LIDO: app/functions/motor/_lib/alpha.ts:3-5]`.

## 2. Critérios de sucesso

| ID | Critério | Baseline hoje | Como se mede |
| --- | --- | --- | --- |
| SC-1 | Exportação de até 5000 linhas conclui em menos de 5 s | 45 s | Tempo p95 registrado no log de jobs |
| SC-2 | Taxa de erro nas exportações cai para 0% | 4% | Contagem de jobs com falha em 14 dias |

## 3. Fora de escopo

- Agendamento recorrente por e-mail: fica para ciclo futuro.
- Não altera a tela de login nem cria modal de cadastro.

## 4. Requisitos

### FR-1 — Gerar arquivo CSV paginado

O serviço lê registros em lotes de 500 e escreve o CSV no armazenamento.

- **Dado** um lote de 1200 pedidos, **quando** o usuário aciona a exportação, **então** o sistema gera um CSV válido com 1200 linhas.

### FR-2 — Exibir botão de exportação na tela de pedidos

A tela de pedidos exibe o botão "Exportar CSV" no cabeçalho da lista.

- **Dado** um usuário autenticado na tela de pedidos, **quando** clica em "Exportar CSV", **então** o download inicia com feedback de carregamento.

### FR-3 — Requisito removido

Removido: formato XML saiu do escopo na rodada 1.

## 5. Casos de borda e caminho ruim

| Caso | O que acontece | FR |
| --- | --- | --- |
| Lista vazia | Gera CSV só com cabeçalho | FR-1 |

## 6. Estado anterior

Exportações antigas em memória convivem atrás da chave `export_v2_enabled` durante o rollout de 7 dias; sem mudança nas rotas existentes.

## 7. Quem mais consome (bidirecional)

| Quem | Lê / emite | O quê | Decisão |
| --- | --- | --- | --- |
| `src/modulo.ts` | lê | função de formatação | mantido |

## 8. Design

Serviço em `app/functions/motor/_lib/alpha.ts` `[LIDO: src/modulo.ts:4]`.

### 8.3 Referência e comportamento visual

Condição que vale: **referência aprovada e exercitada pelo usuário em 2026-11-10** (`docs/prototipos/exportacao.html`).

| Elemento / ação | Posição, grupo e destaque | Estado em que aparece | FR |
| --- | --- | --- | --- |
| Botão "Exportar CSV" | Cabeçalho da lista, à direita, secundário | Sempre visível na tela de pedidos | FR-2 |

## 9. Decisões, com autoria

| # | Decisão | Autoria | Rodada / razão |
| --- | --- | --- | --- |
| D1 | Limite máximo de 5000 linhas por exportação | usuário | rodada 1 |
| D2 | Nomear o helper interno como `csvStreamWriter` | assumida por mim | detalhe puramente interno de nomenclatura |

## 10. Alternativas descartadas

| Alternativa | Por que foi descartada |
| --- | --- |
| Não fazer | Tempo atual de 45 s gera timeout |

## 11. Premissas

- `[LIDO: app/functions/motor/_lib/beta.ts:2]` o auxiliar exporta o conector.

## 12. Como se prova

| FR | Tipo de prova | O que demonstra | Limite da prova |
| --- | --- | --- | --- |
| FR-1 | unitário | Lotes de 500 geram 1200 linhas | Armazenamento simulado |
| FR-2 | integração | Botão dispara download | Sem rede real |
