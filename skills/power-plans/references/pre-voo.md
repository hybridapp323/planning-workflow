# Pré-voo do plano

Referência da skill `power-plans` (passo 7). Leia quando o plano estiver escrito, antes de mostrá-lo
ao usuário ou a um revisor externo.

## Por que existe

A revisão externa é o passo mais caro do planejamento, e ela vinha sendo gasta também em defeito
barato. Medido em 11/2026, em 57 revisões externas de plano de dois projetos: mediana de 7 a 8
bloqueadores por revisão, sem queda ao longo de três meses em que esta skill dobrou de tamanho. Em
dez casos a regra já estava escrita aqui e o defeito da mesma classe voltou. Regra em prosa depende
de o autor lembrar; checagem roda sozinha.

O pré-voo tem duas peças, e elas pegam coisas diferentes. Medido em 11/2026 sobre 4 planos, na
versão exata em que foram mandados à revisão externa (34 bloqueadores registrados; versões
reconstruídas do transcript da sessão, porque o plano só era commitado depois da revisão):

- O **lint** achou 7 erros, e nenhum estava entre os 34. Ele pega formato e âncora (tarefa sem
  `Cobre`, caminho citado que não existe), não o que o revisor aponta.
- O **verificador de contexto limpo**, com o brief abaixo, uma rodada, modelo intermediário e sem
  acesso ao banco, apontou 13 dos 34 (38%) e mais 5 em parte. Trouxe perto de 15 achados por plano;
  os que não coincidem com a revisão não foram triados. Custo medido: cerca de 280 mil tokens e 10
  minutos por plano.

O que o verificador pegou: contrato que cita tipo ou função que não existe, chamador ou emissor fora
da matriz, ordem errada entre commit, migração e publicação, prova que passa sem o conserto, nulo em
filtro. O que passou por ele: semântica de falha e de repetição (timeout, segundo efeito),
autorização entre recursos, decisão de tela, colisão de ambiente entre tarefas paralelas.

Não pule o verificador por o lint ter passado limpo. E o pré-voo não substitui a revisão externa:
nesta medição ele tira perto de quatro em cada dez bloqueadores, não a maioria.

Nenhuma das duas peças julga o desenho: isso é do revisor externo e do usuário.

## 1. `plan-lint.py`: o que é mecânico

```bash
python3 <pasta desta skill>/scripts/plan-lint.py <plano.md> --spec <spec.md>
```

Roda da raiz do projeto (fora de um repositório git, a raiz é a pasta atual ou `--root`). Lê o
frontmatter de `.claude/plan-profile.md` (se existir) e executa automaticamente o validador próprio
do projeto. Confere, entre outras coisas: **checkout atrás da branch remota (`checkout-atrasado`, acusando inclusive `.claude/plan-profile.md` ausente localmente)**; requisito da spec que nenhuma tarefa cita; caminho de
arquivo que não existe; `arquivo:linha` além do fim do arquivo; `[SUPOSTO:]` sustentando uma tarefa
sem "PARE"; tarefa sem `Pronto quando` ou sem `Cobre`; célula vazia em tabela obrigatória; arquivo
com dois donos; tarefa, arquivo `NOVO` ou portão do grafo criando ou aprovando protótipo na execução (`prototipo-no-plano`); esquema YAML e enums canônicos do `## Registro do ciclo`; script citado nos passos
do coordenador que não existe. Com `--retired termo1,termo2` conta o que uma correção aposentou e
devia ter sumido do plano; com `--check-dirty` cruza `git status` do checkout contra a matriz de
ownership; `--allow-behind` dispensa a trava de base atrasada só em auditoria histórica deliberada.

- **Erro se conserta, não se explica.** Se o lint errou (formato que ele não conhece), o conserto
  é no lint, no mesmo trabalho, pela seção *Documentação viva* do `SKILL.md`.
- Aviso se lê. "Seção não encontrada" quer dizer que o plano cortou uma seção do esqueleto: confira
  que o corte foi dito.
- Escala mínima com arquivo de plano para aqui. Plano mínimo no chat não tem pré-voo.

## 2. Verificador de contexto limpo: o que precisa de olhos novos

Um agente que **não escreveu o plano** e não viu a conversa. Subagente do harness, em modelo
intermediário: o trabalho é ler e rodar comando, não desenhar. Escala parcial e completa.

O brief, para copiar:

```
Você é o verificador de um plano de implementação. Não escreveu o plano e não vai melhorá-lo: vai
conferir fatos. Somente leitura: não edite arquivo, não rode git que altere estado, consulta ao
banco só de leitura. Plano: <caminho>. Spec: <caminho>. Acesso ao dado: <como consultar, sem
credencial colada>.

1. LINHAS CITADAS E CONTEÚDO LITERAL REUTILIZADO. Para cada `[LIDO: arquivo:linha]` e cada célula
   `arquivo:linha` do traçado (§3.1): abra o trecho e diga se ele afirma o que o plano diz que
   afirma. Leia também a função auxiliar de que o trecho depende, os testes vizinhos e o **conteúdo
   literal** de todo tópico, template, índice/restrição (`ON CONFLICT`/unicidade) ou rotina
   compartilhada que o plano promete reutilizar ou alterar (nunca aceite o nome como prova).
2. AFIRMAÇÕES DE CARGA (§0.1). Rode de novo a consulta do falsificador de cada linha e compare a
   contagem. Depois tente UM falsificador que o autor não tentou (o caminho de exceção, o bypass,
   os casos da mesma forma que ficaram fora da amostra).
3. QUEM MAIS LÊ E QUEM MAIS EMITE. Para cada função, campo, tabela, evento, texto ou arquivo que
   o plano muda ou remove: procure leitores e emissores no código, nos testes e nos dados
   (template, configuração, seed). Liste os que não estão na matriz de ownership nem no traçado.
   Chave ou opção que desliga uma exigência conta como remoção: procure todo ponto que exige e
   todo texto que manda exigir (instrução de modelo, template, mensagem), em todos os caminhos,
   partindo do comportamento e não do nome da chave. Quando o plano afirmar que um auxiliar interno
   já respeita uma chave/exceção por tenant e "dispensa repasse no contexto compartilhado", faça
   `grep` de **todos os chamadores de produção** desse auxiliar (não só dos testes unitários que
   injetam a chave à mão): qualquer chamador de produção que omita o parâmetro quebra a exceção.
4. ORDEM, FECHO TRANSITIVO E COMPATIBILIDADE. Compare os passos do coordenador com o script ou
   roteiro real de publicação e de migração do projeto: o que o plano publica cobre o fecho
   transitivo completo de tudo que importa módulos compartilhados alterados? Algum passo liga um
   comportamento antes de o código dele existir, depende de algo que só nasce num passo posterior,
   ou quebra compatibilidade entre cliente novo/antigo e servidor antigo/novo durante o rollout?
   Se chaves/rotinas já estiverem ligadas em produção, verifique a janela entre aplicar o banco e
   publicar consumidores novos (banco novo gerando trabalho que código antigo descarta ou corrompe).
   Confira também se arquivos alterados quebram assinaturas, hashes ou testes de frescor de outros
   módulos/geradores do repositório.
5. CONTRATOS, ESCRITA, CONCORRÊNCIA E ORÇAMENTO. Leia cada regra dos contratos congelados contra as
   outras e contra os requisitos da spec: contradição, regra inexecutável, contrato mais restrito
   ou mais frouxo que o requisito, caso que o contrato não cobre. Para toda operação que grava,
   verifique as 4 respostas obrigatórias (autorização por dono/recurso, chave de repetição,
   resposta perdida após confirmação, concorrência simultânea) e se existem outros escritores
   (funções auxiliares, gatilhos, jobs) gravando na mesma entidade. Para toda função ou leitor
   substituído (`CREATE OR REPLACE`, novo leitor enxuto), confira se o contrato lista literalmente
   todas as guardas preservadas da versão anterior (papel, acesso/paywall, isolamento, locks e
   códigos de erro); para toda chave de cache reaproveitada, confira o tempo real de persistência
   em disco e o critério de frescor na sessão atual. Para efeito externo (API de
   terceiro, cobrança, agenda, envio), verifique se reserva/lock e versão esperada (CAS contra
   mudança entre leitura e ação) acontecem **antes** da chamada externa e se há reconciliação em
   timeout — não só na gravação final. Para qualquer chamada paga/cota nova, verifique se entra no
   mesmo teto/orçamento prometido e se isenções não drenam o saldo comum. Leia a frase de cada
   requisito ao lado da frase do contrato que o implementa e liste toda condição que só o contrato tem.
6. MATRIZ "O QUE RODA COM A CHAVE DESLIGADA". Quando o plano usa feature flag ou chave de ativação,
   verifique todas as superfícies (cliente, admin, workers, crons, webhooks, textos/UI): o
   comportamento padrão é fechado (fail-closed) e cada consumidor decide por resposta positiva, sem
   vazar efeito, consulta ou texto novo enquanto a chave estiver desligada? Siga também o caminho
   antigo com falha e recuperação. Procure exceções omitidas mesmo com o lint verde. Ele confere
   só o marcador, a referência na spec e o campo de falha. Confira se a resposta do usuário cobre
   o público e o resultado, inclusive quando a proteção temporária vira encerramento definitivo.
   Em 12/2026, a regra de uma opção nova interrompia trabalho de quem não a usava.
7. PROVAS, SONDAS, ROLLBACKS E NOMES REAIS EM VERIFICADORES/CRONS. Confira validade de provas,
   sondas e rollbacks, e valide 100% dos nomes reais de tabelas, colunas e funções citados em
   scripts verificadores, consultas e crons planejados contra o snapshot real do schema (não só no
   código de produção). Para toda consulta de acompanhamento ou script de replay que filtra por
   texto ou chave em coluna de auditoria/telemetria, confira no escritor real (ou com uma leitura de
   amostra) **em qual coluna** o evento é gravado (ex.: coluna de resultados vs coluna de chamadas)
   e **em qual formato serializado** (ex.: string JSON vs objeto), provando contagem não-zero no
   formato real antes de congelar. Para toda nova expressão de guarda de fila ou rotina agendada,
   valide o predicado literal contra registros históricos e estados reais do banco (não só contra um
   fixture limpo): omitir filtro de status ou tipo faz a guarda casar linhas antigas e ficar sempre
   verdadeira. Confira se cada fronteira produtor ↔ consumidor tem teste
   integrado real de costura sem mock espelhado e com estado não-virgem, se algum comando de prova
   pode passar verde pulando casos obrigatórios (sem credencial/rede/assertiva estrita) e se todas
   as variantes reais de produção (ex.: tipos de evento/canal) estão cobertas nas sondas.
8. CENÁRIOS DE VÁRIOS PASSOS. Para cada cenário de aceitação com mais de uma interação: percorra
   o código de hoje passo a passo e escreva em que estado o sistema está em cada passo. Aponte o
   passo em que a regra da tarefa não é alcançada (o gatilho sai num estado e a regra trata em
   outro), o termo que classifica a entrada e não tem definição na spec, e o cenário sem as
   entradas literais.
9. INTERFACE COM PROTÓTIPO APROVADO (quando o plano entrega tela). Confira primeiro que **nenhuma
   tarefa, arquivo `NOVO` ou portão do grafo cria ou aguarda aprovação de protótipo durante a
   execução** (protótipo pendente é bloqueante: volta para `spec-interview`). Depois confira se
   existe passo antes da onda 1 para capturar todos os estados do protótipo já aprovado (fechado,
   expandido, folhas, erro, carregamento), se cada tarefa de tela explicita as transições/animações
   e a interação de primeiro toque no `Pronto quando`, e se o passo "comparação de tela" exige
   comparação lado a lado + vídeo quadro a quadro das animações antes de integrar ou publicar.
10. DECISÕES DE PRODUTO. Aponte como bloqueante toda escolha ainda aberta na spec ou no plano, inclusive as reabertas pela revisão ou adiadas para a execução.

Antes da tabela de achados, entregue a cobertura obrigatória das classes críticas (uma linha por
item, mesmo quando não há achado — item sem linha conta como não conferido):
- contratos de escrita, concorrência, idempotência, múltiplos escritores, guardas preservadas em
  funções substituídas, frescor/persistência de chaves de cache reaproveitadas, pré-lock/versão
  (CAS) em efeitos externos e inclusão de chamadas pagas novas no teto de orçamento;
- conteúdo literal de rotinas, tópicos, templates e índices/restrições reutilizados ou alterados;
- matriz "o que roda com a chave desligada" por superfície (ou "não há chave");
- ordem de deploy/migração, janela banco novo × código antigo com chaves já ligadas, fecho
  transitivo de módulos compartilhados, assinaturas/hashes vigiados e compatibilidade no rollout;
- validade de provas (sem skip silencioso), sondas (todas as variantes), rollbacks, predicados
  literais de guardas de fila contra registros históricos e conferência 100% de nomes de schema em
  verificadores/crons;
- por requisito da spec no seu alcance: frase do requisito, frase do contrato/tarefa e condições que
  só a segunda tem ("nenhuma" vale);
- por cenário de aceitação de vários passos: estado em cada passo e se a regra é alcançada;
- se há interface com protótipo aprovado: zero tarefa/portão criando ou aprovando protótipo na
  execução, capturas pré-onda 1, transições/primeiro toque e vídeo quadro a quadro.

Depois responda em tabela, do mais grave ao menos grave, só o confirmado com evidência. **Reporte
TODOS os achados confirmados de severidade alta/bloqueante, SEM TRUNCAR** (jamais corte um
bloqueante para caber em limite; notas de baixa severidade podem ser resumidas no fim):
severidade (alta/bloqueante | média | baixa) | achado | evidência (arquivo:linha ou saída do comando)
| classe (fato errado, consumidor esquecido, escrita/concorrência, chave desligada, ordem/fecho,
schema em verificador/cron, contradição, prova que não prova, contrato incompleto, cenário que não
chega na regra). Depois, "conferido e correto" (o que você abriu e estava certo) e "não conferível".
Sem opinião sobre o desenho.
```

**Plano com mais de uma trilha: um verificador por trilha**, em paralelo, cada um com o brief
acima mais a linha *"confira só a trilha <X>; leia o resto para contexto"*. Sem teto de corte para
achados de severidade alta/bloqueante em nenhum verificador. Medido em 11/2026: num plano de cinco
trilhas e 51 tarefas, o pré-voo devolveu 51 achados e a revisão externa mais 7, e os dois
requisitos que depois custaram correção em cadeia passaram sem nenhum. Os itens 3, 5 e 8 acima
pegam os dois; num plano desse tamanho, só chegam a cada requisito se cada trilha tiver o seu
leitor.

**A linha de cobertura e a ausência de teto em bloqueantes existem porque truncar esconde o que
vazaria para a revisão externa.** Medido em 11/2026, uma rodada de cada, sobre o mesmo plano já
escrito e sem dizer ao verificador o que procurar: com corte em 15 achados e sem cobertura, o
aperto de um requisito pelo contrato não apareceu em lugar nenhum; com cobertura obrigatória, o
aperto apareceu na linha daquele requisito, e o cenário de vários passos que não chegava na regra
apareceu com o estado de cada passo. Remover o corte em bloqueantes garante que achados críticos de
contrato, chave desligada, fecho transitivo e nomes de schema em verificadores/crons nunca sejam
descartados no meio da fila.

## 2.5 Conferência direta no ambiente/banco vivo (quando o verificador não tem acesso)

Se os subagentes de pré-voo rodarem em sandbox sem rede ou sem acesso ao banco, tudo que exige
estado vivo cai em *"não conferível"* — e vaza direto para a revisão externa (medido em 03/12/2026:
quatro verificadores sem acesso ao banco deixaram passar migrações recentes de produção, permissões
padrão abertas em tabelas novas e contagens reais de borda). Antes de fechar o pré-voo, o próprio
coordenador roda uma checagem curta somente leitura no banco/ambiente vivo cobrindo:

1. **Últimas migrações aplicadas e definição vigente em produção** de toda função, view ou gatilho
   que o plano altera ou estende (evita sobrescrever otimização recém-publicada ou colidir número).
2. **Privilégios padrão do schema** (ex.: `pg_default_acl`) e chaves compostas existentes sempre
   que o plano criar tabela/função nova.
3. **Contagens e amostras reais de borda** que sustentam afirmações de carga ou decisões de produto
   (ex.: origem real por registro vs estado atual do pai, filas sem dono, contas multi-tenant).
4. **Resolução de todo item em *"não conferível"*** do verificador que dependia de leitura do banco.

## 3. Depois do pré-voo

- **Confira cada achado antes de aceitar**, como faria com um revisor externo, e corrija no lugar:
  a correção substitui o texto contradito, nunca é anexada embaixo dele.
- Rode o `plan-lint.py` de novo depois das correções.
- Anote no `## Registro do ciclo` do plano: `prevoo_lint_erros` (da primeira rodada) e
  `prevoo_verificador_achados` (os confirmados).
- Só então siga para o passo 8: revisão externa ou commit e push.

O que o pré-voo **não** pega, e continua sendo da revisão externa na escala completa: desenho
errado, decisão de produto que faltou, risco de segurança que exige modelar um ataque, interação
entre peças que ainda não existem.
