# Publicar no PythonAnywhere

Conferido nas páginas oficiais em 28/12/2026. É preciso um plano pago (a partir de US$ 10/mês):
contas gratuitas criadas em 2026 depois de 15/01 (08/01 no sistema europeu) não têm MySQL.

Nos comandos, troque `USUARIO` pelo seu usuário do PythonAnywhere e `HOST` pelo endereço que aparece na aba **Databases**.

## 1. Banco

1. Na aba **Databases**, defina a senha do MySQL e crie um banco chamado `barbearia`. O nome completo fica `USUARIO$barbearia`.
2. Anote o **host** mostrado na aba.

## 2. Código (console Bash)

```bash
git clone https://github.com/Rsantos081/Agendamento_BarbeariaFioNobre.git
cd Agendamento_BarbeariaFioNobre
mkvirtualenv --python=/usr/bin/python3.13 barbearia
pip install -r backend/requirements.txt
```

Crie as tabelas (o `sed` retira o `CREATE DATABASE` e o `USE`, porque lá o banco já existe com outro nome;
mantenha as aspas simples por causa do `$`):

```bash
sed -e '/^CREATE DATABASE/,/;/d' -e '/^USE /d' database/schema.sql | mysql --default-character-set=utf8mb4 -u USUARIO -h HOST -p 'USUARIO$barbearia'
```

## 3. Configuração

O `.env` não vai para o GitHub; crie um novo no servidor:

```bash
cp backend/.env.example backend/.env
python -c "import secrets; print(secrets.token_hex(32))"
nano backend/.env
```

| Variável | Valor |
|---|---|
| `SECRET_KEY` | a chave gerada acima (não reaproveite a do seu computador) |
| `COOKIE_SEGURO` | `1` |
| `DB_HOST` / `DB_USER` / `DB_PASSWORD` | os dados da aba **Databases** |
| `DB_NAME` | `USUARIO$barbearia` |
| `CORS_ORIGINS` | vazio |
| `BARBEIRO_WHATSAPP`, `HORARIOS_ATENDIMENTO`, `ENDERECO`... | os dados reais da barbearia |

Crie o login do barbeiro:

```bash
cd backend && python create_admin.py
```

## 4. Site

1. Aba **Web** → **Add a new web app** → **Manual configuration** → a mesma versão do Python (3.13).
2. Em **Virtualenv**, informe `barbearia`.
3. Abra o **WSGI configuration file**, apague o conteúdo e cole:

   ```python
   import sys

   path = "/home/USUARIO/Agendamento_BarbeariaFioNobre/backend"
   if path not in sys.path:
       sys.path.insert(0, path)

   from app import app as application
   ```
4. Ligue **Force HTTPS** e clique em **Reload**. Com domínio próprio, configure o HTTPS dele antes.

## 5. Conferir

- No celular, fora do Wi-Fi de casa: os serviços aparecem e um pedido de teste é aceito.
- O horário do pedido no painel é o de Brasília.
- `/admin` pede login.
- Cancele o pedido de teste.

Se der erro, veja o **Error log** na aba **Web**.

## Atualizar depois

```bash
cd ~/Agendamento_BarbeariaFioNobre && git pull
workon barbearia && pip install -r backend/requirements.txt
```

Se houver uma migração nova em `database/`, rode-a com o mesmo `sed` do passo 2. Depois, **Reload** na aba **Web**.
