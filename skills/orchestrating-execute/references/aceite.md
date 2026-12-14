# Laço de ondas e aceite de cada entrega

Referência da skill `orchestrating-execute`. Leia ao abrir uma onda e a cada entrega de worker. Contém a regra de tela: comparação lado a lado com a referência aprovada.

## O laço de ondas

**Espera longa é visível.** Ao armar uma espera que pode passar de 15 minutos, diga ao usuário em
uma linha o que você espera, de quem, e quando olha de novo. Enquanto espera, adiante o que não
depende dela: a próxima etapa que pode rodar em paralelo, um aceite pendente, o registro do
ciclo. Medido em 11/2026, em três execuções: o usuário cobrou o coordenador por estar parado; em
uma delas, 336 de 390 minutos de silêncio eram espera legítima de worker que ninguém via, e em
outra havia de fato uma etapa paralela que não tinha sido começada.

Para cada onda:

1. Suba **no mesmo momento** todos os workers da onda cujas dependências já foram aceitas, pelo
   caminho que dá posse do terminal (`wave.sh spawn`, que é `worker-start`). Onda serializada é
   onda desperdiçada, e terminal sem dono registrado é terminal que ninguém consegue fechar com prova.
2. Espere as conclusões. Trate `escalation` na hora: worker escalando está parado.
3. **A cada `worker_done`, feche o ciclo daquele worker sem esperar que o usuário peça:** leia o
   relatório, aceite com casos seus, confira a task, feche o terminal. A sequência exata está na
   seção seguinte. Logo depois do aceite, suba as tarefas que ele destravou; elas não esperam o
   resto da onda.
4. Rode os passos do coordenador daquela onda, você mesmo.
5. Verifique antes de abrir a próxima. Onda seguinte que começa em cima de passo do coordenador
   não confirmado propaga o erro para todos os workers de uma vez. E abra a próxima com a árvore
   limpa: todos os `worker_done` da onda aceitos, terminais fechados, e `wave.sh sweep`
   respondendo que não há terminal de task encerrada aberto.

Um `check --wait` que volta só com keepalive e sai não é falha: é ponto de checagem. Confirme que o worker está vivo e rearme a espera.

### O que fazer a cada `worker_done`: aceitar, conferir a task, fechar

O `worker_done` é o worker dizendo que terminou. O runtime marca a task `completed` (ou `failed`)
sozinho e preenche o `result` com o relatório dele; o que ele NÃO faz é o seu trabalho: aceitar
com casos seus e fechar o terminal. Isso é parte da coordenação, não favor que o usuário pede.
Relatado pelo usuário em 22/09/2026, nos três sistemas em que o plano roda: o coordenador só
fechava terminal quando mandavam, e a árvore do Orca acumulava os TUIs já entregues, cada um
segurando a RAM inteira do agente. Medido em 13/09/2026: dois workers entregues a ~900 MB cada,
e o aperto de memória matou uma tarefa de background do coordenador; em outra execução, 20+
terminais mortos na interface.

Para cada `worker_done`, nesta ordem, e nenhum passo pula o anterior:

1. **Leia o relatório, o diff e abra arquivos novos ou críticos.** `wave.sh report <task>` traz o
   corpo do `worker_done`, os arquivos e o diff; `dispatch-show` não traz o corpo. **Proibido
   aceitar entrega sem abrir e ler diretamente arquivos novos ou críticos** (especialmente scripts
   verificadores, migrações e arquivos de contrato) e **sem saída real executada em cópia limpa**
   (relato textual do worker sem comando provado não é evidência).
   **Antes de ler o conteúdo, confira o ESCOPO, que é mecânico:** a lista de arquivos alterados
   pelo worker contra a lista de arquivos do brief. Numa árvore compartilhada por vários workers,
   o `git status` mistura as entregas: tire um retrato dos arquivos modificados (caminho e hash)
   ao despachar, e na entrega compare. Arquivo fora da lista é devolução, ou restauração sua a
   partir do HEAD, mesmo que o conteúdo pareça certo. Isso inclui arquivo gerado (lockfile,
   cache, saída de build) que o worker regravou ao rodar ferramentas: restaure, e não commite.
   Medido em 25/09/2026: um worker de nível médio sobrescreveu um arquivo de outra área com a
   cópia de um arquivo irmão, e outro deixou um lockfile regravado; os dois apareceram por acaso,
   lendo diff. A comparação de listas os pega na entrega, em segundos.
   No diff dos testes, confira também os caminhos de arquivo que eles leem: caminho ignorado
   (`git check-ignore` responde) ou fora do repositório é devolução, porque só existe nesta árvore.
2. **Aceite com casos seus.** Rode o `Pronto quando` com casos que não são os do worker, em cópia
   limpa, e confira a prova de neutralização. Para cada passagem crítica, inclusive dentro de uma
   tarefa, fixe o resultado esperado pela spec ou pelo consumidor real. Varie uma condição que possa
   mudar esse resultado, como a ordem dos eventos, uma confirmação vazia ou a troca de identidade.
   Releia o efeito no destino. Se a simulação substitui justamente a decisão sob teste, ou se o
   produto se comporta de outro modo ao reconhecer o ambiente de teste, essa prova é parcial.
   Confira a versão, o caso e o limite na devolução existente. Em 12/2026, dez ocorrências
   amostradas tinham testes próximos. Nenhum exercitava a situação inteira e conferia o efeito.
   Três variações mínimas falharam antes da correção e passaram depois.
   Confira também estes controles:
   - **Teste negativo pareado com chamada positiva na mesma sessão viva, conferindo o código exato
     da camada sob teste.** Um erro 401 ou 400 retornado por camada anterior (sessão revogada,
     gateway ou validação de entrada) **nunca** prova guard ou regra de camada interna (403, 409,
     erro de política/gatilho): exija o código/motivo exato da camada sob teste, pareado com a
     chamada positiva que atravessa o mesmo caminho na mesma sessão viva (medido em 12/2026: três
     testes negativos passaram aceitando 401 de camada externa sem nunca atingir o guard interno).
   - **Script de validação (visual, funcional ou SQL) retorna `exit != 0` em qualquer falha
     obrigatória.** Proibido aceitar runner que grava `false` ou `"FAIL"` em JSON/log e encerra com
     código de saída `0` (medido em 12/2026: bateria visual gerou dezenas de capturas e saiu verde
     com código 0 enquanto gravava uma asserção obrigatória falsa no JSON).
   - **Na integração (antes do gate): rode o teste integrado real de costura** (produtor ↔
     consumidor reais sem mock espelhado, semeado com estado não-virgem como versão/epoch de
     configuração > 1 ou dados legados reais) para cada fronteira alterada pelo ciclo.
   - **Substituir uma camada existente de validação exige rodar os testes legados de regressão daquele
     módulo já no aceite.** Quando uma tarefa substitui ou envolve uma pilha antiga de guardas de
     segurança ou anti-fabricação, aceitar só pelos testes novos do módulo aprova regressões
     silenciosas em vetos antigos. Medido em 08/12/2026: trocar o validador de um handler passou
     244/244 testes novos enquanto quebrava 67 testes em 15 suítes legadas de segurança; compor
     com os vetos existentes em vez de substituí-los levou 814/814 a verde.
   Tarefa que mexe em detector de texto: seus casos saem de frases reais do histórico e da lista de
   variações do plano (negação, erro de digitação, outra flexão, acento colado no termo), não da
   frase do relatório. Foi assim que o aceite pegou dois dos defeitos dessa família em 25/09/2026.
   - **Não passou:** a correção é uma **task nova** (`T<n>b`), despachada **para o mesmo
     terminal** (`dispatch --task <nova> --to terminal:<handle>`): o contexto do worker vale mais
     que refazer do zero. A task original já está `completed` e o terminal continua vivo de
     propósito. **Não feche nem varra esse terminal enquanto a continuação estiver viva:** o
     `sweep` lista a task antiga como encerrada, e o `close` dela mataria a nova. Feche no aceite
     da ÚLTIMA task daquele terminal. Medido em 20/09/2026: uma tarefa complexa levou três tasks
     no mesmo terminal até o aceite, e o terminal só fechou depois da terceira.
   - **Passou:** siga.
3. **Confira a task no `task-list`:** ela já está `completed`, com o `result` do próprio worker
   (`provenance: worker_report`). Não a reescreva com `task-update`: isso apaga a proveniência.
   `task-update` é para o worker que morreu sem `worker_done` (`--status failed --result
   '{"reason":…}'`); cancelar também é `--status failed`, com o motivo no `result`, porque não
   existe status `cancelled`. O seu aceite fica registrado no documento do ciclo, com o comando
   que o provou.
4. **Feche o terminal, a aba e a entrada na árvore:** `wave.sh close <task>`. Ele escolhe o
   caminho pela posse (`worker-release` para terminal que o `worker-start` criou; `terminal close
   --tab` para terminal que você criou pelo `wave create`), mata o processo do agente e confere
   que o handle sumiu. Ele recusa task fora de status terminal, o terminal do coordenador e
   qualquer terminal sem prova de posse: a sessão do usuário nunca é fechada por engano. Sem
   `wave.sh` na máquina, o comando cru é o mesmo nos três sistemas e vale só para terminal que
   VOCÊ criou: `orca terminal close --terminal <handle> --tab --json` (`--tab` fecha a aba
   inteira; sem ele o pane fica vivo consumindo memória; o primeiro `ok:false` é retry, não
   falha).
5. **Confira na lista, não no recibo:** o handle não aparece mais em `orca terminal list --json`.
   Se o `close` disse que fechou e o handle ainda aparece, a aba ficou na árvore: `orca terminal
   close --terminal <handle> --tab --json`, e registre o caso em `references/orca-traps.md`. Se
   ele disse que o release ficou pendente e o terminal continua vivo, siga o recibo; não force.

Quando TODOS os `worker_done` da onda estiverem aceitos e nenhuma continuação estiver viva, rode
`wave.sh sweep`: ele fecha o que sobrou e tem de responder que não há terminal de task encerrada
aberto. Não o rode no meio de uma correção.

Duas exceções, e só estas:

- **Continuação viva no mesmo terminal** (passo 2, "não passou"): fecha no aceite da última.
- **Terminal de gate que vai receber o fix mais complexo da própria lista:** reaproveitar o
  contexto do revisor já pagou; vale a mesma regra da continuação.

Fora disso, terminal de task aceita que continua aberto é erro seu, não pendência do usuário.

### Entrega de front com protótipo aprovado: comparação lado a lado, sempre

Se a spec ou o plano cita um protótipo aprovado pelo usuário (artefato, Figma, HTML, pranchas),
**toda** tarefa que entrega tela só é aceita com a comparação lado a lado contra ele. Não é
opcional, não depende de o plano repetir a exigência e não se troca por "revisei os screenshots".

1. **Uma linha por estado de cada prancha que a tarefa toca:** a captura da implementação ao lado
   da prancha aprovada, no mesmo estado (inicial, selecionado, expandido/recolhido, carregando,
   vazio, erro, folhas secundárias, resultado; computador e celular). Interação, animação e
   **comportamento de primeiro toque** também entram: clique, arraste inicial de controles nativos,
   seleção, progresso, transição entre etapas e coreografia de envio/confirmação. Para tudo que se
   mexe, grave **vídeo contínuo em build de produção/release** (20 a 60 fps) atravessando todas as
   cenas e **todas as transições em sequência** — nunca aprove animação, gesto ou troca de cena só
   por print estático nem testando apenas cenas isoladas (testes isolados escondem flash de 1–2
   quadros na troca e erros de liberação de recursos ao desmontar uma cena). Extraia tiras de quadros
   de cada cena **e** tiras em alta taxa nas janelas de transição, e compare quadro a quadro lado a
   lado contra os quadros/vídeos do protótipo (tempos, curvas, tipografia, efeitos visuais, ausência
   de flash ou sobreposição).
2. **Confira composição, não só defeito:** layout e onde a tela vive (dentro do app ou fora),
   navegação e destaque do item atual, proporção e hierarquia dos botões/ações, imagens e exemplos
   que a prancha mostra, ordem e textos. Revisar captura procurando bug (plural, transbordo) não é
   comparar com o protótipo: os dois passam juntos e a tela sai diferente.
3. **Diferença é devolução.** Cada divergência vira correção (`T<n>b`) ou adaptação aceita pelo
   usuário por escrito, registrada no documento do ciclo com o motivo. Divergência que só você
   aceitou é desvio do protótipo, não adaptação.
4. **Guarde as comparações num arquivo por tarefa**, na pasta do plano (`comparacao-T<n>.md`:
   para cada estado, o caminho da captura, a prancha e a versão do protótipo, e a lista de
   divergências com o destino de cada uma), e mande ao usuário na entrega. Sem ele, a tarefa de
   front não está aceita.
5. **O arquivo é a trava da integração.** O passo que integra ou publica o front começa
   listando os arquivos de comparação das tarefas de tela; faltou um, o passo não roda. Uma
   aprovação do usuário sobre outra coisa (as artes, o backend, "pode integrar o seu trabalho")
   não substitui a comparação: diga que a tela ainda não foi comparada e faça antes de integrar.
   Regra em prosa já existia no plano quando o caso abaixo aconteceu; o que faltava era a trava.

O brief do worker de front leva o pacote completo de capturas de todos os estados do protótipo (não
só um resumo textual) — e, quando houver animações, desenhos ou mídia sincronizada, uma **decupagem
literal 1:1** extraída do código do protótipo (tempos, curvas, camadas, transições e batidas, com
proibição explícita de simplificar efeitos centrais) — mais esta exigência no `Pronto quando`; quem
roda e julga a comparação final é você, no aceite.

Medido em 09/11/2026: o plano mandava comparar com o protótipo, o aceite só revisou capturas
procurando defeito, e a área foi para produção fora do layout do app, com abas sem destaque,
itens de uma lista sem as imagens da prancha, opções de escolha sem o exemplo visual e um
progresso diferente do aprovado. O usuário reprovou a UI inteira, e o redesign custou um ciclo
novo.

Medido em 24/11/2026: num fluxo multi-etapas com protótipo interativo aprovado, despachar a tela
por resumo textual e validar a primeira entrega sem vídeo quadro a quadro das animações nem teste
de primeiro toque deixou passar cortes secos entre etapas, ausência da coreografia de envio e
confirmação, botões desproporcionais e um controle nativo que só exibia o feedback visual no
segundo toque (porque um wrapper de tela roubava o primeiro gesto). A segunda rodada com captura
integral do protótipo e vídeo a 20–30 fps de cada gesto/transição fechou a paridade de primeira.

Medido em 08/12/2026: numa experiência multi-cena com protótipo animado aprovado, aceitar a entrega
inicial sem decupagem literal 1:1 e sem comparação quadro a quadro em vídeo contínuo de produção
deixou passar simplificações visuais (efeitos de texto, contadores girando e gráficos reduzidos a
atalhos travados), dessincronia de efeitos sonoros/táteis, flash de 1–2 quadros da cena anterior na
troca de tela e travamento fatal ao liberar recursos durante o desmonte de uma cena. Na reconstrução
com decupagem literal 1:1 + gravação contínua a 60 fps em build de produção comparada quadro a
quadro contra as tiras do protótipo (por cena e nas transições), o travamento de desmonte e o flash
foram detectados e eliminados antes da publicação.
