# Deploy de teste: o PRUMO no seu PC, com link para outra pessoa

Roda o sistema inteiro num computador com Docker e abre um link `https` temporário. Serve para
alguém testar; não é um servidor definitivo.

**Precisa de:** Windows 10/11 (ou Linux), 8 GB de RAM, 20 GB livres. O PC fica ligado durante o teste.

Não faça isso num computador ou rede do trabalho: o link abre uma entrada da internet para o PC.

## 1. Preparar o Windows (uma vez)

1. Abra o **Terminal** como administrador, rode `wsl --install` e reinicie o PC.
2. Instale o [Docker Desktop](https://www.docker.com/products/docker-desktop/) e o
   [Git](https://git-scm.com/download/win). Abra o Docker Desktop e espere ficar "running".
3. Com 8 GB de RAM, separe a memória do Docker: rode `notepad %UserProfile%\.wslconfig` (no
   PowerShell, `notepad $env:USERPROFILE\.wslconfig`), cole o texto abaixo, salve, rode
   `wsl --shutdown` e abra o Docker Desktop de novo.
   ```ini
   [wsl2]
   memory=5GB
   swap=4GB
   ```
4. Em **Configurações > Sistema > Energia**, deixe a suspensão em **Nunca** durante o teste.

Se o Docker reclamar de virtualização, ligue-a na BIOS (Intel VT-x).

## 2. Subir (a primeira vez demora: baixa e monta tudo)

```bash
git clone <endereço do repositório>
cd prumo/deploy
cp .env.example .env
notepad .env
```

No `.env`, invente a senha do banco em `POSTGRES_PASSWORD` (longa, só letras e números). Depois:

```bash
docker compose up -d --build
docker compose run --rm importar casa-varanda
docker compose run --rm admin yago
```

A segunda linha leva um projeto da pasta `projetos/` e é opcional. A terceira cria a conta admin e
pede a senha (ela não aparece enquanto você digita). O admin fica dono dos projetos já importados,
por isso ele vem depois.

Abra `http://localhost:8080` e entre.

## 3. Conta para quem vai testar

Em **Contas**, crie a conta e copie a senha provisória, que aparece uma vez só. O plano **Grátis**
libera planta, móveis, cores e 3D. Para a pessoa usar também pisos, fotos e imersão, escolha outro
plano ou libere os módulos. Ela só vê os projetos dela e os que você dividir.

## 4. Ligar e mandar o link

```bash
docker compose --profile link up -d tunel
docker compose logs tunel
```

Procure o endereço `https://….trycloudflare.com` e mande para a pessoa, com o login e a senha
provisória. O endereço **muda cada vez** que o túnel liga. Para fechar:

```bash
docker compose stop tunel
```

O túnel é o modo gratuito e sem conta da Cloudflare, feito para testes, sem garantia de ficar no ar.

## Dia a dia

| Para | Comando (na pasta `deploy`) |
|---|---|
| Ver se está tudo de pé | `docker compose ps` |
| Ver erros | `docker compose logs --tail 50 api worker` |
| Copiar o banco (projetos, contas e fotos de referência) | `docker compose run --rm copia` |
| Desligar tudo (os dados ficam) | `docker compose --profile link down` |
| Ligar de novo | `docker compose up -d` |
| Atualizar o sistema | `git pull` e `docker compose up -d --build` |

**Nunca** use `down -v`: o `-v` apaga o banco. As cópias ficam em `deploy/copias/`; guarde uma fora do PC.

Para voltar uma cópia (apaga o que está no banco):

```bash
docker compose stop api worker
docker compose exec db psql -U prumo -d postgres -c "drop database prumo" -c "create database prumo"
docker compose run --rm copia pg_restore -h db -U prumo -d prumo /copias/NOME-DA-COPIA.dump
docker compose up -d
```

## O que esperar

- O sistema parado usa cerca de 350 MB. Durante uma foto, o Blender chegou a 1,8 GB.
- Com 6 núcleos, uma imagem da sala da casa-varanda levou 18 s em rascunho e 4min43 na final. É uma
  foto por vez; as outras esperam na fila. A placa de vídeo do PC não é usada.
- A planta, o 3D e a imersão rodam no aparelho de quem acessa.

## Segurança

O que já vem ligado:

- o login só viaja por `https`, e a documentação da API fica fechada;
- só a tela tem porta, e apenas no próprio PC; de fora se entra só pelo túnel;
- API, banco, fila e render ficam numa rede sem saída: não alcançam a internet nem a rede da casa;
- os programas rodam sem root e sem poderes de administrador;
- poucas tentativas de senha por minuto e limite de pedidos por pessoa;
- limite de tamanho de medida, de foto e de imagens na fila.

O que depende de você:

- senha do admin longa e que não seja usada em outro lugar;
- mande o login e a senha por um caminho diferente do link (ex.: senha por ligação);
- ligue o túnel só durante o teste e desligue depois;
- faça uma cópia do banco antes de mandar o link;
- mantenha o Windows e o Docker Desktop atualizados.
