<!--
title: Frontend
description: Planta 2D com edição de móveis, problemas e "falta medir"
published: true
date: 2026-11-18T00:00:00.000Z
tags: frontend
editor: markdown
dateCreated: 2026-11-18T00:00:00.000Z
-->

# Frontend

> Página técnica. Para aprender a usar a tela, veja o [Manual do usuário](/uso/manual).

**React + Vite + TypeScript**, **Tailwind CSS v4**, **TanStack Query**; tipos gerados do
OpenAPI da API (`openapi-typescript` + `openapi-fetch`), então a tela nunca diverge da API.

## Rodar

```bash
make banco                # Postgres + migrações
make api                  # http://localhost:8010
cd frontend && npm install   # só na primeira vez
make frontend             # http://localhost:5173
```

Mudou alguma rota ou esquema da API? `make frontend-tipos` regera `openapi.json` e
`esquema.d.ts`.

## O que já faz

- **Projetos:** lista, cria (código, casa/apartamento, pé-direito) e abre (`#/p/<código>`).
- **Unidade:** mm, cm ou m (salva no banco, em `/preferencias`); a API é sempre mm.
- **Planta 2D (SVG):** paredes, vãos, giro das portas, janelas, cômodos com área,
  móveis (seta = frente; tracejado = elevado), instalações (T, S, L, AF, AQ, ES, R, G),
  marcas de problema e escala. A geometria vem pronta da API (`.../geometria`): a tela
  não recalcula nada.
- **Móveis:** clicar seleciona; **arrastar move** (de 1 em 1 cm); girar 90°; encostar numa
  parede; editar largura/profundidade/altura/elevação; remover; adicionar do catálogo no
  centro do cômodo.
- **Medidas:** ao editar, a tela **sempre pergunta a origem** ("Medi", "Quero assim",
  "Chute") e mostra um selo colorido em cada valor.
- **Problemas** (com "novo" nos que a última edição criou) e **falta medir** (enquanto
  houver chute, os desenhos saem PRELIMINAR).
- **Versão:** toda edição vai com a versão que a tela tem; se outra aba gravou antes, a
  tela recarrega e avisa.
- **Rascunho:** toda edição da tela (cores, móveis, planta) entra num rascunho: dá para
  testar à vontade. No topo aparece "N mudanças não salvas" com **Salvar** (ou **Ctrl+S**:
  cada mudança vira uma versão e o JSON em `projetos/` é atualizado) e **Descartar** (volta
  para o que estava salvo; pede confirmação). O rascunho fica no banco: recarregar a página
  não perde nada.
- **Desfazer / refazer:** botões no topo, ou **Ctrl+Z** e **Ctrl+Shift+Z** (ou Ctrl+Y), fora
  de campos de texto. No rascunho voltam **um passo de cada vez** (a cor anterior, a posição
  anterior; arrastar e soltar conta como um passo). Depois de salvo, voltam as versões.
  **Histórico** abre a lista de versões (as não salvas aparecem marcadas) com "voltar para
  esta" (pede confirmação; só sem rascunho). Nada salvo é apagado: voltar vira uma versão nova.
- **Clique sem arrastar:** o móvel só começa a andar depois de 4 px; clicar para selecionar
  não move nada.

## Coluna lateral

No topo da coluna da direita fica o título (**Painel de edição**, ou **Editar planta** no
editor) e o botão **☰**, que fecha a coluna (sobra uma faixa com o ☰ para reabrir; fica
lembrado no navegador). Em "Móveis e cores" a coluna tem **abas**: **Móvel** (o móvel selecionado e
adicionar do catálogo; clicar num móvel na planta abre esta aba), **Cores**, **Pisos**,
**Imagens**, **Estruturas** (ver abaixo) e, por último, **Problemas** (com a contagem, e o que falta medir). A **largura é ajustável**: arraste a faixa
cinza da borda esquerda (ou use ← → com ela em foco; clique duplo volta ao padrão); fica
lembrada neste navegador. Em "Editar planta" a coluna mostra o editor, sem abas.

O quadradinho de cor abre um **seletor dentro da página** (degradê, matiz, R/G/B e as cores
já usadas no cômodo), à esquerda do botão para não sair da tela.

Cada cor mudada entra no **rascunho** (~0,6 s depois de parar de mexer): **Desfazer** / Ctrl+Z
volta a cor anterior, passo a passo; **Salvar** no topo grava. **Marque várias linhas**
(caixinhas) e uma cor só pinta todas (barra "N marcados"; mudar uma linha marcada também
pinta as outras). Em cada móvel, **▸ detalhes** abre as partes com cor própria (abre sozinho ao selecionar o
móvel e fecha quando outro é selecionado; dá para abrir os de outros na mão): portas,
gavetas, puxadores, travesseiros, roupa de cama, colchão, pés...); sem cor, a parte fica com a
do móvel. No 3D as partes pintam ao vivo em modelos gerados a partir desta versão (peça um
rascunho em "Imagens" se o modelo for antigo). Clicar no **nome de um móvel** no painel, ou **no móvel no 3D**, seleciona o
móvel: em Cores a linha dele fica marcada; nas outras abas abre Móvel.

## Móvel do zero e planejado

Na aba **Móvel**, em "Adicionar móvel", **Criar do zero** pede nome, largura, profundidade e
altura (e de onde vêm as medidas: "Medi", "Quero assim" ou "Chute") e põe uma caixa com essas
medidas no centro do cômodo (tipo `sob_medida`), já selecionada.

Guarda-roupa, armário, cômoda, criado-mudo, estante, rack, sapateira, penteadeira e o móvel
sob medida podem ser **montados por dentro**: o botão começa com uma sugestão para o tipo e
abre o editor:

- **vista de frente** em escala (gavetas em amarelo, nichos, cabideiros; **ver portas** mostra
  as folhas tracejadas por cima);
- **portas**: sem portas, de abrir (uma ou duas folhas por vão; **com porta** liga/desliga em
  cada vão) ou de correr (no móvel todo);
- **vãos** da esquerda para a direita (de quem olha de frente): largura (vazio = divide o que
  sobra), tirar, **+ vão**;
- **espaços** de cada vão, de baixo para cima: gaveta, nicho/prateleira ou cabideiro, altura
  (vazio = automático), ↑↓ para trocar de lugar, ✕ para tirar, **+ gaveta / + nicho /
  + cabideiro** põe em cima;
- resumo: peças de chapa, chapas necessárias e ferragens; **Desmontar** volta a ser uma caixa.

O que não cabe (vãos mais largos que o móvel, gavetas que não entram) é recusado com a
mensagem do cálculo. Tudo entra no rascunho (Desfazer volta cada passo). No 3D aparecem as
portas, as frentes de gaveta com puxador e, nos vãos sem porta, os nichos e as prateleiras.
Pia, cuba, torneira, fogão e geladeira chegam com a cozinha e o banheiro.

### Editar em detalhe

No painel do móvel, **Editar em detalhe** abre uma janela com **só aquele móvel** em 3D, no
centro e de frente, girável (arraste o fundo; roda para zoom). Três **alças amarelas** puxam a
**largura** (lateral), a **profundidade** (frente) e a **altura** (topo): enquanto puxa, uma
caixa amarela mostra o tamanho novo e as medidas mudam ao vivo, de 1 em 1 cm, com o lado
oposto parado. Ao soltar, a medida entra como "Quero assim" (como nas bordas da planta).
**Desfazer**/**Refazer** ficam na própria janela (e Ctrl+Z também vale); **Esc** fecha.

**Partes do planejado.** No móvel montado por dentro, clique numa gaveta, nicho, cabideiro ou
prateleira (a prateleira escolhe o espaço logo abaixo dela): o espaço fica amarelo e o painel
passa a editar **o espaço** (tipo, altura, subir/descer, tirar) e **o vão** dele (largura, com
porta). As alças viram a **altura do espaço** e a **largura do vão**: puxar é como mover a
prateleira ou a divisória, e o vizinho do outro lado cede o espaço (se tiver medida fixa, ela
diminui; se for automática, divide o que sobra). **Esconder as portas** tira as folhas e os
puxadores delas para ver o de dentro. "← Móvel inteiro" (ou clicar no fundo) volta às alças do
móvel.

**Porta e janela.** No editor de planta, o painel da porta/janela também tem **Editar em
detalhe**: abre o trecho da parede com o vão (a porta vista do lado para onde abre; a janela,
por dentro). As alças puxam **um lado** (largura, com o outro lado parado), **o outro lado**
(distância do início e largura), **a altura** e, na janela, **o peitoril** (com o topo parado).
Tudo de 1 em 1 cm, como "Quero assim".

### Bancada / mesa planejada

No catálogo, **Bancada / mesa planejada**: mesa reta (só pernas ou com gaveteiro), mesa em L
com gaveteiro e bancada de cozinha reta ou em L. A forma (reta ou em L, e o lado do braço) é
escolhida em **Forma**. Selecionada, o painel mostra a **vista de frente** de cada trecho (no L,
também o braço visto de dentro) e permite trocar:

- **Tampo**: material (MDF, granito, quartzo...) e espessura;
- **Pernas**: metal 50 × 50, madeira ou painel de chapa nas pontas. Entram sozinhas onde o tampo
  não tem módulo embaixo: pontas, canto do L (à vista) e meio de vão acima de 1,80 m;
- **Módulos embaixo do tampo**: gaveteiro, nicho ou armário, nas costas ou no braço do L, com a
  distância da ponta e a largura. O módulo novo vai para um lugar livre, fora do canto do L.
  Em cada módulo, **Montar por dentro** abre o mesmo editor dos planejados (vãos, gavetas,
  nichos, cabideiros, alturas e porta de abrir): começa de um dos prontos e vira "Do meu jeito"
  quando muda. As checagens dos planejados (gaveta estreita, prateleira longa...) valem para
  cada módulo.

Na planta, módulos e pernas aparecem tracejados dentro do tampo.

### Lista de corte e desenho pela tela

No painel de todo móvel planejado (e da bancada), **Para o marceneiro**: **Ver desenho (PDF)**
abre o desenho técnico cotado numa aba nova; **DXF** e **Lista de corte (.xlsx)** baixam os
arquivos — os mesmos do `interiores planejado gerar`, sempre da versão atual do projeto. Logo
abaixo, o resumo (peças, chapas e metros de fita) e **Ver a lista de corte**: as peças agrupadas
por material e espessura, com quantidade, comprimento × largura na unidade escolhida e as bordas
com fita, e as ferragens. Passe o mouse numa peça para ver a observação (ex.: "recuado 50 mm").

### Escritório

Na lista de móveis: **monitor**, **notebook**, **teclado e mouse** (já vêm a 75 cm do piso, a
altura da mesa: é só arrastar para cima dela), **computador** (gabinete, no chão — pode ficar
embaixo da mesa sem acusar sobreposição), **impressora**, **mesa de escritório** (140 × 70,
160 × 80 e em L 150 × 150) e **cadeira de escritório** (padrão e presidente). Na planta, o que
fica sobre ou sob a mesa aparece só com o símbolo, sem nome, para não embolar com o da mesa.

### Formas

Mesa, escrivaninha, banco/puff, berço e móvel sob medida têm **forma** no painel do móvel:
**retangular**, **cantos arredondados** (raio; sem raio, 10 cm), **redondo / oval** (círculo
quando largura = profundidade, oval quando diferentes) e **em L** (largura do braço — sem
medida, 40 % do lado menor — e o lado do braço que vem para a frente, olhando de frente). Largura
e profundidade continuam sendo a caixa em volta. A forma vale na planta (e no DXF), nas
checagens (passagem, colisão) e no 3D: a mesa ganha tampo na forma e pés por dentro dela.
O **sofá** pode ser retangular ou **em L** (sofá de canto; no catálogo há o modelo "De canto em
L", 260 × 160): o braço do L é o fundo do assento (sem medida, 90 cm), com encosto nas costas e
na lateral de fora do braço, braços nas duas pontas e almofadas nos dois trechos. O painel só
mostra as formas que o móvel aceita. Cama, poltrona, guarda-roupa e móveis planejados ficam
retangulares.

## Tinta e comparador

No fim da aba **Cores**, **Tinta do pavimento** mostra o que comprar com a variação escolhida em
cada cômodo: látex de paredes e teto e esmalte de portas e rodapé, por cor (amostra, m², litros
e latas). Parede de destaque conta à parte. **Baixar planilha (.xlsx)** traz a mesma planilha do
`make tinta`. Na aba **Imagens**, **comparar variações lado a lado** abre em tela cheia a imagem
pronta mais recente de cada variação, na vista escolhida (marque quais comparar; Esc fecha).

## Fotos de referência

A aba **Pisos** (`PainelAcabamentos`) escolhe piso, revestimento por parede e forro do cômodo. Os tipos,
cores e tamanhos vêm de `GET /catalogo/acabamentos`; a escolha vai no `PATCH` do cômodo
(`revestimento_piso`, `revestimentos`, `forro`) e a lista de compra vem de
`GET /projetos/{codigo}/pavimentos/{pavimento}/acabamentos`. No 3D, `visor/placa.ts` desenha as peças com
os mesmos dados que o Blender recebe (`Material3D.placa`). A sobra dos cortes muda na seção
`[revestimento]` do `regras.toml` (`reto`, `amarrado`, `diagonal`, `forro`, em %), e a altura mínima sob o
forro em `forro_altura_min` (2300 mm).

Na aba **Imagens**, com um cômodo escolhido, **Subir foto** guarda fotos de referência do
cômodo (JPEG, PNG ou WebP: um quarto do Pinterest, uma revista). Ficam no projeto (banco e
`projetos/<p>/referencias/<cômodo>/`); foto posta direto nessa pasta entra no `importar`.
Cada foto mostra a **paleta** (largura = quanto a cor aparece) e as cores que a variação vai
usar (parede, piso, teto: um chute de bom senso pela paleta). **Criar variação parecida**
grava a variação `foto-<n>` e passa a usá-la no 3D e nas imagens — peça um render e compare
com a foto.

**Analisar com IA** (precisa de `ANTHROPIC_API_KEY` na API; a foto vai para a API da Claude,
serviço externo, e custa por foto) lê o estilo, as cores das superfícies, os materiais e os
móveis, nos termos do catálogo do projeto. A variação passa a usar as cores que a IA viu (e a
cor dos móveis do mesmo tipo), e aparecem sugestões para os móveis do cômodo (acabamento,
puxador, pés) com **Aplicar** — nada muda sozinho. Sem a chave, o botão fica desligado e o
resto funciona.

## Imagens 3D

Com um cômodo selecionado, o painel "Imagens 3D" mostra as **vistas** que fazem sentido no
cômodo (perspectiva, da porta, de frente para a cama, cada canto livre, de cima): clique para
ligar ou desligar; cada vista é uma imagem, e a escolha fica lembrada por cômodo neste
navegador. Depois pede **rascunho** ou **final** da variação de cor ativa, mostra a estimativa
(pelo número de vistas) antes, a barra de progresso enquanto roda ("imagem 1 de 2
· 42% · faltam ~1 min") e as miniaturas, com o nome de cada vista, quando fica pronto. Precisa do worker (`make worker`).
**Decorar a foto** (ligado por padrão, lembrado neste navegador) põe cortina, tapete, quadros,
planta, abajur e manta só na imagem; desligado, sai o cômodo como está no projeto. O item da
lista mostra "sem decoração" quando foi pedido assim.

## Visor 3D

No topo, **Planta | 3D** troca a área principal para o 3D do cômodo (troque na lista). O 3D é
**ao vivo**: é montado na hora a partir da mesma cena que o core calcula para o Blender
(`GET .../cena`), a cada versão do projeto, rascunho incluído. Móvel novo, movido, girado,
medida, parede, porta ou planejado aparecem no 3D e na planta juntos, sem pedir render. Arraste
para girar, roda para zoom, botão direito para mover; editar não tira a câmera do lugar.
Vistas prontas: **De cima** (sem teto, como maquete), **Perspectiva**, **Frente**, **Fundo**,
**Esquerda** e **Direita** — nas de lado a parede do lado da câmera é **cortada** para ver o
cômodo por dentro. A caixa **teto** mostra o teto e a luminária; em **De cima**, também o forro rebaixado. No 3D vão as cores lisas; as
fotos realistas (texturas, luz) são do Blender, na aba **Imagens**.

Na lista, **Pavimento inteiro** mostra o andar todo (todos os cômodos, sem teto), também ao
vivo; as vistas de lado cortam a parede externa do lado da câmera.

**Casa toda (andares)** mostra os andares **empilhados**, cada um na cota do piso dele, com a
laje entre eles e a escada passando pelo vão (o piso de cima tem o furo). **Mostrar até**
esconde os andares acima do escolhido (começa no andar aberto na tela); só o teto/laje desse
último andar segue a caixa **Teto** — os de baixo ficam à vista, porque são o piso do de cima.
Trocar o **Mostrar até** reenquadra a câmera só nos andares mostrados, e o que está escondido
não pega mais o clique. Nessa vista as cores são as padrão e o móvel não se arrasta (clique
ainda seleciona).

### Interagir

Com **Interagir** ligado, o clique aciona a peça em vez de selecionar o móvel: portas, janelas,
gavetas, geladeira, sofá-cama, chuveiro, torneira, TV e luzes. **Abrir tudo**, **Fechar tudo** e
**Noite** valem para a cena mostrada. Nada é gravado: ao desligar, tudo volta ao lugar. As ações
vêm do core, junto da cena (`acoes` em `GET .../cena`).

### Imersão

**Imersão** põe a câmera dentro do cômodo (`visor/Imersao.tsx`), com teto e sem corte de parede. Por
onde dá para andar sai da própria cena (`visor/andar.ts`): um mapa do piso com quadradinhos de 5 cm,
ocupado a menos de 18 cm de parede ou móvel; o caminho do clique desvia deles. No 3D de um cômodo
entram também os vizinhos do pavimento (`visor/vizinhos.ts`), sem as cores do painel. Nada é gravado.

### Exportar

**Exportar** (`componentes/Exportar.tsx`) baixa a casa toda ou um cômodo por
`GET .../exportar/{formato}`. Na API, um módulo só dele (`interiores_api/exportar.py`).

### Pintar no 3D

O cômodo da lista fica selecionado, e o painel **Cores** abre ao lado. Na "base", o botão
**Pintar este cômodo** cria a variação "Minhas cores" (o projeto base não muda). Cada cor
mudada (paredes em geral ou uma por uma, piso, teto, rodapé, cada móvel) aparece **na hora**
no modelo, sem render, e entra no rascunho; as imagens do Blender com as cores novas saem no
próximo render (rascunho ou final). O móvel selecionado ganha um contorno quase transparente
em volta (a cor dele continua a escolhida). No **Pavimento inteiro** pintam piso, teto, rodapé e móveis
do cômodo da lista; as paredes não, porque cada parede é uma peça só entre dois cômodos.

## Estruturas

A aba **Estruturas** lista a estrutura do andar (lajes, escadas, vigas e pilares) e acrescenta:

- **+ Laje do andar**: cobre o andar inteiro, por fora das paredes (o teto dele e o piso do de
  cima). No painel: espessura, tipo (pré-moldada ou maciça) e **furos** (escada, shaft,
  claraboia), cada um com canto, largura e comprimento.
- **+ Laje desenhando**: laje só de uma parte (varanda, garagem) — clique os cantos na planta
  e feche clicando de novo no 1º (o anel azul) ou com o botão direito. No painel da laje,
  **Redesenhar contorno** / **Desenhar contorno** e **Cobrir o andar todo** (tira o contorno).
- **+ Pilar**: nasce num **canto de parede livre** do cômodo escolhido (sem pilar ainda; o
  centro é do ponto de luz); **arraste na planta** — ele gruda nos cantos das paredes.
  Largura, profundidade e centro no painel.
- **+ Viga**: clique o **início e o fim na planta**; os pontos grudam nos cantos e no eixo das
  paredes. Em cima de uma parede, fica da largura dela; solta, 15 cm (chute). Ou escolha
  "viga sobre a parede…" e **Pôr**. A altura é quanto desce da laje; início e fim editáveis.
- Desenhando viga ou laje, **Esc** ou **Cancelar** desiste.

- **+ Escada** (reta, em L, em U ou caracol/leque): nasce no centro do cômodo, subindo para a
  direita; **arraste na planta** para pôr no lugar. No painel: forma, largura, pé (no caracol,
  o centro), **Girar 90°**, **Virar para a direita/esquerda** (L, U e caracol), degraus antes
  do patamar (L e U), piso e desnível (vazios = automáticos). A conta aparece embaixo:
  espelhos, piso pela fórmula de Blondel, 2 × espelho + piso, lances e quanto o caracol gira.
  A **laje ganha o furo sozinha** onde a cabeça bateria (menos de 2,10 m do degrau à laje).
  **Guarda-corpo** (ligado por padrão): de vidro com corrimão **inclinado** (acompanha a
  linha dos bocéis; o vidro nasce em cima de cada degrau), 1,10 m, nos lados da escada
  que não encostam em parede (sem a frente do 1º degrau e a chegada) e, no andar de cima, em
  volta do vão (menos por onde se chega). Na planta é a linha escura grossa.
- Móvel em cima da escada, de um pilar ou do vão da escada no andar de cima dá **erro**; a
  escada e o pilar também contam na passagem livre e nas folgas (lateral da cama...).

Tamanho novo entra como **chute** (pilar 20 × 20, viga da largura da parede × 30 cm, laje de
12 cm, escada de 90 cm) e o desenho sai PRELIMINAR até medir. Na planta: pilar preenchido escuro, viga
tracejada (fica acima do corte), escada com os degraus, a seta de subida e "SOBE", furo da
laje tracejado com um X; com a aba aberta, a laje
aparece tracejada e clicar num pilar ou viga escolhe. No 3D a laje faz o teto (some na vista
de cima e com "Teto" desmarcado), o pilar vai do piso à laje e a viga desce dela. O sistema
aponta restrições, não substitui o engenheiro.

## Tema claro e escuro

O botão de sol/lua no topo (e na lista de projetos) troca entre claro e escuro. A escolha fica
neste navegador; sem escolha, segue o sistema. As cores vêm dos tokens da identidade visual
(`index.css`): cor sempre quer dizer alguma coisa — verde/azul/laranja é a origem da medida
(Medi / Quero assim / Chute, este também tracejado), vermelho/âmbar é problema e amarelo é ação
principal ou o que está selecionado.

## Redimensionar pelas bordas

Com um móvel selecionado na planta (modo **Móveis e cores**), aparecem quatro alças amarelas no
meio dos lados. Puxe uma: o contorno fantasma mostra o tamanho novo e a medida ao vivo; ao
soltar, a largura (lados) ou a profundidade (frente/costas) muda com o **lado oposto parado**.
De 1 em 1 cm, mínimo 10 cm. A medida arrastada entra como **"Quero assim"** (decisão do
usuário: arrastar é decidir) — troque no painel se foi medida. Desfazer volta.

## Mover e girar no 3D

No **3D** ao vivo, com um móvel selecionado (clique nele): **arraste o próprio móvel** e ele
desliza pelo piso, de 1 em 1 cm, com o contorno amarelo junto; ao soltar, a posição é gravada
(como arrastar na planta). **Girar 90°** (no topo do 3D) gira o selecionado. Arrastar o fundo
continua girando a câmera; a câmera fica parada enquanto o móvel é arrastado. Desfazer volta.

## Acabamento, puxador e pés

No painel do móvel (aba **Móvel**): **Acabamento** (madeira clara, madeira escura, MDF
amadeirado, branco fosco, laca com brilho, preto fosco), **Puxador** (barra, botão, perfil de
alumínio, cava) e **Pés** (quadrado, palito, metálico fino, sem pé com rodapé recuado). Só
aparecem as escolhas que o tipo tem (cama não tem puxador; guarda-roupa não tem pés). É só
visual: medidas e checagens não mudam. A cor da variação continua valendo por cima do
acabamento; o veio da madeira aparece nas fotos (render), no 3D ao vivo só a cor.

## Meus modelos

Com um móvel selecionado (aba **Móvel**), **Salvar como modelo** guarda ele como está agora —
medidas, forma (arredondado, redondo, em L), portas e a montagem por dentro do planejado — com
um nome. Ele aparece em **Adicionar móvel → Meus modelos**, em qualquer cômodo e em qualquer
projeto, e sai igual ao original: cada medida vem com a origem que tinha (um chute continua
chute e entra em "Falta medir"). **Apagar modelo** tira da lista sem mexer nos móveis já
colocados. Os modelos ficam no banco (cada pessoa
tem os seus).

**Portas e janelas** também: no painel da porta/janela (Editar planta), **Salvar como modelo**
guarda tudo menos o lugar (parede, posição e os cômodos dos lados) — medidas, folha, estilo,
pivô, guarnição, tipo de janela, folhas e veneziana. Em **+ Porta** / **+ Janela**, o modelo
aparece em "Modelo pronto → Meus modelos": só a distância do início é perguntada (e, na porta
que gira, para onde abre); as medidas vêm com a origem que tinham. **Apagar este modelo** tira
da lista sem mexer nas já colocadas.

## Andares

No topo, a lista mostra o andar aberto; **+ Andar** cria um andar novo (sobrado, mezanino):
nome, pé-direito e cota do piso, com a origem das medidas. A cota vem sugerida em cima do
andar mais alto (piso + pé-direito + laje de 15 cm, como chute se não mudar) e o pé-direito
copiado do andar aberto. O andar novo abre no **Editar planta**: as paredes do andar de baixo
aparecem **apagadas ao fundo** e os cantos delas atraem o ponto ao desenhar, para o de cima
sair alinhado. **Remover este andar** (no editor, com confirmação) leva junto paredes, cômodos e
móveis; o único andar não sai. Tudo entra no rascunho. No 3D, **Casa toda (andares)** mostra
os andares empilhados (ver Visor 3D). A escada lançada num andar aparece no de cima como o
**vão** no piso (tracejado com X, degraus apagados e "DESCE"), na tela e no DXF/PDF.

## Um cômodo de cada vez, e as paredes de frente

Em cima da planta, a lista escolhe **Andar inteiro** ou um cômodo. Com um cômodo escolhido, a
planta aproxima nele e apaga os outros (**Ver tudo** volta ao andar). A escolha acompanha a troca
entre **Planta** e **3D**.

Ao lado da lista, **De cima** é a planta, e **Frente**, **Fundo**, **Esquerda** e **Direita**
mostram a parede vista de dentro do cômodo: móveis, portas, janelas, alturas e cotas, na unidade
escolhida. São os mesmos lados do 3D (**Frente** olha do lado de baixo da planta para cima) e o
mesmo desenho do PDF (`GET .../elevacoes`, módulo `interiores_cad.tela`). Cômodo em L tem mais
botões (**Fundo 1**, **Fundo 2**). É só para ver: móvel se muda em **De cima**. Em **Editar
planta** só a lista aparece.

## Cotas na planta

A caixa **Cotas** (no canto da planta, lembrada neste navegador) desenha as cotas por cima da
planta, nos dois modos (Móveis e cores e Editar planta), na unidade escolhida:

- **gerais**, por fora: os eixos das paredes em cadeia e o total externo, embaixo e à esquerda;
- **cada cômodo**, por dentro: a medida interna de cada face;
- **o cômodo escolhido**: também a cadeia com as portas e janelas (do canto à abertura, a
  abertura, dela ao outro canto).

São as mesmas cotas do DXF/PDF (calculadas no core). A cor é a da origem das medidas que a cota
usa (paredes e aberturas): **Medi** verde, **Quero assim** azul e **Chute** laranja tracejado
— qualquer chute envolvido faz dela um chute.

## Editar planta

No topo, **"Editar planta"** troca a tela para o editor (os móveis ficam apagados):

- **Desenhar paredes:** escolha a espessura (e a origem), clique canto a canto; o ponto gruda
  nos cantos existentes e alinha na horizontal/vertical. Botão direito termina a sequência.
- **Comprimento digitado:** com o primeiro canto posto, digite o número e Enter: a parede sai para o
  lado do mouse. "Por dentro" soma meia espessura das paredes de cada ponta (o desenho é pelo
  eixo); "de meio a meio" usa o número direto (`frontend/src/editor/comprimento.ts`).
- **Luz no teto:** em um cômodo, **+ Luz no teto** cria um `ponto_luz` sem parede, no meio dele e na
  altura do pé-direito. Arraste ou digite as distâncias. Quando o pé-direito muda, o `core` leva
  junto as luzes que estavam no teto; a pendente, mais baixa, fica.
- **Zoom:** a roda aproxima onde está o mouse; arrastar o fundo (ou o botão do meio) desloca;
  **Ver tudo** volta à planta inteira. Enquanto se desenha, a vista fica parada, com espaço em
  volta para a próxima parede (`frontend/src/vista.ts`). Vale também em "Móveis e cores".
- **Cantos:** arraste os quadradinhos dos cantos; as paredes que se encontram no canto vão junto.
- **Clique para editar:** parede (espessura, dividir, + Porta, + Janela, + Tomada/ponto,
  remover), porta/janela (medidas, para onde abre, dobradiça, tipo), tomada/ponto (altura,
  posição), cômodo (nome, tipo, pé-direito, remover).
- **Portas e janelas prontas:** em **+ Porta** / **+ Janela**, "Modelo pronto" traz os tamanhos
  comerciais (porta de 60 a 90 cm, de correr, camarão, embutida 70/80, pivotante 100 e
  120 × 240, com guarnição; janela de correr 100 × 100 a 200 × 120, basculante e maxim-ar de
  banheiro, de abrir, fixa, com veneziana) e preenche as medidas — a origem continua sendo
  perguntada; guarnição e pivô do modelo entram como "Quero assim". Porta: folha (giro,
  correr, camarão, embutida, pivotante) e estilo (lisa, almofadada, com vidro, veneziana).
  Janela: abertura (correr, basculante, maxim-ar, de abrir, fixa), número de folhas (até 6) e
  **Veneziana** (folhas de veneziana por fora). Tudo muda depois no painel da porta/janela e
  aparece na planta, nas elevações e no 3D.
- **Porta embutida:** a folha corre para dentro da parede; o trecho onde ela entra aparece
  tracejado na planta e "Trocar lado onde a folha entra" muda o lado. Não tem "Abre para".
- **Porta pivotante:** "Pivô (do lado)" é a distância do lado do vão até o eixo (sem valor =
  15 cm); a planta mostra os dois arcos (a parte maior para o cômodo de "Abre para").
- **Guarnição:** largura da moldura em volta do vão, nas duas faces (porta e janela); 0 tira.
  Janela sem tipo informado (projetos antigos) continua desenhada como antes.
- **Novo cômodo:** "Escolher as paredes…", clique nas paredes em volta, dê nome e tipo.
- Toda medida nova pergunta a origem ("Medi", "Quero assim", "Chute"). As edições vão em fila,
  uma de cada vez, para desenhar rápido sem conflito de versão.
- Link direto: `#/p/<projeto>?modo=planta&sel=parede:p2`.

## Ainda não

- Comparador de variações, construção de planejados.
- Login e perfis (planejado).
