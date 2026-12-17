# Aceite, gate e correção pós-gate

Referência da skill `orchestrating-execute`. Leia antes de subir o gate e ao receber o veredito.

## Dois mecanismos de qualidade, e só um deles é o gate

**Aceite do coordenador** é contínuo, barato e sem orçamento. Todo `worker_done` passa por
você antes de contar como entregue: leia o diff, rode o `Pronto quando` com casos SEUS (nunca só
os do worker), confira a prova de neutralização. Não passou no rigor: devolva ao mesmo worker, no
mesmo terminal, com o que falta, quantas vezes precisar. Aceitou: confira a task e feche o
terminal na hora (*O que fazer a cada `worker_done`*, acima). Isso é coordenar, não é gate.
Medido em 20/09/2026: uma tarefa complexa aceita na terceira devolução custou duas devoluções ao
mesmo worker e nenhuma rodada de revisor.

**Se a revisão inclui interface aprovada**, entregue ao leitor o guia de design, o original e os
pares do candidato. Ele abre os dois lados e registra IDs, medidas e janelas conferidas. Falta de
cobertura ou divergência sem aval bloqueia. O relatório do executor sozinho não prova fidelidade. A leitura técnica não substitui a sessão independente prevista em `references/fidelidade-visual.md`. Aguarde essa etapa antes da entrega.

**Aceite não herda o alcance declarado pelo teste.** Confira quais peças ele simula e
se alguma delas é justamente a fronteira sob risco. Etapas assíncronas executadas juntas
podem esconder uma corrida; iniciar do zero pode esconder defeito ao retornar com estado
preservado. Execute a primeira prova integrada prevista no plano com essas peças reais.
Registre candidato, cenário, resultado e limite: teste lógico aprovado e validação visual
pendente são estados diferentes. Sem a prova exigida para aquela etapa, a entrega é
parcial, não aceita; prova atribuída a uma etapa posterior permanece pendente nela.

**Gate** é uma cartada: um revisor em outro modelo, **uma vez**, sobre o candidato
integrado, imediatamente antes do passo irreversível que ele guarda (migration em produção,
deploy, publicação). Devolve PASSA ou BLOQUEIA, com a lista de achados provados. Decidido pelo
usuário em 12/09/2026 e reafirmado em 22/09/2026.

**Sempre em terminal visível do Orca (regra do usuário, 09/12/2026):** todo gate (único ou fatiado
em leitores paralelos) roda via orquestração do Orca em terminais visíveis — **nunca** em processos
de shell ocultos (`claude -p`, `codex exec` etc.) fora do Orca. Não invente modo/flags extras de
"estritamente leitura" no CLI (como `--permission-mode plan` ou `--disallowedTools`) como pretexto
para fugir do Orca: instruir no brief que o revisor atua apenas em leitura é suficiente (e o
coordenador mantém a conferência da árvore antes/depois).

    ondas -> aceite por tarefa -> gate (uma vez) -> PASSA:    suíte + lab/homologação -> deploy (produção só se pedido)
                                                 -> BLOQUEIA: triagem engenheiro-chefe -> correções com teste -> aceite -> suíte + lab/homologação -> verdes: deploy (produção só se pedido)
                                                                                                                                                     -> falhou: correção -> suíte + lab/homologação

Peça a cada leitor um identificador estável no início de cada achado (`B1`, `B2` para bloqueios
e `R1`, `R2` para ressalvas), seguido de espaço e descrição. O leitor declara o total de cada
classe, incluindo as ressalvas. Preserve o parecer original junto às evidências do ciclo.

- **PASSA:** rode o passo do coordenador.
- **BLOQUEIA:** primeiro a triagem (abaixo). Cada achado que ela confirma como bloqueio vira
  correção com dono e com o teste que fica vermelho ao neutralizar; você aceita cada correção com
  casos seus e confere o conjunto corrigido como indicado abaixo. Avance com suíte por nome,
  prova ponta a ponta do plano e demais verificações previstas aprovadas. **O gate não roda de novo, e você não precisa de um PASSA dele para
  seguir.** Corrigir o que o gate listou nunca reabre o gate, e o revisor não é chamado para
  conferir a própria lista.
- **Teste falhou é correção, não revisão.** Suíte ou E2E reprovando depois das correções volta
  para correção, em `systematic-debugging` (causa raiz, um conserto), e de novo para suíte e E2E;
  nunca para o gate. Três consertos falhados no mesmo teste viram questão de arquitetura, como
  aquela skill já manda.

**Triagem de engenheiro-chefe: você confirma cada achado no código e classifica antes de despachar.** O revisor leu o candidato isolado; você é o engenheiro-chefe e tem o plano, as decisões do usuário e os riscos já aceitos. Uma linha por achado no documento do ciclo:

| Achado | Prova | Veredito | Dono |
| --- | --- | --- | --- |
| A B1 | teste de troca, falha ao reabrir | bloqueio real | T2 |

Prefixe o ID com o leitor, mesmo quando só há um. Use a tabela existente por gate.
Na prova, indique como reproduziu ou refutou. Duas ocorrências da mesma causa preservam os dois
IDs e podem referenciar uma só prova. O total bruto inclui todos os relatos, antes de agrupar.

Classifique cada achado em um destes vereditos (validados por `triagem.py`):
1. **`bloqueio real` (corrigir agora):** regressão introduzida pelo PR, falha em teste/laboratório/homologação, risco grave de dado/privacidade/segurança ou contrato quebrado do plano.
2. **`real, não bloqueia` (backlog / adiar):** defeito pré-existente fora do escopo sem sintoma ativo em produção ou variação/paráfrase sintética de borda inventada pelo revisor — vira residual visível ao usuário, sem travar a entrega.
3. **`escalar ao usuário` (antes de agir):** correção que exige reescrita arquitetural não prevista ou expansão de escopo. Nunca amplie a arquitetura silenciosamente para agradar o parecer.
4. **`refutado`:** derrubado com a mesma evidência que o gate teve de dar (descartar achado real sem prova continua proibido).

Achado que contradiz decisão do usuário registrada no plano não é bloqueio, é a decisão; vai ao usuário só se trouxer fato novo.

**Antes de distribuir correções**, confira a tabela contra os pareceres. Use o total anunciado
por cada leitor (bloqueios mais ressalvas). Se recebeu texto sem IDs, identifique cada ocorrência
numa cópia fiel e confira os totais com o original, inclusive ressalvas em prosa. Exemplo com
dois leitores e a pasta desta skill em `SKILL_DIR`:

```bash
python3 "$SKILL_DIR/scripts/triagem.py" conferir ciclo.md --parecer A 3 a.txt --parecer B 2 b.txt
```

Falha, arquivo truncado ou divergência de IDs exige conciliação antes do despacho. O comando
confere presença e formato. Julgue a evidência de cada decisão e registre na mesma célula a
contraprova na versão final. Repita a conferência para fechar a lista. Se houver mais de um
gate, passe só a seção correspondente, com a tabela e o cabeçalho. Escape `|` internos com barra
invertida. Nunca use a própria tabela como fonte dos IDs originais.

**Gate extra fora do plano é PROIBIDO — única exceção: mudança grande de escopo autorizada antes.**
Só existe gate extra ou segunda rodada em **exceção**: quando o coordenador julgar que o escopo mudou muito fora do que o plano previa (tarefa nova, escopo novo, mudança de arquitetura que não nasceu de achado do gate), explicar claramente o motivo e o delta ao usuário e receber **autorização explícita antes** de rodar; autorizada, a rodada cobre só o delta.
**Correção de achado nunca é mudança de escopo**, mesmo quando cria módulo, muda contrato ou passa
por arquivo que o gate não leu: foi o gate que a pediu, e quem a prova é o teste e o E2E. Esse era
o furo da regra anterior, que aceitava "módulo novo" ou "contrato alterado" como motivo: a
correção estrutural que esta skill exige (um ponto de estrangulamento) quase sempre cria um ou
outro. Relatado pelo usuário em 27/09/2026: 8 rodadas extras de gate, e o tempo delas, pelo laço
gate → correção → gate.

**Armadilha do laço autoalimentado (medido em 17/12/2026):** um ciclo cujo plano previa **um único
gate** fatiado em três leitores rodou **seis rodadas extras de revisão adversarial** (R2 a R7)
atrás de um carimbo `APROVA` que o plano proibia exigir, e as reprovações dessas rodadas extras
dispararam o freio técnico e consultas extras de advisor — mesmo com dezenas de milhares de testes,
validação ponta a ponta em laboratório e ambiente de homologação já verdes. Cada nova rodada
adversarial fabricava novas variações de borda sem convergir.

- **Nunca** interprete instrução inicial genérica ("faça revisão adversarial", "quando o candidato
  for aprovado sem regressões, abra o PR") nem frase do parecer do revisor ("recomendo repetir o
  gate antes do PR") como aval para uma 2ª rodada de gate.
- **Nunca** rode gate que não esteja literalmente listado no plano. Após a única rodada prevista,
  o trabalho volta 100% para corrigir os achados reais com testes e focar nos testes verdes em
  suíte, laboratório e homologação — fechando pelo aceite do coordenador.

Quantos gates: **um por plano**, antes do primeiro passo irreversível, sobre tudo que foi
integrado até ali. Um segundo só quando existe um segundo passo irreversível com superfície
própria (uma publicação de frontend separada do deploy de backend, por exemplo), ou numa produção
em etapas que o plano decidiu, um por produção. Nunca um por onda: quem guarda a onda é o aceite do coordenador. Plano de escala parcial ou mínima não tem
gate; aceite mais suíte.

### Entregas grandes: gate único fatiado em leitores paralelos com livro de cobertura 100%

Quando a entrega integrada passa de **~50 arquivos ou atravessa múltiplas superfícies**, um único
leitor dilui atenção e deixa arquivos críticos só de passagem. Continue rodando **1 único gate**
(cartada única), mas **fatiado em leitores paralelos por superfície** — por exemplo:
**Banco/Schema · Servidor/Workers · Interface · Provas/Scripts**.

1. **Livro de cobertura obrigatório por leitor:** cada leitor devolve, antes dos achados, uma tabela
   `arquivo | modo de leitura (integral / diff / execução) | status` cobrindo toda a sua fatia.
2. **Conferência mecânica de 100% pelo coordenador:** ao receber os relatórios, cruze a união dos
   livros contra `git diff --name-only <base>..HEAD` — arquivo do diff fora do livro conta como
   **não auditado** e precisa ser coberto antes de avançar.
3. **Adequação do modelo do gate:** nunca use modelo leve ou inadequado para auditar mega-diffs ou
   superfícies críticas; o gate roda no modelo forte da linha `Gate / Advisor` no maior esforço
   aceito pelo CLI.

### Aceite da correção e revisão de PR

Se o reparo altera um efeito externo, uma regra compartilhada ou comportamento fora da prova
inicial, indique a mudança na revisão independente de PR já prevista. Confira se o parecer cobre
essa versão e esse efeito. Limite do serviço, revisão antiga ou ausente deixam a parte sem prova
pendente. Verifique-a diretamente e cumpra o portão do projeto. Sem PR, use o aceite independente
previsto no projeto. Isso não cria outra rodada adversarial.

Quando o ciclo passa por revisão de PR (humana ou automatizada) e nascem correções que alteram
**lógica de produção ou contrato**, proíba corrigir em subagentes isolados e mergear direto. Antes
do merge, exija obrigatoriamente:

1. **Conferência cruzada de funções e rotinas irmãs:** confira se a mesma invariante ou falha
   existe em caminhos paralelos do mesmo módulo ou domínio.
2. **Re-execução do teste integrado real de costura** (produtor ↔ consumidor reais, sem mock
   espelhado e com estado não-virgem) sobre o conjunto integrado pós-correção.

Sem essas duas verificações sobre a árvore integrada final, a correção de PR não entra em merge.

Medido em 20 e 21/09/2026, três planos no mesmo repositório: quatro ondas com um gate por onda
rodaram **cinco** gates (um deles repetido "sobre o delta") e nove tarefas de correção; doze
tarefas com três gates planejados rodaram dois deles, uma vez cada, e o terceiro nem rodou
porque a tarefa que ele guardava foi cancelada; seis tarefas com **um gate, uma rodada** acharam
quatro críticos, corrigiram com teste, e publicaram na mesma noite. Nos dois últimos, ninguém
chamou o revisor de novo depois da correção, e nada disso voltou como defeito. Antes disso,
12/09 (três gates, nove rodadas) e 14/09 (sete rodadas, quem parou foi o usuário). O gate acha
muito na primeira rodada e cada vez menos nas seguintes; o que não converge é o laço, não a
revisão.

Nunca rode o passo irreversível "enquanto o gate roda". O ganho é minutos; a perda é migration
aplicada em produção sem `git revert`, ou deploy que republica módulo compartilhado de uma branch
atrasada. Revisão que volta com achados **não autoriza você a corrigir por conta própria**:
sintetize, decida quem é o dono da correção, e despache. Decisão de negócio vai ao usuário, com
resumo e recomendação.

O que protege o passo irreversível nesse desenho é a forma da correção: estrutural, num ponto de
estrangulamento, com o teste que trava o defeito. Remendo por call site sem teste era o que fazia
o gate ser chamado de novo. Como despachar essa correção: seção seguinte.

## Como despachar a correção pós-gate

Uma linha por lição. O caso que pagou cada uma, com a medição, está em
`references/correcao-pos-gate.md`; leia antes de escrever o primeiro brief de correção.

- **Confirme a base antes da primeira edição.** A coordenação coloca no brief o identificador
  completo do candidato integrado já revisado e distribui as alterações de contrato comuns.
  Em cópia Git, a coordenação confere a árvore e roda nela
  `python3 "$SKILL_DIR/scripts/triagem.py" base "$SHA"` com esse identificador fixo. O agente
  confirma a versão recebida antes de editar. Em cópia sem Git, compare o conteúdo ao manifesto
  da mesma versão. Divergiu, suspenda esse despacho e corrija a base sem apagar trabalho alheio.
- **Resposta, estado ou erro compartilhado.** Localize também quem interpreta o mesmo resultado,
  inclusive nas trilhas antigas. Na prova do achado, indique o efeito em cada caminho e exercite
  os afetados na versão integrada, incluindo o caso permitido e a recuperação. Em 12/2026,
  três de quatro cópias partiram da versão errada. Uma falha temporária foi corrigida em dois
  caminhos e continuou a encerrar o trabalho em um terceiro.
- **Mesma família de achado em arquivos diferentes:** proíba o remendo por call site e exija um
  ponto de estrangulamento. Sintoma: você escreve "e este caminho também precisa propagar X" pela
  terceira vez.
- **Contraexemplos no brief são piso, não teto:** o worker entrega a vizinhança adversarial dele
  e os testes dela, e a sua verificação usa casos que não são os dele.
- **O revisor acusou o INSTRUMENTO** (o teste não consegue observar a classe do defeito): a onda
  seguinte é arreio, do coordenador, não correção. Arreio executa o artefato de produção e é
  provado por neutralização antes de ser usado.
- **Teste negativo sem controle positivo não prova nada.**
- **Contrato "exatamente um de A ou B" com todo teste passando A e B:** a cardinalidade não está
  testada.
- **Mudou enum, campo de contrato ou estado:** o entregável inclui o inventário dos consumidores
  por `grep`, com decisão por consumidor; rótulo novo não muda comportamento.
- **Requisito de FORMA marcado bloqueante** (avaliar uma vez, persistir antes de enviar) vem com
  o teste que fica vermelho quando ele é desfeito.
- **Toda afirmação sua no documento do ciclo sobre entrega alheia** carrega o comando que a
  provou; sem ele é `[SUPOSTO:]`.
- **Freio técnico ou reprovação repetida:** consulte o advisor no mesmo modelo/esforço do gate
  e prove a recuperação offline antes de outro candidato. Contagem sozinha não vira pergunta
  ao usuário para insistir nem decisão de aceitar residuais.
