# Sistema de Agendamento — Fio Nobre

Sistema web de agendamento com duas interfaces:

- **Área do cliente** (`/`): escolhe serviço, data e horário, informa nome e WhatsApp e envia o pedido.
- **Painel do barbeiro** (`/admin`): login protegido, alerta de novos pedidos, visão mensal, confirmar/recusar.

As notificações usam **links `wa.me` com mensagem pré-preenchida** (sem API paga), montados pelo backend.

## Como funciona

Pense numa agenda de papel no balcão da barbearia, só que na internet: o cliente vê os horários livres
e pede o dele pelo celular, e o barbeiro só precisa dizer "sim" ou "não".

**Para o cliente**

1. Abre o link da barbearia no celular. Não precisa instalar nada nem criar conta.
2. Escolhe o serviço, por exemplo corte e barba, já vendo o preço.
3. Escolhe o dia e um dos horários livres.
4. Informa o nome e o WhatsApp e envia o pedido.

O horário fica guardado para ele enquanto o barbeiro não responde.

**Para o barbeiro**

1. Entra no painel, que é só dele e tem senha.
2. Vê os pedidos que chegaram e escolhe: confirmar, recusar ou mudar o horário.
3. O sistema já deixa a mensagem para o cliente escrita. É só conferir e enviar pelo WhatsApp.

**O que o sistema cuida sozinho**

- **Dois clientes nunca ficam com o mesmo horário.** Se os dois tentarem juntos, só o primeiro consegue, e o outro é avisado para escolher um novo.
- **Pedido sem resposta não prende a agenda.** Se o barbeiro não confirmar em até 2 horas de barbearia aberta, ou até chegar a hora marcada, o horário volta a ficar livre.
- **Só aparecem os dias e horários em que a barbearia atende.**

Daqui para baixo, o conteúdo é técnico, para quem vai instalar ou mexer no sistema.

## Stack

| Camada | Tecnologia |
|---|---|
| Backend | Python + Flask (API REST, `routes/` + `services/`) |
| Banco | MySQL 8 (PyMySQL) |
| Frontend | HTML5, CSS3, JavaScript puro (`fetch()`) |
| Auth | Senha com hash (`werkzeug.security`) + sessão Flask (cookie HttpOnly) |
| CORS | Flask-CORS (origens configuráveis no `.env`) |

## Estrutura

```
backend/
  app.py                 Cria o app, CORS, handlers de erro, serve o frontend
  config.py              Lê o .env
  db.py                  Conexão MySQL por requisição
  relogio.py             Data e hora no fuso da barbearia
  create_admin.py        Cria/atualiza login do barbeiro
  routes/                Camada HTTP
  services/              Regras de negócio (agendamento, whatsapp, auth)
database/schema.sql      Tabelas + serviços iniciais
frontend/                index.html (cliente), admin/ (login + painel), css/, js/
```

## Como rodar

1. **Banco** — rode o schema no MySQL (cria o banco `barbearia`):
   ```
   mysql -u root -p < database/schema.sql
   ```
2. **Ambiente Python** (na pasta do projeto):
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r backend/requirements.txt
   ```
3. **Configuração** — copie `backend/.env.example` para `backend/.env` e ajuste senha do banco,
   WhatsApp do barbeiro, horários e dias de funcionamento.
4. **Criar o login do barbeiro**:
   ```
   cd backend
   python create_admin.py
   ```
5. **Subir o servidor**:
   ```
   python app.py
   ```
6. Acesse:
   - Cliente: http://127.0.0.1:5000
   - Painel:  http://127.0.0.1:5000/admin

> O Flask já serve o frontend. Se preferir rodar o frontend separado (ex.: Live Server na porta 5500),
> a API continua em `:5000` e o CORS libera as origens listadas em `CORS_ORIGINS`.

> Para colocar no ar, siga o [PUBLICAR.md](PUBLICAR.md).

## Configuração (`backend/.env`)

| Variável | Exemplo | Descrição |
|---|---|---|
| `SECRET_KEY` | 64 caracteres aleatórios | **Obrigatória** (mínimo de 32); sem ela o sistema não inicia |
| `COOKIE_SEGURO` | `1` | `1` no site publicado (HTTPS), `0` no computador |
| `LOGIN_MAX_FALHAS` / `LOGIN_BLOQUEIO_MIN` | `5` / `15` | Senhas erradas até bloquear / minutos de bloqueio |
| `DB_SSL` / `DB_SSL_CA` | `0` / vazio | `1` se o banco online exigir TLS / certificado do provedor |
| `FUSO_HORARIO` | `America/Sao_Paulo` | Fuso da barbearia |
| `MAX_AGENDAMENTOS_POR_TELEFONE` | `2` | Agendamentos ativos por WhatsApp |
| `PENDENTE_EXPIRA_HORAS` | `2` | Horas de expediente até um pedido não confirmado expirar |
| `BARBEIRO_WHATSAPP` | `5511999998888` | DDI + DDD + número, só dígitos |
| `HORARIOS_ATENDIMENTO` | `1-5=09:00-18:30;6=09:00-12:00` | Expediente por dia (0=segunda … 6=domingo); dias fora da lista ficam fechados |
| `DURACAO_SLOT_MIN` | `45` | Duração de cada horário |
| `DIAS_ANTECEDENCIA_MAX` | `60` | Até quantos dias à frente pode agendar |
| `CORS_ORIGINS` | `http://127.0.0.1:5500` | Origens permitidas (separadas por vírgula) |
| `ENDERECO` | `Rua X, 123 - Centro, Cidade - UF` | Vira link para o Google Maps no rodapé |
| `FORMAS_PAGAMENTO` | `Dinheiro,Cartão de Crédito,Cartão de Débito,Pix` | Separadas por vírgula |
| `INSTAGRAM_URL` | `https://www.instagram.com/...` | Vazio = ícone escondido |

**Logo dos cards de serviço:** edite a constante `LOGO_URL` no topo de `frontend/js/cliente.js`.
Enquanto não houver URL (ou se a imagem falhar), aparece um ícone de tesoura.

**Cores:** personalize os cards e o rodapé pelas variáveis `--corte-*` e `--rodape-*` em `:root` (`frontend/css/style.css`).

**Serviços:** nome, descrição, selo (`badge`), preço e tempo (`duracao_min`) ficam na tabela `servicos`.
Bancos criados antes dessa versão precisam rodar `database/migracao_001_detalhes_servicos.sql` uma vez.

**Tabela de preços (migração 002):** bancos já existentes devem rodar `database/migracao_002_tabela_precos.sql` uma vez. Ela desativa os serviços antigos (sem apagar, para manter o histórico) e cadastra os novos. Cada serviço tem uma `categoria` (`avulso` = agendável, `adicional` = pedido no atendimento, `mensal` = plano contratado pelo WhatsApp) e, opcionalmente, `dias_semana` (ex.: `1,2,3` = terça a quinta): o calendário do cliente só libera esses dias.

**Expiração e bloqueio de login (migração 003):** bancos já existentes devem rodar `database/migracao_003_expiracao_e_login.sql` uma vez, antes de abrir esta versão.

## API REST

**Pública**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/servicos` | Lista serviços (nome, descrição, selo, preço, tempo) |
| GET | `/api/estabelecimento` | Endereço + link do Maps, atendimento, pagamentos, redes sociais, contato (wa.me e tel:) |
| GET | `/api/disponibilidade/mes?mes=AAAA-MM` | Resumo do mês (dias abertos / vagas) |
| GET | `/api/disponibilidade?data=AAAA-MM-DD` | Horários do dia: `livre`, `pendente`, `ocupado`, `indisponivel` |
| POST | `/api/agendamentos` | Cria pedido **pendente**. `201` com `whatsapp_url` ou **`409 Conflict`** se o horário já estiver reservado; `429` se o telefone atingiu o limite |

Corpo do POST: `{"nome", "whatsapp", "servico_id", "data": "AAAA-MM-DD", "hora": "HH:MM"}`

**Admin** (exige login; `401` sem sessão)

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/admin/login` / `/api/admin/logout` | Sessão (login: `429` após muitas senhas erradas) |
| GET | `/api/admin/me` | Usuário logado |
| GET | `/api/admin/pendentes` | Total de pendentes (badge) e nº do último pedido |
| GET | `/api/admin/agendamentos?mes=AAAA-MM` | Agendamentos do mês agrupados por dia, cada um com `whatsapp_url` |
| PATCH | `/api/admin/agendamentos/<id>/confirmar` | Pendente → confirmado; retorna `whatsapp_url` de confirmação |
| PATCH | `/api/admin/agendamentos/<id>/cancelar` | Pendente/confirmado → cancelado; libera o horário; retorna `whatsapp_url` de aviso |

## Como funciona a trava de horário

A tabela `agendamentos` tem a coluna gerada `slot_ativo` (= `1` se `pendente`/`confirmado`, `NULL` se `cancelado` ou `expirado`)
e o índice **`UNIQUE (data, hora, slot_ativo)`**:

- Só pode existir **um** agendamento ativo por data+horário — garantido pelo próprio MySQL, mesmo com
  pedidos simultâneos. Qualquer colisão vira **409 Conflict**.
- Ao recusar, cancelar ou expirar, `slot_ativo` vira `NULL` e o horário fica **livre automaticamente**.

## Observações

- Cada agendamento ocupa **um slot** de `DURACAO_SLOT_MIN` minutos, independentemente do serviço.
- O pedido pendente expira em `PENDENTE_EXPIRA_HORAS` de expediente (noite e dias fechados não contam) ou quando chega o horário marcado, o que vier antes. Remarcar renova o prazo.
- O bloqueio de login vale por usuário. Rodar `create_admin.py` de novo desfaz o bloqueio.
- O painel verifica novos pedidos a cada 20 s (badge pulsante, aviso na tela e contador na aba).