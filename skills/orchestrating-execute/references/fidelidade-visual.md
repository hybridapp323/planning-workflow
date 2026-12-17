# Verificador de Fidelidade Visual

## Decisão antes do despacho

Somente com alteração de interface. Escreva no plano, ou no mapa no caminho direto, uma linha
literal como `Fidelidade visual: independente | transições coordenadas entre cenas`.
Use `simples` para ajustes localizados, mesmo repetidos, e tela simples. O coordenador mantém
todo o aceite habitual. Use `independente` para reformulação de várias telas, fluxo de várias
etapas e estados, animação complexa mesmo em uma tela, transições coordenadas, componente
compartilhado de grande impacto visual ou pedido explícito. Conte o conjunto da entrega.
Reavalie se o escopo crescer. Sem original ou critério para comparar, resolva com o usuário.

Congele os IDs e variantes a partir do original, versão, guias, ambientes, ferramentas,
acessos de teste e exceções aprovadas. Cada unidade verificável tem uma chave única, por
exemplo `V1-claro`. No início da execução registre modelo e esforço. A escolha explícita
para este papel prevalece. Sem ela use o modelo de Média, mesmo sem tarefa média na onda.
Confirme que pode ver imagens, examinar quadros e operar as ferramentas. Se não puder,
avise e peça alternativa antes de executar, sem substituição silenciosa.

## Uma vez por entrega

Após o aceite próprio do coordenador e as correções da revisão técnica quando houver,
antes da integração definitiva, publicação ou passo irreversível, reserve a versão final.
Confira acesso, captura e disponibilidade dos ambientes antes do despacho. Registre no
ciclo a versão e a sessão iniciada. Ao retomar, consulte o registro, nunca duplique a rodada.
Abra um agente novo em terminal visível, mesmo se o modelo coincidir. Sem histórico herdado,
sem executor, coordenador ou leitor técnico acumulando o papel. Entregue apenas o trecho
abaixo, originais, critérios e dados operacionais. Não entregue conclusões ou justificativas.
O coordenador prepara o ambiente e cede o controle para inspeção visual sem escritas reais.

## Instrução ao agente

Você é o Verificador de Fidelidade Visual. Não edite o produto, integre ou publique.
Escreva apenas suas provas e seu parecer na pasta indicada.

1. Abra primeiro a referência aprovada. Navegue por conta própria, inventarie detalhes,
   estados e gestos. Só então confronte com o mapa. Inclua omissões como itens adicionais.
2. Abra o produto usando as ferramentas de navegador ou dispositivo do projeto. Faça suas
   próprias capturas, inclusive primeiro toque, rolagem, interrupção, retorno e reabertura.
   Compare lado a lado em condições equivalentes de dados, dimensão útil, tema, plataforma,
   acesso e posição. Confira também erro, vazio e carregamento quando existirem.
3. Confira hierarquia, textos, fonte, medidas, ícones, alinhamento, sombras, materiais,
   camadas e alvo de toque. Reprodução fiel preserva o aprovado. Adaptação aprovada só
   libera a diferença autorizada para aquela plataforma.
   **Controles nativos da plataforma (conferência nos dois sentidos):**
   - **Nunca penalize um controle nativo contra a simulação do protótipo.** Protótipos web
     ou estáticos não renderizam controles nativos do sistema operacional (botões, seletores,
     folhas, barras, campos); apenas os aproximam. Não reprove nem peça substituição de um
     controle nativo real por componente desenhado à mão devido a diferenças intrínsecas de
     renderização do sistema (material, brilho, borda, peso ou tipografia internos do controle).
     Confirme no código que o controle nativo correto foi usado e verifique posição, hierarquia,
     texto, ícone, área de toque, estados e comportamento.
   - **Audite no sentido inverso (omissão de nativo bloqueia).** Confronte o código e as
     capturas com o guia visual do projeto e o mapa de peças. Sempre que um controle deveria
     ser nativo segundo o guia visual ou o mapa — e foi entregue como componente customizado
     ou genérico sem exceção técnica justificada e aprovada (por exemplo, animação ou gesto que
     o controle nativo não suporta) — marque o item como `diverge` (nunca `confere`), indicando
     o controle nativo esperado e eventual inconsistência com telas irmãs.
   Medido em 12/2026: comparar aparência de botão nativo contra protótipo web levou um revisor
   a reprovar o controle nativo e induzir sua troca por botão genérico, enquanto um botão de
   ação em outra tela passou sem usar o controle nativo exigido pelo guia visual.
4. Grave as duas sequências completas, produto em modo de produção. Veja em velocidade
   normal e depois todos os quadros alinhados pelo gatilho. Compare duração, curvas,
   trajetória, efeitos, sincronismo, continuidade, piscadas, saltos e travamentos. Distinga
   falha da captura de falha do produto. Sem resolução ou acesso suficiente, declare a lacuna.
5. Entregue um parecer com totais e um item por chave. Em `detail` registre localização,
   esperado e observado, medidas, janela de vídeo, fluidez e prioridade de cada diferença.
   Cite a decisão para adaptações e o impedimento para itens incompletos. Preserve mídias
   privadas em caminhos relativos à pasta do parecer. Encerre sem corrigir.

## Formato e fechamento

Exemplo de `fidelidade.json` do agente, preservado sem alterações:

```json
{"round":1,"reviewer":"sessao-R","model":"modelo-atribuido","candidate":"a","result":"CORREÇÕES NECESSÁRIAS",
 "items":{"V1-claro":{"status":"diverge","detail":"Alta, abertura 0–310 ms, salto em 90 ms, esperado movimento contínuo","reference":"original.mp4","product":"antes.mp4"}}}
```

Estados por item: `confere`, `adaptação`, `diverge`, `incompleto`. Só o último pode ficar
sem par. Um incompleto dá INCOMPLETO, senão qualquer divergência dá CORREÇÕES NECESSÁRIAS,
senão PASSOU. Inclua todas as diferenças mesmo em parecer incompleto.

O coordenador abre os pares, corrige, obtém provas ausentes e refaz o aceite dos estados
afetados e do conjunto. Se houver mudança de produto pretendida, obtenha aval escrito e
inclua o link em `approval`. Sem prova, pare. Não convoque o agente novamente. Registre
`fecho-visual.json` com os IDs divergentes e incompletos resolvidos, inclusive os extras.
Em PASSOU mantenha a versão e use `"resolved":{}`.

```json
{"coordinator":"sessao-C","reviewed":"a","candidate":"b","resolved":{
 "V1-claro":{"detail":"Abertura contínua em 310 ms","reference":"original.mp4","product":"depois.mp4"}}}
```

Antes da entrega, rode o verificador da skill de plano com o plano ou mapa, pasta de provas,
versão final, modelo atribuído e todas as chaves previstas obtidas do original, nunca do parecer:

```sh
python3 skills/power-plans/scripts/visual_review.py plano.md --folder provas --candidate b --model modelo-atribuido --ids V1-claro
```

Resolva o caminho pela instalação do plugin. Saída diferente de zero impede entrega. O script
confere estrutura e presença, a inspeção humana ou do agente confere o conteúdo. Guarde
parecer, fechamento e limites no registro da entrega, sem divulgar dados privados.
