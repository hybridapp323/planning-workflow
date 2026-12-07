# Preflight e controle de avanço

Referência da skill `orchestrating-execute`. Leia antes do primeiro comando da execução.

## Preflight

1. **Perfil e regras do projeto primeiro:** leia `CLAUDE.md` / `AGENTS.md` e **`.claude/plan-profile.md`
   (se existir)** antes de qualquer despacho — é ali que moram proibições de delegação, regras de
   checkout/worktree, portões de entrega e o validador próprio do projeto.
2. Leia o plano inteiro antes de qualquer comando. Ele precisa ter, no mínimo:

- nível de complexidade em cada tarefa;
- matriz de ownership de arquivo;
- contratos congelados escritos literal;
- grafo com dependências e passos do coordenador;
- **um `Pronto quando` por tarefa, copiado de um cenário de aceitação da spec.**
- para tarefa com risco de interação/ordem, camada de prova, peças reais/simuladas e
  primeira prova integrada com dependências e dono explícitos.

Faltando qualquer um, **pare e volte para `power-plans`**. Executar um plano sem ownership é combinar colisão; sem contrato congelado é combinar divergência; **sem critério de pronto é combinar que o coordenador invente um — e ele vai inventar relendo a spec, que é exatamente onde o sentido se perde.** Custa menos consertar o documento agora.

O quinto item tem uma verificação mecânica, e ela custa segundos: rode de novo o `plan-lint.py`
da skill `power-plans`, **com `--check-dirty`**:

```bash
python3 <pasta-de-power-plans>/scripts/plan-lint.py <plano> --spec <spec> --check-dirty
```

Ele lê `.claude/plan-profile.md`, acusa requisito que nenhuma tarefa cita, detecta caminho e linha
que deixaram de existir desde a escrita do plano **e cruza `git status` do checkout principal contra
a matriz de ownership** para detectar antecipadamente arquivo sujo de outra sessão que bloquearia
commits ou fast-forward no fecho (medido em 12/2026: edição não commitada de outra sessão em
arquivo da matriz só foi descoberta no fecho, travando a sincronização final). Erro novo é âncora
deslocada ou colisão de checkout: resolva antes de despachar.

Medido em 2026-09-03: a spec tinha 13 FRs com cenário executável; o plano citava **6 deles zero vezes** e não tinha nenhum `Pronto quando`. O coordenador escreveu o critério de cada briefing de cabeça, e um campo que a spec mandava tratar como *"desconhecido, nunca zero"* virou "zero" no briefing — um valor inventado entrou na conta como se fosse medido, e o defeito só apareceu na revisão adversarial do fim. `plano=0` num FR é um requisito que nenhum worker vai ver.

Confirme também que a árvore está limpa do que interessa, e que você sabe quais arquivos modificados **não** são deste trabalho. Sessões paralelas deixam lixo, e ele acaba num commit errado.

**Revisão da spec ou do plano dentro do grafo não é passo de execução.** Se o plano traz uma
tarefa que revisa o próprio plano (um `S0 — revisão externa do plano`, "bloqueia a onda 1"), ela
só roda se o usuário pediu a revisão nesta sessão, com o modelo que ele nomeou. Sem pedido: pule,
diga em uma linha que pulou, e comece em C0 / onda 1. Medido em 2026-09-22: um executor abriu o
ciclo despachando o revisor do plano, uma task no run e nenhum worker, sem que o usuário tivesse
pedido revisão. Gate (`S<n>` sobre código escrito, antes de passo irreversível) é outra coisa e
segue a seção *Dois mecanismos de qualidade*.

**Protótipo ou aprovação de protótipo no grafo bloqueia a execução.** Se o plano traz tarefa,
arquivo `NOVO` ou portão aguardando criação ou aprovação de protótipo pelo usuário durante a
execução, **não inicie a onda 1**: pare e devolva para `spec-interview`. Aprovar protótipo no meio
da execução muda decisões de produto, reabre a spec e invalida contratos já congelados. O
`plan-lint.py` acusa isso como `prototipo-no-plano`.

## Controle de avanço e custo

Registre no plano o comportamento observável de aceitação, o freio técnico de candidatas e
tentativas (para intervir se um worker patinar sem solução) e o saldo pago já autorizado. A
estimativa de tokens e tempo do plano serve apenas para noção de dimensão, nunca como teto de
parada de tokens. Mantenha um estado corrente único: fonte, último aceite,
falha/família, tentativas acumuladas, consumo, evidência e próximo passo; ligue logs por
referência. Contagem de testes verdes não aprova jornada vermelha ou prova modelo simulado.

Faça diagnóstico focal e contraprovas durante o reparo; estabilize a candidata antes da
campanha completa obrigatória. Repetir exige mudança relevante, falha ou dúvida concreta.
A segunda reprovação da mesma família ou o freio técnico do plano/runner (inclusive três a
cinco candidatas) chama automaticamente o advisor. Trocar SHA, worker ou sessão não zera
tentativas. Para texto aberto, avalie estado estruturado e composição antes de mais exceções.

**Lote com modelo estocástico não fecha em 100% por amostra.** Se cada cenário passa 96% das vezes, 25 juntos passam
cerca de metade das vezes; corrigir a redação de cada vermelho novo abre uma candidata por rodada e não converge.
Antes de abrir candidata, classifique o vermelho: defeito (repete no mesmo SHA, ou nasce do seu código) vai para
correção; variação (abaixo de 1 em 3 no histórico do dia) vai como resíduo medido ao usuário, que decide. A
correção de defeito de redação se prova contra o corpus de TODAS as respostas reais do dia, nunca contra a última
frase. E verde não é aceite: leia as respostas dos verdes. Medido em 01/11/2026 (vertical nova, 5 candidatas):
a leitura achou três defeitos que as asserções passavam, um deles por oráculo de substring curta ("IA" dentro de
"informações").
