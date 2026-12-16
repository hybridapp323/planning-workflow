# Revisão externa read-only

Uma segunda opinião, de outro agente ou outro modelo, sobre a spec e o plano **antes** de executar. Ela não altera nada: produz um relatório com veredito (passa / bloqueia) e a lista de problemas.

Vale quando a feature é grande, quando toca dado de produção, ou quando o usuário pede. Ela é uma das duas opções da pergunta que encerra o plano (a outra é commit e push); não imponha, não a agende como tarefa do plano, e não fixe qual agente ou modelo faz o papel. O usuário decide se ela acontece e nomeia o modelo; se ele já nomeou no pedido, rode sem perguntar de novo.

## O que entregar ao revisor

Inclua o caminho absoluto de cada material. Se houver interface aprovada, entregue também o
original exercitável, o mapa e o guia visual do projeto. Peça que o revisor abra o original,
cite variantes e medidas verificadas e bloqueie regiões, gestos ou controles sem dono e prova.

1. A spec.
2. O plano.
3. O snapshot de evidência da fase 0 (é o que evita o revisor gastar o turno inteiro redescobrindo o schema).

4. **As suas afirmações de carga, nomeadas uma a uma**, com o pedido explícito de tentar
   derrubar cada uma. São as afirmações que, se falsas, derrubam uma decisão estrutural do
   plano, e quase sempre têm forma de invariante ("isso continua garantido", "não existe
   caminho que faça X"). Sem esta lista o revisor distribui atenção por igual, e a atenção
   por igual é o que deixa passar o furo caro. Cada afirmação chega com a consulta do
   falsificador já rodada e a contagem dela (§0.1 do plano); o que você pede é o que essa
   consulta não viu. Medido em 2026-09-12: os quatro bloqueadores estavam embaixo de perguntas
   que o próprio briefing fazia. O autor sabia onde estava a dúvida e mandou a dúvida, não a
   contagem.
5. **O que você NÃO conseguiu verificar, e por quê.** Diga também o que o revisor não vai
   ter: sem acesso ao banco ele marca como hipótese o que você mede numa query. Resolver essas
   hipóteses depois é seu, não dele.

Mais o mandato, abaixo, e o caminho onde ele deve escrever o relatório, **fora do repositório**.

Ordene as perguntas por importância e termine sempre com esta, que rende mais que as
específicas: *"o que está faltando aqui que eu não teria como notar, porque fui eu que
escrevi?"* Peça também que ele diga o que conferiu e achou **correto**: sem isso você não
sabe distinguir "verificado e são" de "não olhou".

## O mandato read-only

Escreva no briefing, com estas palavras:

- Não editar nenhum arquivo do repositório.
- Não rodar comando de git.
- Não aplicar migration, não deployar função, não rodar SQL de escrita.
- Consulta ao banco: apenas leitura.
- Pode escrever exatamente um arquivo: o relatório, no caminho indicado, fora do repositório.

Diga também **quais caminhos de acesso ao banco existem** (MCP, CLI, credenciais e onde elas estão), sem colar valor de credencial. Um revisor que não sabe que pode consultar o banco vai devolver hipótese onde você queria evidência.

## Formato do relatório

Peça exatamente isto:

```
Veredito: PASSA | BLOQUEIA
Bloqueadores  — impedem executar como está, com arquivo:linha ou query que prova,
                e o custo da correção: documental | decisão do usuário | redesenho
Regressões prováveis — POR TAREFA: o que pode quebrar em produção para o usuário final ou
                para quem opera o sistema, com o consumidor/emissor esquecido e a prova
Riscos        — não impedem, mas custam se ignorados
Sugestões     — melhorias opcionais
Verificado e correto — o que conferiu e achou certo
Hipóteses     — o que não conseguiu verificar e por quê
```

Exija prova em cada bloqueador. Bloqueador sem `arquivo:linha` nem resultado de query é opinião.

Exija também o custo. Um caminho de arquivo errado e uma decisão de produto em aberto cumprem a
mesma barra de "impede executar como está" e custam coisas muito diferentes; sem a etiqueta,
"BLOQUEIA" lê como "está tudo errado". Medido em 2026-09-12: quatro bloqueadores, três
documentais e uma decisão do usuário, zero redesenho. O esqueleto estava são; a camada de fatos
sobre dado existente e convenção do repositório, não.

**A seção "Regressões prováveis, por tarefa" não é enfeite.** Pedida pelo usuário em
2026-09-04 ("peça pra ele buscar possíveis regressões também"), ela produziu os três
bloqueadores mais caros daquela revisão, que a lista de afirmações de carga não teria
puxado: um consumidor que lia a última linha de uma tabela por tempo (a linha que o plano
ia parar de gravar), um checklist que duplicava as regexes que o plano corrigia só na
transição, e uma união de regexes que transformaria aviso em transferência executada. Peça
também o critério do dono do produto quando ele o der ("a ideia central é evoluir a
arquitetura e facilitar a manutenção"): o revisor julga cada tarefa por ele, não só por
"funciona".

## Verificar que ele foi mesmo read-only

Antes de despachar, guarde o pré-estado:

```bash
git rev-parse HEAD > /tmp/pre-head.txt
git status --short > /tmp/pre-state.txt
```

Depois que o relatório chegar:

```bash
git rev-parse HEAD                     # tem que ser idêntico
git status --short | diff - /tmp/pre-state.txt   # tem que ser vazio
```

Se algo divergir, diga isso ao usuário com o diff, sem suavizar.

**Verifique de novo ao terminar de aplicar o relatório.** Uma checagem feita no instante do `worker_done` não cobre o que o agente escreveu depois dela. Se aparecer arquivo modificado que não é seu, reporte, não commite, e não atribua a si.

## Ao receber o relatório: não valide por deferência

Este é o passo que mais gera valor, e o mais fácil de pular.

1. **Verifique cada bloqueador você mesmo.** Abra o arquivo. Rode a query. Um revisor competente ainda erra de tamanho.
2. **Separe buraco real de decisão de negócio.** "O resolver descarta a segunda sessão do mesmo dia" é buraco: o código faz isso, está em `arquivo:linha`, e o plano ignorava. "Devemos suportar o terceiro idioma agora?" é decisão de negócio: não tem resposta técnica.
3. **Redimensione com dado.** Um bloqueador que protege zero usuário hoje não é bloqueador. Traga a contagem, decida com ela, e registre o número no documento para a próxima pessoa não reabrir a discussão.
4. **Leve as decisões de negócio ao usuário**, com resumo curto e recomendação explícita, numa rodada só. Não decida por ele, e não empurre a decisão para dentro do plano disfarçada de detalhe técnico. O que é técnico você decide sozinho, sem pedir aval.
5. **Aplique o que sobrou** na spec e no plano, e registre onde você discordou do revisor e por quê.
   **Correção substitui, nunca anexa:** quando o achado contradiz um `Pronto quando`, uma camada
   de prova, um contrato ou um passo do coordenador, reescreva aquele texto no lugar. Um bloco
   "correções da revisão" embaixo do critério antigo deixa as duas versões vivas, e o worker
   obedece a que ler primeiro. Ao terminar, procure no plano cada termo que a correção aposentou
   (o nome antigo da tabela, o comportamento removido) e conte zero. Medido em 08/11/2026: 11
   bloqueadores incorporados como anexo deixaram 6 critérios de pronto e 4 camadas de prova
   contradizendo a correção logo acima deles; quem achou foi o advisor, e custou uma segunda
   passada no plano inteiro.
6. **Conte por custo e registre no plano:** "N bloqueadores: n documentais, n decisão do usuário,
   n redesenho". É esse número, não o veredito, que diz se a spec e o plano estavam sãos.
7. **Commite e dê push, sem pedir aval.** Spec e plano juntos, caminhos explícitos, branch
   principal pela convenção de git do projeto, e repita a checagem read-only acima antes de
   estagiar. Depois do push, relate o que entrou e onde, e que outra rodada só roda se o usuário
   pedir: a revisão roda uma vez por pedido. Não despache a rodada 2 por conta própria, mesmo com veredito BLOQUEIA, e não
   escreva no plano um gate de revisão repetida que ele não pediu (regra e caso de 22/09/2026 em
   `SKILL.md`, seção *A revisão externa roda UMA vez*).
8. **Feche a triagem com uma linha por skill:** o que entra em qual arquivo, ou *"nada entra,
   porque X"*. Sem a linha, a lição fica no relatório e a próxima spec paga de novo. Medido: as
   lições de duas revisões de 2026-09-08 e 2026-09-09 ficaram só nos relatórios, sem decisão
   registrada de entrar ou não. O que entrar segue a seção *Documentação viva* do `SKILL.md`:
   melhorar antes de acrescentar, escrever no clone do plugin, rodar `scripts/check-skills.sh`,
   commitar só os caminhos alterados, dar push e sincronizar os harnesses.

## Custo

Uma revisão dessas consome um turno inteiro de um modelo caro e costuma levar dezenas de minutos. Para feature pequena, não paga. Diga isso ao usuário quando ele pedir uma revisão para algo que não precisa.
