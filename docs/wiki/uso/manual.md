<!--
title: Manual do usuário
description: Do projeto vazio à foto do cômodo, só com cliques
published: true
date: 2026-12-16T00:00:00.000Z
tags: uso, manual
editor: markdown
dateCreated: 2026-12-16T00:00:00.000Z
-->

# Manual do usuário

Este manual é para quem usa a tela. Não precisa saber programar nem mexer em arquivo.
Ele monta uma casa pequena de exemplo, com quarto e sala, do projeto vazio até esta foto:

![Foto final do quarto de exemplo](manual/00-foto-final.jpg)

**Para abrir:** com o sistema ligado, entre em <http://localhost:5173> no navegador. Se a página
não abrir, peça para quem instalou ligar o sistema (ver [Instalação](/uso/instalacao)).

**Entrar:** digite o login e a senha. Na primeira vez, use a senha provisória que você recebeu; o
sistema pede para criar a sua. Depois de 5 senhas erradas seguidas, espere 1 minuto. O botão com o seu
nome, no alto à direita, tem **Trocar senha** e **Sair**.

As casas que se montam ao lado são só a abertura: arraste para girar ou clique no nome de outra casa. Se o
seu sistema está com "reduzir movimento" ligado, a casa aparece pronta e parada.

Se aparecer um cadeado, aquela parte não está liberada no seu plano.

## O caminho, em resumo

1. [Criar o projeto](#1-criar-o-projeto)
2. [Desenhar as paredes](#2-desenhar-as-paredes)
3. [Criar os cômodos](#3-criar-os-cômodos)
4. [Pôr portas, janelas e tomadas](#4-pôr-portas-janelas-e-tomadas)
5. [Salvar](#5-salvar-desfazer-e-voltar-atrás)
6. [Pôr os móveis](#6-pôr-os-móveis)
7. [Montar um móvel planejado](#7-montar-um-móvel-planejado)
8. [Pôr enfeites](#8-pôr-enfeites)
9. [Ver os problemas](#9-ver-os-problemas)
10. [Pintar](#10-pintar)
11. [Ver em 3D e interagir](#11-ver-em-3d-e-interagir)
12. [Tirar a foto realista](#12-tirar-a-foto-realista)
13. [Andares e estrutura](#13-andares-e-estrutura)
14. [Exportar medidas e desenhos](#14-exportar-medidas-e-desenhos)
15. [Dividir o projeto e gerenciar contas](#15-dividir-o-projeto-e-gerenciar-contas)
16. [O que ainda não dá para fazer pela tela](#16-o-que-ainda-não-dá-para-fazer-pela-tela)

## Antes de começar: de onde veio a medida

Quase toda medida que você digita vem com uma pergunta. Responda com sinceridade:

| Botão | Quando usar |
|---|---|
| **Medi** (verde) | Você mediu com a trena. |
| **Quero assim** (azul) | Ainda não existe, é como você quer que fique. |
| **Chute** (laranja tracejado) | Você não sabe ao certo. |

Enquanto houver algum **Chute**, o projeto mostra **PRELIMINAR — NÃO USAR PARA OBRA**, na tela e
nas imagens. Não é erro: é um lembrete de que falta medir. Clique em **Ver o que falta medir**
para ver a lista.

![Lista do que falta medir](manual/28-falta-medir.png)

## 1. Criar o projeto

Na tela inicial:

1. Em **Unidade**, escolha **cm** (ou mm, ou m). Vale para todos os projetos.
2. Em **Novo projeto**, escreva um **Código** curto, com letras minúsculas e sem espaço, como
   `casa-exemplo`.
3. Escolha casa ou apartamento e digite o **Pé-direito**, que é a altura do piso ao teto.
4. Clique em **Criar**.

![Formulário de novo projeto](manual/01-novo-projeto.png)

Para dar um nome mais bonito depois, use **Editar** no cartão do projeto.

## 2. Desenhar as paredes

Clique em **Editar planta**, no topo.

![Editor de planta vazio](manual/03-editar.png)

1. Digite a **Espessura** da parede e diga de onde ela veio.
2. Clique em **Começar a desenhar**.
3. Clique no primeiro canto. Aponte com o mouse para o lado da parede, **digite o comprimento** e
   dê **Enter**. O número vai sozinho para o campo de baixo.
4. Continue canto a canto. A última parede, clique no primeiro canto: o ponto gruda nele e o cômodo
   fecha certinho.
5. Clique com o **botão direito** para terminar a sequência, e depois em **Parar de desenhar**.

![Desenhando a primeira parede, com 765 cm digitados](manual/05-desenhar-linha.png)

Não sabe a medida? Em vez de digitar, leve o mouse até o próximo canto e clique: o comprimento
aparece em azul enquanto você anda.

> **Por dentro** é a medida da trena, de uma parede à outra dentro do cômodo. O sistema soma a
> espessura sozinho. Se a sua medida vai do meio de uma parede ao meio da outra, troque a lista para
> **de meio a meio da parede**.

**Andar pela planta:** a roda do mouse aproxima e afasta. Fora do desenho, arraste o fundo para
deslocar. **Ver tudo** volta a mostrar a planta inteira.

**Corrigir um canto:** arraste o quadradinho branco do canto. Para acertar no detalhe, clique nele
e use as setas do teclado: 1 cm por toque, 10 cm com Shift, 1 mm com Alt.

### Parede no meio de outra

Para fazer uma parede que separa dois cômodos, é preciso ter um canto onde ela encosta:

1. Clique na parede de cima.
2. Em **Dividir a**, digite a distância do começo dela e clique em **Ok**. Aparece um canto novo.
3. Faça o mesmo na parede de baixo.
4. Desenhe a parede do meio, de um canto novo ao outro.

![Dividindo a parede a 365 cm do início](manual/06-dividir.png)

O **início** da parede é o canto por onde você começou a desenhá-la. Se a divisão cair do lado
errado, clique em **Desfazer** e use a distância contada da outra ponta.

> Enquanto não há cômodos, cada parede mostra o aviso vermelho "Lado_a e lado_b são o mesmo". Ele
> quer dizer só que a parede ainda não fecha nenhum cômodo, e some no próximo passo.

## 3. Criar os cômodos

1. Clique em **Escolher as paredes…**.
2. Clique em cada parede em volta do cômodo. Elas ficam amarelas.
3. Escreva o nome, escolha o tipo e clique em **Criar cômodo**.

![Escolhendo as paredes do quarto](manual/07-comodo.png)

O nome e a área aparecem na planta. O tipo importa: é ele que diz quais conferências o sistema faz
(a passagem ao lado da cama no quarto, a distância da TV na sala).

Marque **Cotas**, no canto da planta, para conferir todas as medidas. As de dentro do cômodo são as
que você confere com a trena.

![Planta com as cotas ligadas](manual/11-cotas.png)

Para ver um cômodo de perto, escolha ele na lista em cima da planta. Os botões **Frente**,
**Fundo**, **Esquerda** e **Direita** mostram cada parede de frente, com as alturas de móveis,
portas e janelas. **De cima** volta para a planta.

## 4. Pôr portas, janelas e tomadas

Em **Editar planta**, clique na parede e escolha **+ Porta**, **+ Janela** ou **+ Tomada/ponto**.

![Criando uma porta](manual/08-porta.png)

- **Modelo pronto** já preenche os tamanhos de loja. Para digitar, deixe em "Sob medida".
- **Do início** é a distância do começo da parede até o vão.
- Na porta, **Abre para** diz para dentro de qual cômodo a folha gira.
- Na janela, **Peitoril** é a altura do piso até a parte de baixo dela.
- Em **Tomada/ponto** ficam também interruptor, água, esgoto e gás. Se a parede separa dois
  cômodos, escolha de que lado o ponto fica.

![Criando uma tomada](manual/10-ponto.png)

![Criando uma janela](manual/09-janela.png)

### Luz no teto

1. Em **Editar planta**, clique no cômodo e em **+ Luz no teto**. Ela entra no meio.
2. Para mudar de lugar, arraste a luz, ou digite a distância da parede esquerda e da de baixo e
   clique em **Mover**. **Pôr no meio** centraliza.

![Luz no meio da sala](manual/10-luz-teto.png)

A luz fica na altura do teto e acompanha o pé-direito se você mudar essa medida. Para uma luz
pendente, edite a **Altura do piso**: o valor vai para os desenhos, mas no 3D e na foto ela ainda
aparece colada no teto. Clique de novo em **+ Luz no teto** para pôr outra.

### Mudar depois

Clique na porta ou na janela: aparecem as medidas, o botão **Trocar lado da
dobradiça** (nas portas de abrir), **Editar em detalhe** (puxar em 3D) e **Remover**.

## 5. Salvar, desfazer e voltar atrás

Tudo o que você faz entra primeiro num **Rascunho**, que aparece na barra de baixo. Dá para testar
à vontade:

- **Salvar versão** (ou Ctrl+S) guarda de vez.
- **Desfazer** (ou Ctrl+Z) volta um passo. **Refazer** vai de novo.
- **Descartar** joga fora tudo o que não foi salvo.

Fechar a página não perde o rascunho. **Histórico** mostra todas as versões; **Voltar para esta**
recupera uma antiga, sem apagar as outras.

![Histórico de versões](manual/12-historico.png)

## 6. Pôr os móveis

Clique em **Móveis e cores**, no topo, e na aba **Móvel**.

1. Em **Adicionar móvel**, confira o **cômodo** na primeira lista.
2. Escolha o tipo e o tamanho.
3. Clique em **Pôr no centro do cômodo**.

![Escolhendo uma cama no catálogo](manual/13-adicionar.png)

Clique no móvel na planta para selecionar. A setinha mostra a **frente** dele.

![Cama selecionada](manual/14-movel.png)

- **Mover:** arraste, ou use as setas do teclado.
- **Girar 90°:** gira um quarto de volta.
- **Encostar na parede:** escolha a parede e a distância do início e clique em **Ok**. O móvel já
  vira de costas para ela. Para saber o nome da parede (p1, p2…), clique nela em **Editar planta**.
- **Mudar o tamanho:** puxe os quadradinhos amarelos, ou clique em **Editar** ao lado da medida.
- **Acabamento, Puxador e Pés:** só mudam a aparência.

![Cama encostada na parede p4, a 100 cm do início](manual/15-encostar.png)

![Editando a largura do guarda-roupa](manual/19-medida.png)

Se dois móveis estiverem no mesmo lugar, o clique pega o de cima. Arraste um deles para o lado.

**Não achou o móvel?** Em **Criar do zero**, dê um nome e as três medidas. Ele entra como uma caixa,
que pode ser montada por dentro (passo 7).

**Vai repetir um móvel?** **Salvar como modelo** guarda do jeito que está. Ele passa a aparecer em
**Meus modelos**, em qualquer projeto.

## 7. Montar um móvel planejado

Guarda-roupa, armário, cômoda, rack, estante e móvel criado do zero têm o botão **Montar por dentro**.
Ele começa com uma sugestão:

![Guarda-roupa montado por dentro](manual/20-planejado.png)

- **Portas:** sem portas, de abrir ou de correr. **Ver portas** mostra as folhas por cima.
- **Vãos** são as divisões da esquerda para a direita. Use **+ Vão** para criar mais um.
- Dentro de cada vão, use **+ nicho**, **+ gaveta** e **+ cabideiro**. As setas trocam a ordem e o
  ✕ tira.
- Medida vazia é automática: o espaço que sobra é dividido.

**Editar em detalhe** abre o móvel sozinho em 3D. Puxe as bolinhas amarelas para mudar o tamanho,
ou clique numa gaveta ou nicho para mudar só aquela parte. **Esconder as portas** mostra o interior.

![Guarda-roupa em detalhe](manual/21-detalhe.png)

Em **Para o marceneiro** ficam o desenho em PDF, o arquivo DXF e a lista de corte em planilha.

Para bancadas de cozinha, balcões e mesas de trabalho, escolha **Bancada / mesa planejada** no
catálogo: ela tem tampo, pernas e módulos embaixo, e pode ser em L.

## 8. Pôr enfeites

Eles ficam no fim da lista de tipos, em dois grupos.

**De apoiar** (taças, pratos, livros, vasos): escolha em **Apoiar em** o móvel e o lugar, como "Rack:
em cima" ou um nicho, e clique em **Pôr em cima**. O enfeite fica na altura certa e acompanha o móvel
quando você o move.

![Vaso em cima do rack](manual/17-enfeite.png)

**De parede** (quadro, espelho, relógio): escolha a parede e clique em **Pendurar na parede**. O
sistema procura um trecho livre, fora de portas e janelas.

![Quadro na parede](manual/18-parede.png)

## 9. Ver os problemas

A aba **Problemas** confere o projeto sozinha a cada mudança:

![Cama e criado-mudo no mesmo lugar](manual/16-problemas.png)

- **Vermelho** é erro: precisa corrigir.
- **Amarelo** é aviso: pode ser de propósito, mas olhe. Exemplo: tomada atrás do sofá.
- **Cinza** é informação.

**Ver na planta** pisca o lugar. O sistema aponta o que parece errado, mas não substitui arquiteto,
engenheiro ou eletricista.

## 10. Pintar

1. Clique no cômodo e abra a aba **Cores**.
2. Clique em **Pintar este cômodo**. Isso cria uma **variação** chamada "Minhas cores"; o original
   ("base") não muda.
3. Clique no quadradinho de cor, ou digite o código da tinta em RGB ou HEX.

Dá para pintar todas as paredes juntas ou uma por uma, e também piso, teto, rodapé e cada móvel. Em
**detalhes** ficam as partes do móvel, como portas e puxadores. No 3D a cor muda na hora:

![Quarto com uma parede verde, no 3D](manual/22-cores.png)

Para testar outra ideia, escreva um nome em **Duplicar como…** e clique em **Criar**.

Mais abaixo, **Tinta do pavimento** diz quantos litros e latas comprar, e **Baixar planilha** leva a
lista para a loja.

### Piso, cerâmica e forro

Clique no cômodo e abra a aba **Pisos**. O que você escolhe aqui vale para o projeto (entra no
rascunho, com **Desfazer**) e aparece no 3D, na imersão, na foto e nos desenhos.

![Banheiro com piso em diagonal e pastilha, na aba Pisos](manual/32-pisos.png)

- **Piso:** o tipo (porcelanato, cerâmica, madeira, laminado, vinílico, cimento queimado...), o
  tamanho da peça, a cor, o rejunte, o brilho e o jeito de assentar: reto, amarrado ou diagonal.
- **Paredes:** escolha as paredes e o revestimento. Ele vai até o teto, até 1,50 m, numa faixa de 90 cm
  a 1,50 m (boa para a cozinha) ou na altura que você digitar em **Outra**. Portas e janelas ficam
  livres.
- **Forro:** normal (laje pintada), gesso, lambri de madeira, ripado ou PVC. O gesso pode ser reto,
  com **tabica** (um vão de sombra junto da parede) ou com **sanca com luz**. **Desce do teto** é quanto
  ele abaixa; começa como **Chute**, então confirme a medida.

De cima, o forro fica escondido: ligue o botão **Teto** ou entre na **Imersão**.

![Suíte com forro ripado, na imersão](manual/33-forro.png)

No fim da aba, **O que comprar no andar** soma os m² com a sobra para os cortes (10%, ou 15% na
diagonal) e diz quantas caixas. O "~" quer dizer que o tamanho da caixa é estimado: escreva em **m² por
caixa** o número do rótulo.

Se você pintou o piso ou o teto na aba **Cores**, aquela cor aparece por cima da escolhida aqui.

## 11. Ver em 3D e interagir

Clique em **3D**, no topo. Na lista, escolha um cômodo, o **Pavimento inteiro** ou a **Casa toda**.

![Pavimento inteiro em 3D](manual/23-pavimento.png)

- **Arrastar o fundo** gira, a **roda** aproxima e o **botão direito** desloca.
- Os botões **De cima**, **Perspectiva**, **Frente** e os outros levam a vistas prontas.
- Clique num móvel para selecionar e arraste para mover.

O botão **Interagir** faz as coisas funcionarem. Com ele ligado, o clique abre portas, gavetas,
janelas e geladeira, estica o sofá-cama e liga chuveiro, torneira, TV e luzes. Passe o mouse e leia,
embaixo, o que o clique faz.

![Guarda-roupa, gavetas e janela abertos](manual/24-interagir.png)

**Abrir tudo** e **Fechar tudo** fazem de uma vez. **Noite** escurece para ver as luzes acesas. Nada
disso muda o projeto: ao desligar o **Interagir**, tudo volta ao lugar.

### Entrar no cômodo: a imersão

O botão **Imersão**, ao lado do **Interagir**, coloca você dentro do cômodo, em pé, na altura dos
olhos. Começa sempre no meio dele (ou no lugar livre mais perto, se houver um móvel ali).

| Para | Faça |
|---|---|
| Olhar em volta, para cima e para baixo | arraste com o mouse |
| Andar até um lugar | clique no piso: a marca amarela mostra onde |
| Andar passo a passo | as setas da tela, as do teclado ou **W A S D** |
| Ir a outro cômodo | passe pela porta, que abre sozinha, ou use **Ir para…** |
| Ver mais de perto | role a roda do mouse |
| Sair | **Sair da imersão** ou a tecla **Esc** |

Você não atravessa parede nem móvel: se não passa, é porque ali falta espaço. Portas, luzes, torneiras
e gavetas funcionam com um clique, como no **Interagir**. Em **Casa toda** o botão fica apagado: escolha
um cômodo ou o pavimento inteiro.

![Dentro da sala, com a cozinha e a varanda ao fundo](manual/30-imersao.png)

## 12. Tirar a foto realista

1. Escolha o cômodo e a variação de cor na aba **Cores**. A foto sai com a variação escolhida.
2. Abra a aba **Imagens** e marque as **Vistas**. Cada uma é uma foto.
3. Deixe **Decorar a foto** marcado para ter cortina, tapete e planta só na imagem.
4. Clique em **Rascunho** (segundos, para conferir) ou **Final** (minutos, caprichada).

O tempo no botão é uma estimativa; num computador ocupado, demora mais. Dá para continuar
trabalhando enquanto a foto é feita.

![Fotos prontas na aba Imagens](manual/26-imagens.png)

Clique na miniatura para abrir a foto:

![Foto do quarto visto da porta](manual/26-foto-da-porta.jpg)

Com fotos de duas variações, **Comparar variações lado a lado** ajuda a decidir.

**Tem uma foto de inspiração?** Em **Subir foto**, o sistema tira as cores dela e cria uma variação
parecida. Os móveis você escolhe no catálogo.

## 13. Andares e estrutura

**+ Andar**, no topo, cria outro andar. As paredes de baixo aparecem apagadas ao fundo para você
desenhar alinhado.

![Criando um andar](manual/29-andar.png)

A aba **Estruturas** tem laje, pilar, viga, escada, varanda fechada com vidro e sacada de vidro. A
escada abre sozinha o furo na laje.

![Aba Estruturas](manual/27-estruturas.png)

## 14. Exportar medidas e desenhos

O botão **Exportar**, ao lado do **Histórico**, baixa o projeto. Escolha **Casa toda** ou um cômodo e
clique no que quer:

| Arquivo | O que tem |
|---|---|
| **Planilha de medidas** | uma aba por cômodo, com paredes, portas, pontos e móveis; a lista de todas as medidas; o que comprar de **pisos e forros**; e a aba **Falta medir**, para imprimir e levar com a trena |
| **Desenhos com cotas** | plantas, cortes, vista de cada parede e móveis planejados, num PDF só |
| **Desenhos para CAD** | os mesmos desenhos em DXF |
| **Projeto em um arquivo** | tudo em JSON, para outro programa ler |
| **Baixar tudo** | os arquivos acima e as listas de corte; na casa toda, também a tinta |

![O quadro Exportar](manual/31-exportar.png)

A planilha sai na unidade da tela, e a cor diz de onde veio a medida: verde é **Medi**, azul é **Quero
assim** e amarelo é **Chute**. Os desenhos da casa toda podem levar 1 minuto. Enquanto houver chute, tudo
sai com o aviso **PRELIMINAR — NÃO USAR PARA OBRA**.

## 15. Dividir o projeto e gerenciar contas

Cada pessoa vê só os próprios projetos. Para mostrar um a alguém, clique em **Dividir** no cartão dele,
digite o login da pessoa e escolha **Só ver** ou **Ver e editar**. Só o dono divide, troca o código e
exclui.

### Contas (só o admin)

No botão com o seu nome, **Gerenciar contas**:

![Contas, com os módulos de uma delas](manual/34-contas.png)

| Nível | O que faz |
|---|---|
| **Admin** | tudo, e gerencia as contas |
| **Editor** | cria e edita os próprios projetos e os divididos com ele para editar |
| **Leitor** | só vê os projetos divididos com ele |

- **Criar conta** mostra uma senha provisória uma única vez: copie e mande para a pessoa.
- Clique numa conta para mudar o nível, o plano, ou liberar e bloquear módulos só para ela.
- Quem esqueceu a senha: **Gerar senha nova**. Quem saiu: **Desativar** (os projetos ficam guardados).
- Em **Planos** você escolhe os módulos de cada plano; em **Módulos**, as páginas e funções de cada
  módulo. Toda mudança vale na hora.

![Módulos e o que cada um libera](manual/35-modulos.png)

O admin gerencia as contas, mas não abre os projetos dos outros: precisa ser convidado como todo mundo.

## 16. O que ainda não dá para fazer pela tela

- **Digitar um comprimento novo para uma parede já pronta.** Acerte o canto com as setas, ou apague
  a parede e desenhe de novo.
- **Ralo e esgoto no piso.** Esses pontos, pela tela, ficam presos a uma parede.
- **Assentar em espinha de peixe**, ou pôr duas cerâmicas diferentes na mesma parede.
- **Criar a própria conta e pagar um plano.** Por enquanto o admin cria as contas e escolhe o plano.
- **Espelhar** um cômodo ou um conjunto de móveis.
- **Mudar os limites das conferências**, como a passagem mínima de 70 cm.
- **Criar uma peça com desenho totalmente novo**, fora do catálogo, do "Criar do zero" e do planejado.

Até lá, esses pedidos passam por quem cuida do sistema.

## Se algo der errado

| O que aparece | O que fazer |
|---|---|
| "Não consegui falar com a API" | O sistema está desligado. Peça para ligar e recarregue a página. |
| "Login ou senha não conferem" | Confira a senha. Se esqueceu, peça uma nova para quem cuida das contas. |
| Um botão está apagado | Falta preencher algo. Quase sempre é a origem: **Medi**, **Quero assim** ou **Chute**. |
| A foto não sai da fila | O serviço de imagens está parado. Avise quem cuida do sistema. |
| Estraguei tudo | **Desfazer**, **Descartar** ou **Histórico → Voltar para esta**. |
| Não vejo o que fiz na planta | Clique em **Ver tudo** e confira o andar escolhido no topo. |
