# Escala: o detalhe e as medições

Referência da skill `power-plans`. Leia ao escolher a escala e ao escrever um plano mínimo. A tabela que vale é a do `SKILL.md`; aqui estão o plano mínimo, a regra de família e as medições que sustentam o critério.

## Primeira decisão: o portão de escala

Antes de qualquer coisa, decida quanto aparato essa feature merece. Um plano de 15 tarefas para uma mudança de duas telas é imposto, não rigor.

**O critério é o RISCO da mudança, não a superfície que ela toca.** Publicar uma função ou um
serviço reversível se desfaz republicando a versão anterior; isso sozinho não sobe o nível. O que
sobe — e **sempre** exige escala completa — é mudança estrutural, segurança, permissão, dinheiro,
isolamento entre clientes, escrita em dado ou migração irreversível, ou paralelismo entre vários
agentes. **Nunca rebaixe risco estrutural, de segurança, dinheiro, isolamento ou dado irreversível
para `parcial` para economizar.**

| Escala | Quando | O que fazer |
| --- | --- | --- |
| **Direta** | Mudança delimitada, um dono: você lista os arquivos e a prova antes de começar, e ela se desfaz com revert | Não é plano. Faça (3–5 linhas no chat, se ajudar). |
| **Mínima** | Ajuste único **reversível** (um defeito ou uma família, um dono, nenhum contrato novo entre tarefas, sem risco estrutural, segurança, dinheiro, isolamento ou dado irreversível; deploy reversível só se já houver portão próprio) | Plano mínimo (abaixo) e implemente. Sem ondas, sem gate, sem revisão externa. |
| **Parcial** | Trabalho multi-tarefa **reversível** (dois ou mais donos **ou** contrato entre tarefas), **sem** mudança estrutural, risco de segurança, dinheiro, isolamento entre clientes ou dado irreversível | Níveis, ownership de arquivo e `Pronto quando` por tarefa. Sem ondas nem gate. |
| **Completa** | Mudança estrutural, segurança, permissão, dinheiro, isolamento entre clientes, migração ou escrita em dado irreversível (sempre completa), **ou** trabalho paralelo de vários agentes em arquivos disjuntos | Fases 2 a 8 do `SKILL.md`, com gate único antes do passo irreversível. |

Diga ao usuário qual dos três você escolheu, e por quê, antes de escrever o plano. Se ele discordar, ele corrige agora e não depois de vinte minutos de documento.

Medido em 60 dias de um projeto que publica a mesma função várias vezes por dia: o critério antigo
("toca função publicada ou deploy → aparato completo") mandou ondas e gate para consertos de um
arquivo, e a documentação de ciclo somou 227 mil linhas contra 92 mil de código de produção;
um único ciclo produziu 13,8 mil linhas em 127 arquivos para 45 requisitos, e outro já tinha 10,6
mil linhas de documento contra 2,4 mil de código antes de executar.

### O plano mínimo: sai a cerimônia, fica a prova

Escala mínima não é "sem prova". O plano cabe numa tela e tem, cada um com `arquivo:linha` ou
consulta:

1. **Causa**, com a evidência que a mostra (não o sintoma do relatório).
2. **Arquivos** que mudam.
3. **Quem mais lê ou emite isto:** uma linha com os outros consumidores e emissores do que muda.
   Uma mudança de um arquivo num módulo compartilhado alcança todos os chamadores dele.
4. **Teste que falha com o fix neutralizado.**
5. **Camada de prova** (ver *Critério de pronto*): a mais barata que exercita o consumidor real.
6. **Publicação e rollback:** o comando e a versão para onde se volta.

Se para escrever o item 3 você precisar de mais de um dono ou de um contrato novo, a escala não era
mínima: suba.

### Um plano por tema; ondas paralelas para as trilhas

Quando a entrada traz vários itens ou achados, separe apenas o que **não tem relação com o tema**
(outro serviço independente, ou um defeito alheio descoberto durante a investigação): esse item
ganha ciclo próprio para não travar nem poluir a iniciativa atual.

Quando todas as frentes pertencem ao **mesmo tema ou iniciativa** — mesmo que somem mais de dez
requisitos ou se organizem em trilhas paralelas (cliente, tempo real, servidor, banco) — o padrão é
**um único plano dividido em ondas paralelas**, com coordenador principal e um coordenador
secundário por trilha em worktree própria, nunca vários arquivos de plano para o mesmo assunto.

Para que um plano grande de múltiplas trilhas não dilua a revisão, quem escala por trilha é a
**verificação**, não o número de documentos: a conferência do construtor e o pré-voo despacham **um
verificador de contexto limpo por trilha** (medição em `references/pre-voo.md`), e em planos acima
de ~1.000 linhas ou 12+ tarefas recomenda-se também **dividir a revisão externa por trilha em
paralelo** quando necessário — mantendo um único plano, um único grafo, uma única matriz de
ownership e uma cadência clara de integração e entrega. Mudanças que precisam ser atômicas ficam na mesma onda ou ligadas pela chave final em ordem explícita. Medido em 11/2026:
aplicar "um plano por subfamília" dentro de uma mesma iniciativa temática levava o agente a propor
três planos separados para o mesmo pacote, multiplicando cerimônia sem ganho real sobre ondas
paralelas num plano só.

### Recortar não é adiar

Recorte decide **quantos documentos** de plano existem. Não decide **quando** o planejamento
acontece: de uma spec fechada, todos os planos são escritos no mesmo ciclo, antes de qualquer
execução, e cada requisito dela tem tarefa em algum deles. O `plan-lint.py --spec` acusa
requisito sem tarefa; "roteiro" ou "esboço" de uma parte não conta como tarefa.

Quatro coisas parecem motivo para adiar e não são:

- **"O usuário escolheu entregar em fatias."** Fatia é ordem de entrega. Dentro de um plano ela é
  uma sequência de ondas, cada uma com a chave que a liga em produção. Decisão de entrega nunca é
  autorização para planejar só a primeira.
- **"Plano parado envelhece."** Verdade, e o remédio é revalidar as âncoras antes de executar a
  onda (`orchestrating-execute`), não deixar de escrever. Tarefa com linha deslocada se conserta
  em minutos; tarefa que não existe é desenhada por quem executa, sem a entrevista, sem a
  conferência e sem o usuário.
- **"São requisitos demais para um plano."** Isso pede a pergunta do parágrafo acima, com o custo
  à mostra, e um verificador por trilha no pré-voo. Não pede decidir sozinho.

- **"A revisão externa mandou redesenhar esta parte."** Bloqueador de redesenho pede o redesenho
  agora, não um recorte que tira a parte do plano e a deixa como "design em aberto". Feche o
  desenho no mesmo ciclo (investigue o que o revisor mostrou que faltava, reescreva a spec e as
  tarefas) e só então entregue. Se o conjunto ficar grande demais para um plano, são dois planos,
  os dois fechados.

**Dois planos do mesmo pedido são uma execução só.** Cada um declara, na tabela de papéis, o
coordenador principal (o mesmo nos dois) e o seu coordenador secundário; diz o que roda em
paralelo com o outro plano e o único ponto em que espera por ele; e, quando a entrega ao usuário
final é uma (um passo irreversível para os dois), diz em qual dos planos moram esse passo, o gate
dele e a verificação depois.

**Fatiar a entrega só vale quando cada fatia chega a alguém.** Antes de recomendar entrega em
fatias (na entrevista ou no plano), responda: quem usa a fatia 1 enquanto a 2 não existe? Se tudo
fica atrás de uma chave desligada até o aceite final, ninguém, e fatiar só obriga a escrever o
comportamento provisório da fatia incompleta (o botão que ainda não faz, o caminho que cai no
fluxo antigo), que depois é jogado fora. Nesse caso o plano é um só, a entrega é uma só, e a
ordem vem do grafo: trilhas em paralelo, com coordenador principal e secundários, e só espera o
que depende de verdade.

Medido em 11/2026: spec fechada de 23 requisitos, com entrega em três fatias decidida pelo usuário
na entrevista. O autor do plano anunciou o plano detalhado só da primeira fatia e um roteiro curto
das outras duas, sem perguntar, citando a regra dos dez requisitos e o risco de âncora velha. O
usuário recusou na hora: plano adiado é plano que o executor escreve. Na mesma conversa a
entrega em fatias também caiu: tinha sido recomendação do agente na entrevista, e a feature inteira
ficava atrás de uma chave desligada até a validação.

Medido de novo em 11/2026: a revisão externa devolveu doze bloqueadores, cinco deles de redesenho
na mesma família. O autor recortou em dois, entregou o plano da primeira parte e deixou a segunda
como spec aberta. O usuário recusou ("ia me entregar faltando pedaço") e pediu os dois planos
fechados, em paralelo, com coordenador principal e secundários, e uma entrega só no fim.
