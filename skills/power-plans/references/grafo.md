# O grafo (Fase 2)

Referência da skill `power-plans`. Leia ao cortar as ondas: trilhas, caminho crítico, estimativa e ondas em worktrees.

## Fase 2 — o grafo

**Ondas são trilhas, não camadas.** Uma onda é uma sequência de tarefas ligadas por dependência, e termina exatamente onde o coordenador precisa agir. Descubra o que este projeto proíbe delegar (ver *Regras do projeto*, abaixo): tipicamente git, migration, deploy e publicação. Esses passos viram passos do coordenador, e são eles que definem onde a onda quebra. Não é escolha estética. Aceitar e commitar a entrega de uma tarefa não quebra onda: isso acontece por tarefa, dentro dela.

Corte nesta ordem:

1. **Separe as trilhas.** Trilha é um grupo de tarefas que dependem umas das outras (irmãs do mesmo
   pai ficam juntas) e que se liga aos outros grupos por poucas arestas, cada uma resolvível por
   contrato ou ponto de integração (abaixo). Não use "componente conexo do grafo": uma única aresta
   cruzada junta tudo num grupo só, e o paralelo some de novo. Conte as arestas cruzadas e escreva o
   número no §2.1.
2. **Cada trilha com 3+ tarefas vira uma onda paralela com coordenador secundário somente offline**
   (seção abaixo), sempre que for seguro. É o padrão para trilhas maiores, não a exceção. Trilha de
   uma ou duas tarefas não justifica coordenador próprio: entra na onda de quem a consome ou na do
   principal.
3. **Dentro da onda, despache por dependência.** Uma tarefa sobe assim que as dependências dela
   foram aceitas, sem esperar as vizinhas da mesma profundidade.

O erro que isto evita: cortar o grafo por profundidade (o que só depende de C0 é a onda 1, o que
depende da onda 1 é a onda 2). Assim toda onda depende da anterior por construção, a regra de ondas
paralelas nunca dispara, e cada camada espera a tarefa mais lenta dela. Medido em 2026-10-23: um
plano de 18 tarefas saiu em três camadas por profundidade; por dentro havia três grupos (servidor,
compartilhar, telas) ligados por quatro arestas cruzadas, o do servidor sem depender de nenhum
outro, e nenhum ganhou coordenador próprio. Quem notou foi o usuário. O exemplo do template também
desenhava camadas, e o plano copiou o formato.

Escreva três coisas, sempre:

1. **O grafo**, em ASCII, com as dependências visíveis.
2. **O que roda junto**, por onda.
3. **O que NÃO roda junto, com a razão de cada par.** Sem a razão escrita, alguém vai "otimizar" isso depois e reintroduzir a colisão.

Marque o **caminho crítico**. É o que diz se vale acrescentar worker ou se você só vai acrescentar espera.

**Estimativa: em tokens, nunca em dias.** "Dois dias", "uma semana" medem trabalho humano em
série; aqui quem implementa é modelo em paralelo, e o que levaria dias costuma sair no mesmo dia.
A estimativa serve apenas para dar ao usuário uma noção da dimensão do plano (não vira teto de
parada de tokens na execução) e deve sempre ser informada ao usuário ao entregar o plano pronto ou
revisado. O plano dá três números, como ordem de grandeza: **tokens totais** (dimensão), **tokens de saída**
(código **e** testes que os workers escrevem — em escala completa, testes e neutralizações costumam
dobrar a saída frente ao código de produção) e **tempo de relógio ativo**, composto por quatro
parcelas:

1. **Geração efetiva no caminho crítico:** `tokens de saída do caminho crítico ÷ vazão efetiva`
   (**referência: ~10–15 tok/s efetivos**, não os ~60 tok/s de streaming bruto). Um worker com
   raciocínio alto alterna pensamento invisível, leitura de código, edição, execução de testes,
   correção e neutralização; como referência prática por tarefa no caminho crítico, ~15–25 min por
   tarefa Média e ~30–60 min por tarefa Complexa.
2. **Overhead serial do coordenador:** revisão independente de diff, contraprovas, integração
   entre trilhas e commits (~5–10 min por tarefa aceita).
3. **Esperas fixas de validação e ambiente:** suítes completas, carga, build, deploy, teste pago e
   aceite do usuário.
4. **Reserva de pós-gate (escala completa):** em planos com muitas tarefas paralelas (8+), prever
   explicitamente 1 rodada de gate + 1 onda de correção estrutural + revalidação completa
   (tipicamente +1 h a +1 h 45 min).

Tarefas fora do caminho crítico entram no custo e não no relógio. Nunca divida o total de entrada
pela vazão: quase todo o total é releitura de contexto, que não custa esse tempo, e a conta sai
dezenas de vezes maior. Diga qual parcela domina; quando são as esperas, mais worker não adianta.
Ao medir no fecho, separe sempre **tempo ativo** de **pausas humanas ociosas** entre turnos.
Vale também na conversa: quando o usuário pergunta o prazo, a resposta sai desta conta, não de
horas por onda somadas.

- *Medido em 2026-10-23:* a resposta em conversa somou horas por camada e deu 2 a 3 dias para um
  plano cuja própria conta dava menos de um dia.
- *Medido em 2026-11-22:* num plano completo de 15 tarefas paralelas (banco, API, serviço em
  segundo plano e interface, ~78 mil linhas de código, testes e documentação), a estimativa antiga
  a 60 tok/s previu `26–42 min` de geração serial (`260–420k` tokens de saída) e `~2 h a 3 h 40 min`
  totais incluindo publicação. Na execução real (descontada uma pausa humana ociosa de `7 h 10 min`,
  sem a etapa de publicação), o **tempo ativo real foi `~5 h 00 min`** (`171 min` em C0 + tarefas
  em paralelo + aceites do coordenador, `32 min` de validações integradas em paralelo e `95 min` no
  bloco pós-gate: `18 min` gate + `59 min` onda de correção + `18 min` revalidação). A fórmula a
  60 tok/s subestimou a geração em ~4×–6× por ignorar raciocínio/loops de teste, dobrou para menos
  a saída de testes e não orçou overhead do coordenador nem pós-gate.

**Sem número fixo de workers.** Tarefas que tocam arquivos diferentes e não dependem uma da
outra rodam todas ao mesmo tempo, na mesma trilha ou em trilhas paralelas; um teto como "3 por vez"
só acrescenta espera. O único
freio legítimo é a cota do dia nos modelos, e aí distribua entre provedores e comece pelo caminho
crítico. Durante a onda, cada worker roda só os próprios testes; a suíte inteira roda no aceite.
Medido em 24/09/2026: o plano saiu com teto de 3 workers que ninguém pediu, e o usuário mandou tirar.

**Ordene por dependência de COMPORTAMENTO, não por custo.** A tentação é pôr primeiro o que é
barato e reversível, tipicamente configuração, e deixar o código para depois. Isso inverte a
ordem real: configuração que liga um comportamento cujo código ainda não existe deixa o
sistema num estado que ninguém desenhou, meio novo e meio velho, **em produção**. A regra
geral: primeiro o que é aditivo e inerte (schema, código com default igual ao de hoje), depois
o que entrega, e por último a chave que LIGA. Esse último passo é o cutover, e ele deve ser
reversível numa linha.

**Corolário que economiza uma rodada inteira:** se, ao escrever um passo de validação, você
já sabe apontar um item dele que vai falhar por causa de outra tarefa ainda não feita, a
ordem está errada. Não escreva "este item vai falhar aqui, é esperado" — isso é um gate que
não guarda nada. Reordene.

### Ondas paralelas em worktrees separadas: um coordenador por onda

Dentro de uma onda os workers dividem a árvore, e a ownership resolve. Duas ondas independentes na
mesma árvore, não: cada uma tem aceite, suíte e commit próprios, a suíte de uma roda com o código
pela metade da outra (a mesma classe de *Medir nas dependências do checkout compartilhado*, em
`orchestrating-execute`), e o commit de uma estagia trabalho da outra. Sempre que o grafo tem duas
ou mais trilhas e é seguro, cada trilha ganha worktree, branch e coordenador secundário próprios; o
coordenador principal toca uma delas na árvore atual. **Seguro** quer dizer: contratos congelados
em C0, arquivos disjuntos ou com o trecho de cada onda nomeado, e todo recurso único (ambiente,
migração, dado) com o principal pela tabela de papéis. Quando não é seguro, o §2.1 diz em uma linha
"Ondas paralelas: não, porque …"; sem essa linha o plano não está pronto. Escala parcial não usa
isto. Projeto que só aceita branch ou worktree a pedido: o plano traz as ondas paralelas mesmo
assim, e a pergunta vai junto com a entrega do plano; nunca corte em silêncio.

**Dependência cruzada não junta trilhas.** Quando uma tarefa de uma trilha consome a entrega de
outra, tente nesta ordem: (a) congele em C0 o que a consumidora precisa (tipo, assinatura,
fixture) e ela segue sem esperar o código; (b) marque um ponto de integração: o principal integra a
tarefa produtora e a trilha consumidora faz rebase antes de despachar a consumidora; (c) só se
nenhuma serve, mova a consumidora para a trilha produtora. Fundir duas trilhas inteiras por causa
de uma aresta devolve o plano às camadas.

O plano escreve quatro coisas:

1. **A tabela de papéis.** Só o principal integra na branch principal, edita contratos congelados,
   roda costura real entre trilhas, publica (homologação, laboratório ou produção), abre PR, aplica
   migração e escreve em dado: com dois coordenadores publicando no mesmo recurso único, o teste de
   um roda com o código do outro. O coordenador de onda atua **somente offline** na worktree dela:
   despacha e aceita os workers da trilha, roda a suíte local, commita no próprio branch e resolve
   os conflitos com a branch principal.
2. **Os arquivos que duas ondas tocam**, com o trecho de cada uma. Mesmo trecho nas duas é colisão:
   junte, serialize ou parta, como dentro de uma onda.
3. **A ordem de integração**, que é também a ordem dos rebases.
4. **O que a worktree nova precisa**, no passo que a cria. Ela nasce sem o que o git ignora
   (arquivo de segredos, dependências instaladas), e ferramenta que reescreve a pasta de
   dependências pede instalação isolada por worktree.

A entrega da onda é o branch local, não um PR. **Preveja PR ou integração intermediária de uma
onda SOMENTE quando aquela onda for 100% inerte e sem código provisório descartável** (ex.:
extração pura, schema estritamente aditivo sem consumidor ativo ou refatoração neutra). Quando a
onda precisa de código provisório, botão desligado ou estado parcial para sobreviver sozinha,
mantenha entrega única protegida por **gate único fatiado em leitores paralelos por superfície com
livro de cobertura 100%** (`orchestrating-execute/references/gate.md`). Procedimento e porquê das
worktrees: `orchestrating-execute/references/ondas-em-worktrees.md`.
