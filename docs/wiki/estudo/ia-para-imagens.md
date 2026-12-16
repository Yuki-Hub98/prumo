<!--
title: O projeto e a IA para imagens
description: O que o Prumo já tem e um roteiro para estudar e criar um modelo de imagem
published: true
date: 2026-12-16T00:00:00.000Z
tags: estudo, ia, imagens
editor: markdown
dateCreated: 2026-12-16T00:00:00.000Z
-->

# O projeto e a IA para imagens

Ponto de partida para estudar: primeiro o que já existe, depois onde uma IA de imagem entra e como
criar um modelo próprio aproveitando o que o sistema já produz.

**Em uma frase:** o Prumo já sabe *onde* está cada coisa, com medida. Uma IA de imagem sabe deixar
*bonito*, mas não sabe medir. O caminho que mais combina é o Prumo mandar na forma e a IA cuidar da
aparência.

## 1. O que é o projeto

Um sistema para projetar e reformar imóveis a partir de medidas reais. A pessoa desenha a planta,
põe móveis e pinta pela tela; o sistema confere o projeto e gera desenhos, listas e imagens.

| Parte | O que faz | Onde está |
|---|---|---|
| Núcleo | Modelo da casa, medidas em mm, checagens, catálogo | `packages/core` |
| Desenho técnico | Plantas, cortes e elevações em DXF e PDF | `packages/cad` |
| Imagem 3D | Monta a cena e manda o Blender fotografar | `packages/render` |
| Relatórios | Tinta, lista de corte, comparações | `packages/relatorios` |
| Serviços | API (FastAPI) e fila de trabalhos | `services` |
| Tela | Planta e 3D no navegador (React) | `frontend` |

O banco (PostgreSQL) guarda tudo, com histórico. Detalhes na
[Arquitetura](/arquitetura/visao-geral); para usar, o [Manual](/uso/manual).

## 2. O que já temos de imagem e de IA

### Como nasce uma foto hoje

```
medidas (banco/JSON) → cena.json → Blender (Cycles) → foto.png com o aviso de obra
                           └─────→ 3D ao vivo no navegador
```

- **`cena.json`** é a peça mais valiosa para IA: lista cada peça com posição, tamanho, material e cor,
  mais as câmeras e as luzes. Quem monta é `packages/render/src/interiores_render/cena.py`.
- **O Blender 4.5** lê esse arquivo e faz a foto por cálculo físico da luz
  (`bpy_cena.py`, motor Cycles, no processador). **Aqui não há IA generativa**: madeira, tecido e
  pedra são feitos por fórmula.
- **Catálogo:** 67 tipos de móvel e 169 modelos prontos, todos com medida.
- **Vistas:** a maioria dos cômodos tem de 6 a 8 câmeras prontas; os banheiros pequenos, só 2.
- **Variações:** o mesmo cômodo com outras cores, sem mexer no projeto.

### A IA que já existe

A única é a **leitura de foto de referência** (`services/api/src/interiores_api/visao.py`). Ela manda a
foto para a API da Claude e recebe estilo, cores, materiais e móveis, já nos termos do catálogo. Lê
imagem, **não cria** imagem. Precisa de chave paga. Sem a chave, o sistema ainda tira a paleta de cores
da foto por conta própria.

### O que falta para dar o próximo passo

- O Blender só salva a foto. Ainda não salva o **mapa de profundidade** nem a **máscara** de cada peça,
  que são o que uma IA de imagem precisa para respeitar a forma.
- Não há conjunto de imagens guardado para treino.
- Pontos fracos da foto atual que uma IA poderia melhorar: tecidos duros, móveis com cara de bloco,
  pouca variação de textura e de luz. Outros são do próprio sistema, como a câmera do banheiro
  pequeno, que fica perto demais da parede.

## 3. Conceitos para estudar

| Termo | Em palavras simples |
|---|---|
| **Modelo de difusão** | Aprende a tirar ruído de uma imagem até sobrar uma foto. É a base da maioria dos geradores. |
| **Prompt** | O texto que descreve o que se quer. |
| **Imagem para imagem** | Parte de uma foto pronta e refaz a aparência. Um número controla quanto pode mudar. |
| **ControlNet** | Trava a forma: a IA segue um mapa de profundidade, de contornos ou de regiões. |
| **Inpainting** | Refaz só um pedaço marcado, como trocar o tecido do sofá. |
| **LoRA** | Um ajuste pequeno treinado por cima de um modelo pronto, para ensinar um estilo ou objeto. |
| **Treino do zero** | Criar o modelo inteiro. Exige milhões de imagens e muitas placas; fora de questão aqui. |
| **VRAM** | Memória da placa de vídeo. É o que limita o que cabe rodar. |

## 4. Três caminhos, do mais simples ao mais difícil

### Caminho A: acabamento por IA em cima do nosso render (recomendado para começar)

```
cena.json → Blender → foto + profundidade + máscaras → IA com ControlNet → foto mais realista
```

A geometria continua nossa; a IA melhora tecido, madeira, luz e pequenos detalhes. Não exige treinar
nada: usa um modelo pronto. O risco é ela **inventar** (mudar um puxador, sumir com uma tomada). Por
isso a força precisa ser baixa, e o resultado, conferido contra as máscaras.

### Caminho B: um LoRA com o nosso estilo

O caminho A, mais um LoRA treinado com fotos de interiores do estilo que queremos. É o jeito realista
de **criar um modelo nosso**: poucas dezenas de imagens boas já permitem um primeiro teste.

Cuidado: treinar só com os renders atuais ensina a IA a imitar os defeitos deles. As imagens de
**aparência** devem ser fotos reais com direito de uso; os nossos renders servem para ensinar a
**forma**.

### Caminho C: IA que propõe o layout

Em vez de imagem, ela sugere **onde pôr os móveis**, e o `core` valida as medidas e as passagens. A
saída é um JSON, então dá para conferir automaticamente. Combina muito com o projeto, mas é outro
assunto: não é modelo de imagem.

## 5. Por que o Prumo ajuda a treinar

O difícil num treino é ter imagem **com a resposta certa junto**. Aqui ela vem de graça, porque o
sistema sabe o que desenhou:

| Do projeto sai | Serve para |
|---|---|
| Foto de cada vista e variação | Muitas imagens do mesmo lugar |
| Posição e tamanho de cada peça | Profundidade e máscara exatas, sem estimar |
| Tipo, modelo, material e cor | Legenda automática ("sala com sofá-cama bege de 3 lugares...") |
| Posição da câmera e das luzes | Controlar ângulo e iluminação |

Há também conjuntos públicos de interiores sintéticos: o
[3D-FRONT](https://arxiv.org/abs/2011.09127) tem 18.968 quartos mobiliados, e o
[Hypersim](https://github.com/apple/ml-hypersim) tem cenas internas fotorrealistas. **Leia a licença na
página oficial** antes de usar; não a conferi.

## 6. Que máquina precisa

Valores de guias da internet, não testados aqui. Mudam com resolução e otimização.

| Tarefa | Memória de vídeo |
|---|---|
| Testar Stable Diffusion 1.5 com ControlNet | cerca de 6 GB, com economia de memória |
| Treinar LoRA em SDXL | [8 GB no limite, 10 GB recomendados](https://www.mintlify.com/kohya-ss/sd-scripts/models/sdxl) |
| Rodar o FLUX.2 pequeno (4B) | [cerca de 13 GB](https://the-decoder.com/flux-2-small-brings-ai-image-generation-and-editing-to-consumer-graphics-cards/) |

Com uma placa de 6 GB dá para **aprender e testar** o caminho A com modelos menores. Para treinar, o mais
prático é alugar uma placa por hora. Há quem treine LoRA de SD 1.5
[num notebook de 6 GB](https://lilting.ch/en/articles/rtx3060-lora-training-guide).

**Licença importa tanto quanto qualidade.** Alguns modelos abertos liberam o uso comercial e outros não,
e isso varia até dentro da mesma família. As [versões do FLUX.2](https://invideo.io/blog/open-source-image-models-licenses/)
são um exemplo, e os guias discordam entre si. Vale o arquivo de licença da página oficial do modelo.

## 7. Roteiro de estudo

1. **Usar antes de treinar.** Instale o ComfyUI (monta o fluxo por blocos, sem programar) e gere imagens
   com um modelo pequeno.
2. **Imagem para imagem.** Use um render nosso como entrada e varie a força. Anote quando a forma
   começa a se perder.
3. **ControlNet de profundidade.** Repita com a forma travada. Guia:
   [ControlNet na biblioteca Diffusers](https://huggingface.co/docs/diffusers/using-diffusers/controlnet).
4. **Python.** Refaça o passo 3 em código com a Diffusers, que é como entraria no sistema.
5. **LoRA.** Só depois: junte de 20 a 50 imagens com direito de uso, escreva as legendas e treine.
6. **Comparar.** Mesma cena e mesma câmera, lado a lado: render, caminho A e caminho B.

### Primeiro experimento sugerido

- **Cena:** a sala da casa-varanda, vista em perspectiva, sem a faixa vermelha (corte o rodapé da imagem).
- **Testes:** três forças (baixa, média e alta), com e sem ControlNet.
- **O que olhar:** os móveis continuam no lugar? Os nichos, as banquetas e a TV têm a mesma quantidade e
  tamanho? O tecido e a madeira melhoraram?
- **Vale seguir se** a foto ficar claramente melhor sem mudar nenhum móvel.

## 8. Como entraria no sistema

1. O Blender passa a salvar também profundidade e máscaras (mudança em `bpy_cena.py`).
2. Um trabalhador novo na fila recebe foto, profundidade e legenda e devolve a foto tratada.
3. A tela ganha a opção "acabamento por IA", sempre ao lado da foto original.

Regras do projeto que continuam valendo:

- **Medida nunca vem da IA.** Desenho técnico e lista de corte saem só do projeto.
- A imagem tratada também leva **PRELIMINAR — NÃO USAR PARA OBRA** quando houver medida estimada, e deve
  dizer que foi alterada por IA.
- Foto da casa de alguém só vai para serviço externo com a autorização da pessoa.
- A geração precisa guardar modelo, versão, semente e ajustes, para dar para repetir.

## 9. Perguntas para responder estudando

- O objetivo é foto mais bonita (A e B) ou sugestão de projeto (C)?
- Vai rodar no computador de casa, numa placa alugada ou num serviço pago por imagem?
- O uso será pessoal ou comercial? Isso elimina parte dos modelos logo de saída.
- De onde virão as fotos reais com direito de uso?
