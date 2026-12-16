## Ciclo de trabalho — plugin `planning-workflow`

**Comece pelo tamanho do pedido, não pela skill.** A maior parte dos pedidos não precisa de spec nem de plano.

| O pedido é | Faça |
| --- | --- |
| Mudança delimitada: você lista os arquivos e a prova antes de começar, e ela se desfaz com revert | **Direto, sem rito de planejamento.** Leia o que vai tocar, diga em 3–5 linhas o que vai fazer e como prova, e faça. Sem spec, plano ou revisão externa |
| Bug, teste falhando, erro, "não funciona" | `systematic-debugging` |
| Feature nova grande, subsistema novo, ou pedido com **escopo aberto** (muitas decisões de produto ou decisões em cadeia) | `spec-interview` |
| Spec fechada com vários donos, contrato entre tarefas, ou mudança estrutural, segurança, dinheiro, isolamento ou dado irreversível | `power-plans` |
| Plano pronto **e pedido explícito do usuário para executar** | `orchestrating-execute` |

Protótipo, investigação e pergunta ("dá pra…?", "como funciona…?") não abrem spec nem plano: responda ou construa o protótipo. Pergunta sobre algo quebrado ("por que não disparou?") é bug.

**Interface, inclusive no caminho direto.** Antes de desenhar, planejar, revisar ou implementar, abra o guia de design do projeto e siga seus links. O protótipo aprovado define o resultado. Só a técnica pode mudar sem nova decisão. Aceite exige pares do mesmo estado lado a lado e movimento quadro a quadro. Interface grande, movimento complexo ou pedido explícito exige o Verificador de Fidelidade Visual de `orchestrating-execute` uma vez ao final. Ajuste simples fica com o coordenador.

**O caminho leve corta documento, nunca pergunta.** Decisão de produto (muda o que o usuário vê, o dado gravado ou o custo) é do usuário; decisão técnica você toma e avisa, mantendo os portões do projeto. Antes do caminho leve, conte as decisões de produto ocultas (dado existente, quem mais usa, erro). Nenhuma: faça. Poucas e independentes: pergunte todas numa mensagem com recomendação e siga direto. Muitas ou em cadeia: `spec-interview`. Capacidade nova com custo, limite ou falha próprios é sempre escopo aberto, mesmo em pedido de uma linha ("adiciona login").

**Na dúvida depois de contar, comece pelo mais leve e suba quando aparecer o motivo:** decisão extra, segundo dono, contrato consumido por outra tarefa ou dado irreversível. Diga que subiu e por quê. Tamanho do diff, número de arquivos e "é em produção" não são motivo.

- **Inflando se:** o documento é maior que a mudança; o usuário já fechou o pedido e você abre entrevista; o plano teria uma tarefa só.
- **Encolhendo se:** vai decidir sozinho o que o usuário vê; não sabe o que fica fora; mexe em dado irreversível sem portão; dois agentes vão trabalhar juntos.

Nada disso vale quando o usuário mandou usar ou pular uma skill, ou quando você é um subagente executando uma tarefa já delimitada.
