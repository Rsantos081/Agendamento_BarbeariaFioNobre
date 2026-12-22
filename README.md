# ✂ Sistema de Agendamento — Fio Nobre

Sistema web de agendamento com duas interfaces:

- **Área do cliente** (`/`): escolhe serviço, data e horário, informa nome e WhatsApp e envia o pedido.
- **Painel do barbeiro** (`/admin`): login protegido, alerta de novos pedidos, visão mensal, confirmar/recusar.

As notificações usam **links `wa.me` com mensagem pré-preenchida** (sem API paga), montados pelo backend.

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

## Configuração (`backend/.env`)

| Variável | Exemplo | Descrição |
|---|---|---|
| `BARBEIRO_WHATSAPP` | `5511999998888` | DDI + DDD + número, só dígitos |
| `HORARIOS_ATENDIMENTO` | `1-5=09:00-18:30;6=09:00-12:00` | Expediente por dia (0=segunda … 6=domingo); dias fora da lista ficam fechados |
| `DURACAO_SLOT_MIN` | `45` | Duração de cada horário |
| `DIAS_ANTECEDENCIA_MAX` | `60` | Até quantos dias à frente pode agendar |
| `CORS_ORIGINS` | `http://127.0.0.1:5500` | Origens permitidas (separadas por vírgula) |
| `ENDERECO` | `Rua X, 123 - Centro, Cidade - UF` | Vira link para o Google Maps no rodapé |
| `FORMAS_PAGAMENTO` | `Dinheiro,Cartão de Crédito,Cartão de Débito,Pix` | Separadas por vírgula |
| `INSTAGRAM_URL` / `FACEBOOK_URL` / `TIKTOK_URL` | `https://www.instagram.com/...` | Vazio = ícone escondido |

**Logo dos cards de serviço:** edite a constante `LOGO_URL` no topo de `frontend/js/cliente.js`.
Enquanto não houver URL (ou se a imagem falhar), aparece um ícone de tesoura.

**Cores:** personalize os cards e o rodapé pelas variáveis `--corte-*` e `--rodape-*` em `:root` (`frontend/css/style.css`).

**Serviços:** nome, descrição, selo (`badge`), preço e tempo (`duracao_min`) ficam na tabela `servicos`.
Bancos criados antes dessa versão precisam rodar `database/migracao_001_detalhes_servicos.sql` uma vez.

**Tabela de preços (migração 002):** bancos já existentes devem rodar `database/migracao_002_tabela_precos.sql` uma vez. Ela desativa os serviços antigos (sem apagar, para manter o histórico) e cadastra os novos. Cada serviço tem uma `categoria` (`avulso` = agendável, `adicional` = pedido no atendimento, `mensal` = plano contratado pelo WhatsApp) e, opcionalmente, `dias_semana` (ex.: `1,2,3` = terça a quinta): o calendário do cliente só libera esses dias.

## API REST

**Pública**

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/servicos` | Lista serviços (nome, descrição, selo, preço, tempo) |
| GET | `/api/estabelecimento` | Endereço + link do Maps, atendimento, pagamentos, redes sociais, contato (wa.me e tel:) |
| GET | `/api/disponibilidade/mes?mes=AAAA-MM` | Resumo do mês (dias abertos / vagas) |
| GET | `/api/disponibilidade?data=AAAA-MM-DD` | Horários do dia: `livre`, `pendente`, `ocupado`, `indisponivel` |
| POST | `/api/agendamentos` | Cria pedido **pendente**. `201` com `whatsapp_url` ou **`409 Conflict`** se o horário já estiver reservado |

Corpo do POST: `{"nome", "whatsapp", "servico_id", "data": "AAAA-MM-DD", "hora": "HH:MM"}`

**Admin** (exige login; `401` sem sessão)

| Método | Rota | Descrição |
|---|---|---|
| POST | `/api/admin/login` / `/api/admin/logout` | Sessão |
| GET | `/api/admin/me` | Usuário logado |
| GET | `/api/admin/pendentes` | Total de pendentes (badge) |
| GET | `/api/admin/agendamentos?mes=AAAA-MM` | Agendamentos do mês agrupados por dia, cada um com `whatsapp_url` |
| PATCH | `/api/admin/agendamentos/<id>/confirmar` | Pendente → confirmado; retorna `whatsapp_url` de confirmação |
| PATCH | `/api/admin/agendamentos/<id>/cancelar` | Pendente/confirmado → cancelado; libera o horário; retorna `whatsapp_url` de aviso |

## Como funciona a trava de horário

A tabela `agendamentos` tem a coluna gerada `slot_ativo` (= `1` se `pendente`/`confirmado`, `NULL` se `cancelado`)
e o índice **`UNIQUE (data, hora, slot_ativo)`**:

- Só pode existir **um** agendamento ativo por data+horário — garantido pelo próprio MySQL, mesmo com
  pedidos simultâneos. O `POST` também roda em transação com `SELECT … FOR UPDATE`; qualquer colisão
  (duplicidade ou deadlock) vira **409 Conflict**.
- Ao recusar/cancelar, `slot_ativo` vira `NULL` e o horário fica **livre automaticamente**.

## Observações

- Cada agendamento ocupa **um slot** de `DURACAO_SLOT_MIN` minutos, independentemente do serviço.
- O pedido pendente fica reservado até o barbeiro confirmar ou recusar (não expira sozinho).
- O painel verifica novos pedidos a cada 20 s (badge pulsante, aviso na tela e contador na aba).
