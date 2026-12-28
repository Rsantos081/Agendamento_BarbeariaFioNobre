"""Regras de negócio de agendamento: slots, disponibilidade, criação e status."""
import calendar
from datetime import date, datetime, time, timedelta

import pymysql
from flask import current_app

from db import get_db
from relogio import agora

STATUS_ATIVOS = ("pendente", "confirmado")
MSG_EXPIRADO = "Esse pedido expirou e o horário foi liberado. Combine um novo horário com o cliente."

# Códigos de erro do MySQL
ER_DUP_ENTRY = 1062
ER_LOCK_DEADLOCK = 1213
ER_LOCK_WAIT_TIMEOUT = 1205


# ---------------------------------------------------------------------
# Exceções de negócio (as rotas convertem em respostas HTTP)
# ---------------------------------------------------------------------
class ErroNegocio(Exception):
    status_http = 400

    def __init__(self, mensagem: str):
        super().__init__(mensagem)
        self.mensagem = mensagem


class ErroValidacao(ErroNegocio):
    status_http = 400


class NaoEncontrado(ErroNegocio):
    status_http = 404


class ConflitoHorario(ErroNegocio):
    status_http = 409


class LimiteAtingido(ErroNegocio):
    status_http = 429


# ---------------------------------------------------------------------
# Utilitários
# ---------------------------------------------------------------------
def _para_time(valor) -> time:
    """PyMySQL devolve colunas TIME como timedelta; converte para time."""
    if isinstance(valor, time):
        return valor
    total = int(valor.total_seconds())
    return time(total // 3600, (total % 3600) // 60)


def _normalizar_linha(ag: dict) -> dict:
    ag["hora"] = _para_time(ag["hora"])
    return ag


def serializar(ag: dict) -> dict:
    """Converte um agendamento do banco para JSON."""
    return {
        "id": ag["id"],
        "cliente_nome": ag["cliente_nome"],
        "cliente_whatsapp": ag["cliente_whatsapp"],
        "servico_id": ag["servico_id"],
        "servico_nome": ag["servico_nome"],
        "servico_preco": float(ag["servico_preco"]),
        "data": ag["data"].isoformat(),
        "hora": ag["hora"].strftime("%H:%M"),
        "status": ag["status"],
        "criado_em": ag["criado_em"].isoformat(sep=" ", timespec="minutes"),
        "expira_em": (
            _expira_em(ag).isoformat(sep=" ", timespec="minutes") if ag["status"] == "pendente" else None
        ),
    }


def parse_data(texto: str) -> date:
    try:
        return datetime.strptime(texto, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        raise ErroValidacao("Data inválida. Use o formato AAAA-MM-DD.")


def parse_hora(texto: str) -> time:
    try:
        return datetime.strptime(texto, "%H:%M").time()
    except (TypeError, ValueError):
        raise ErroValidacao("Horário inválido. Use o formato HH:MM.")


# ---------------------------------------------------------------------
# Serviços
# ---------------------------------------------------------------------
# categoria: 'avulso' (agendável), 'adicional' (pedido na hora, junto de outro serviço)
#            'mensal' (plano mensalista, contratado pelo WhatsApp)
# dias_semana: "1,2,3" (0=segunda ... 6=domingo) limita os dias do serviço; NULL = todos os dias abertos.
def _parse_dias(texto) -> set[int] | None:
    if not texto:
        return None
    return {int(d) for d in str(texto).split(",") if d.strip()}


def listar_servicos() -> list[dict]:
    from services.whatsapp_service import link_interesse_plano

    with get_db().cursor() as cur:
        cur.execute(
            "SELECT id, nome, descricao, badge, preco, duracao_min, categoria, dias_semana "
            "FROM servicos WHERE ativo = 1 ORDER BY ordem, preco, id"
        )
        servicos = []
        for s in cur.fetchall():
            dias = _parse_dias(s["dias_semana"])
            item = {
                "id": s["id"],
                "nome": s["nome"],
                "descricao": s["descricao"],
                "badge": s["badge"],
                "preco": float(s["preco"]),
                "duracao_min": s["duracao_min"],
                "categoria": s["categoria"],
                "dias_semana": sorted(dias) if dias else None,
                "agendavel": s["categoria"] == "avulso",
            }
            if s["categoria"] == "mensal":
                item["whatsapp_url"] = link_interesse_plano(s["nome"], float(s["preco"]))
            servicos.append(item)
        return servicos


def _buscar_servico(servico_id) -> dict:
    with get_db().cursor() as cur:
        cur.execute(
            "SELECT id, nome, categoria, dias_semana FROM servicos WHERE id = %s AND ativo = 1",
            (servico_id,),
        )
        servico = cur.fetchone()
    if not servico:
        raise ErroValidacao("Serviço inválido.")
    if servico["categoria"] != "avulso":
        raise ErroValidacao("Esse serviço não é agendado pelo site. Fale com a barbearia pelo WhatsApp.")
    servico["dias"] = _parse_dias(servico["dias_semana"])
    return servico


def _servico_opcional(servico_id) -> dict | None:
    """Para as consultas de disponibilidade: serviço informado (opcional) ou None."""
    if servico_id in (None, ""):
        return None
    return _buscar_servico(servico_id)


def servico_atende_no_dia(servico: dict | None, d: date) -> bool:
    return servico is None or servico["dias"] is None or d.weekday() in servico["dias"]


# ---------------------------------------------------------------------
# Slots e disponibilidade
# ---------------------------------------------------------------------
def dia_aberto(d: date) -> bool:
    return d.weekday() in current_app.config["HORARIOS_SEMANA"]


def gerar_slots(d: date) -> list[time]:
    """Horários de início possíveis num dia de funcionamento (expediente próprio de cada dia)."""
    cfg = current_app.config
    expediente = cfg["HORARIOS_SEMANA"].get(d.weekday())
    if not expediente:
        return []
    abertura, fechamento = expediente
    duracao = timedelta(minutes=cfg["DURACAO_SLOT_MIN"])
    atual = datetime.combine(d, abertura)
    fim = datetime.combine(d, fechamento)
    slots = []
    while atual + duracao <= fim:
        slots.append(atual.time())
        atual += duracao
    return slots


def _slot_no_passado(d: date, h: time) -> bool:
    return datetime.combine(d, h) <= agora()


def _data_dentro_do_limite(d: date) -> bool:
    hoje = agora().date()
    return hoje <= d <= hoje + timedelta(days=current_app.config["DIAS_ANTECEDENCIA_MAX"])


def disponibilidade_dia(d: date, servico_id=None) -> dict:
    """Retorna cada slot do dia com status: livre | pendente | ocupado | indisponivel.

    Com servico_id, o dia fica fechado se o serviço não é atendido nesse dia da semana.
    """
    expirar_pendentes()
    servico = _servico_opcional(servico_id)
    disponivel = _data_dentro_do_limite(d) and servico_atende_no_dia(servico, d)
    slots = gerar_slots(d) if disponivel else []

    with get_db().cursor() as cur:
        cur.execute(
            "SELECT hora, status FROM agendamentos WHERE data = %s AND slot_ativo = 1",
            (d,),
        )
        ativos = {_para_time(r["hora"]): r["status"] for r in cur.fetchall()}

    resultado = []
    for h in slots:
        if h in ativos:
            status = "pendente" if ativos[h] == "pendente" else "ocupado"
        elif _slot_no_passado(d, h):
            status = "indisponivel"
        else:
            status = "livre"
        resultado.append({"hora": h.strftime("%H:%M"), "status": status})

    return {"data": d.isoformat(), "aberto": bool(slots), "horarios": resultado}


def disponibilidade_mes(ano: int, mes: int, servico_id=None) -> dict:
    """Resumo por dia do mês (para colorir o calendário do cliente)."""
    expirar_pendentes()
    servico = _servico_opcional(servico_id)
    _, ultimo = calendar.monthrange(ano, mes)
    inicio, fim = date(ano, mes, 1), date(ano, mes, ultimo)

    with get_db().cursor() as cur:
        cur.execute(
            "SELECT data, hora FROM agendamentos WHERE data BETWEEN %s AND %s AND slot_ativo = 1",
            (inicio, fim),
        )
        ocupados = {(r["data"], _para_time(r["hora"])) for r in cur.fetchall()}

    dias = []
    for n in range(1, ultimo + 1):
        d = date(ano, mes, n)
        disponivel = _data_dentro_do_limite(d) and servico_atende_no_dia(servico, d)
        slots = gerar_slots(d) if disponivel else []
        futuros = [h for h in slots if not _slot_no_passado(d, h)]
        # Só desconta reservas de horários que ainda vão acontecer
        livres = sum((d, h) not in ocupados for h in futuros)
        dias.append({"data": d.isoformat(), "aberto": bool(futuros), "livres": livres})
    return {"ano": ano, "mes": mes, "dias": dias}


# ---------------------------------------------------------------------
# Expiração dos pedidos pendentes
# ---------------------------------------------------------------------
# Não há tarefa agendada: os vencidos são liberados sempre que a agenda é consultada ou alterada.
# O prazo conta de atualizado_em, que num pendente só muda ao remarcar (a remarcação renova o prazo).
# Só as horas de expediente contam: um pedido feito à noite ou em dia fechado não vence antes de
# o barbeiro ter a chance de ver.
def _expira_em(ag: dict) -> datetime:
    """Prazo do pedido: PENDENTE_EXPIRA_HORAS de expediente ou o horário marcado, o que vier antes."""
    cfg = current_app.config
    horario_marcado = datetime.combine(ag["data"], ag["hora"])
    restante = timedelta(hours=cfg["PENDENTE_EXPIRA_HORAS"])
    inicio = ag["atualizado_em"]
    dia = inicio.date()
    while dia <= ag["data"]:
        expediente = cfg["HORARIOS_SEMANA"].get(dia.weekday())
        if expediente:
            abre, fecha = (datetime.combine(dia, h) for h in expediente)
            abre = max(abre, inicio)  # no dia do pedido, conta só a partir dele
            if abre < fecha:
                if restante <= fecha - abre:
                    return min(abre + restante, horario_marcado)
                restante -= fecha - abre
        dia += timedelta(days=1)
    return horario_marcado


def expirar_pendentes() -> None:
    momento = agora()
    db = get_db()
    try:
        with db.cursor() as cur:
            # Consulta sem travar nada; o UPDATE só toca nas linhas vencidas
            cur.execute("SELECT id, data, hora, atualizado_em FROM agendamentos WHERE status = 'pendente' ORDER BY id")
            vencidos = [
                (ag["id"], ag["atualizado_em"])
                for ag in map(_normalizar_linha, cur.fetchall())
                if _expira_em(ag) <= momento
            ]
            if vencidos:
                # Confere atualizado_em de novo: se foi remarcado nesse meio-tempo, o prazo renovou
                cur.execute(
                    "UPDATE agendamentos SET status = 'expirado' "
                    "WHERE status = 'pendente' AND (id, atualizado_em) IN %s",
                    (vencidos,),
                )
        db.commit()
    except pymysql.err.OperationalError as exc:
        db.rollback()
        if not _erro_de_concorrencia(exc):
            raise  # em disputa com outra requisição, a próxima consulta expira


# ---------------------------------------------------------------------
# Consulta de agendamentos
# ---------------------------------------------------------------------
_SELECT_AGENDAMENTO = """
    SELECT a.id, a.cliente_nome, a.cliente_whatsapp, a.servico_id, a.data, a.hora,
           a.status, a.criado_em, a.atualizado_em, s.nome AS servico_nome, s.preco AS servico_preco
      FROM agendamentos a
      JOIN servicos s ON s.id = a.servico_id
"""


def buscar_agendamento(ag_id: int, cur=None) -> dict:
    def _consulta(c):
        c.execute(_SELECT_AGENDAMENTO + " WHERE a.id = %s", (ag_id,))
        return c.fetchone()

    if cur is not None:
        ag = _consulta(cur)
    else:
        with get_db().cursor() as c:
            ag = _consulta(c)
    if not ag:
        raise NaoEncontrado("Agendamento não encontrado.")
    return _normalizar_linha(ag)


def listar_mes(ano: int, mes: int) -> list[dict]:
    expirar_pendentes()
    _, ultimo = calendar.monthrange(ano, mes)
    with get_db().cursor() as cur:
        cur.execute(
            _SELECT_AGENDAMENTO + " WHERE a.data BETWEEN %s AND %s ORDER BY a.data, a.hora, a.id",
            (date(ano, mes, 1), date(ano, mes, ultimo)),
        )
        return [_normalizar_linha(r) for r in cur.fetchall()]


def ultimo_pedido_id() -> int:
    """Id do pedido mais recente (o painel compara para avisar que chegou pedido novo)."""
    with get_db().cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(id), 0) AS id FROM agendamentos")
        return cur.fetchone()["id"]


def contar_pendentes() -> int:
    expirar_pendentes()
    with get_db().cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM agendamentos WHERE status = 'pendente'")
        return cur.fetchone()["total"]


# ---------------------------------------------------------------------
# Validação comum de slot (criação e remarcação)
# ---------------------------------------------------------------------
def _validar_slot(d: date, h: time) -> None:
    if not _data_dentro_do_limite(d):
        raise ErroValidacao("Data fora do período permitido para agendamento.")
    if h not in gerar_slots(d):
        raise ErroValidacao("Horário não disponível para esse dia.")
    if _slot_no_passado(d, h):
        raise ErroValidacao("Esse horário já passou.")


def _erro_de_concorrencia(exc: Exception) -> bool:
    codigo = exc.args[0] if exc.args else None
    return codigo in (ER_DUP_ENTRY, ER_LOCK_DEADLOCK, ER_LOCK_WAIT_TIMEOUT)


def _verificar_limite_telefone(cur, whatsapp: str) -> None:
    maximo = current_app.config["MAX_AGENDAMENTOS_POR_TELEFONE"]
    cur.execute(
        "SELECT COUNT(*) AS total FROM agendamentos "
        "WHERE cliente_whatsapp = %s AND slot_ativo = 1 AND TIMESTAMP(data, hora) > %s",
        (whatsapp, agora()),
    )
    if cur.fetchone()["total"] >= maximo:
        raise LimiteAtingido(
            f"Esse WhatsApp já atingiu o limite de agendamentos ativos ({maximo}). "
            "Para marcar outro ou mudar um horário, fale com a barbearia."
        )


# ---------------------------------------------------------------------
# Criação (com controle de concorrência)
# ---------------------------------------------------------------------
def criar_agendamento(nome: str, whatsapp: str, servico_id, data_txt: str, hora_txt: str) -> dict:
    from services.whatsapp_service import normalizar_telefone, telefone_valido

    # ---- validações de entrada ----
    nome = (nome or "").strip()
    if not 2 <= len(nome) <= 100:
        raise ErroValidacao("Informe seu nome (2 a 100 caracteres).")
    if not telefone_valido(whatsapp):
        raise ErroValidacao("Informe um WhatsApp válido com DDD. Ex.: (11) 99999-8888.")
    whatsapp = normalizar_telefone(whatsapp)

    d = parse_data(data_txt)
    h = parse_hora(hora_txt)
    servico = _buscar_servico(servico_id)
    if not servico_atende_no_dia(servico, d):
        raise ErroValidacao(f"O serviço \"{servico['nome']}\" não é atendido nesse dia. Escolha outra data.")
    _validar_slot(d, h)

    expirar_pendentes()

    # ---- transação: confere o limite e o slot, e insere ----
    db = get_db()
    trava_telefone = f"agendamento_tel_{whatsapp}"
    try:
        # Um pedido por vez para o mesmo telefone: pedidos simultâneos não furam o limite.
        # (Se a requisição cair no meio, o MySQL solta a trava ao fechar a conexão.)
        with db.cursor() as cur:
            cur.execute("SELECT GET_LOCK(%s, 10) AS ok", (trava_telefone,))
            if cur.fetchone()["ok"] != 1:
                raise LimiteAtingido("Já estamos processando um pedido seu. Tente de novo em instantes.")
        db.begin()
        with db.cursor() as cur:
            _verificar_limite_telefone(cur, whatsapp)
            # Sem FOR UPDATE: num horário livre ele travaria também os vizinhos, e pedidos
            # simultâneos para horários diferentes receberiam um falso "já reservado"
            cur.execute(
                "SELECT id FROM agendamentos WHERE data = %s AND hora = %s AND slot_ativo = 1",
                (d, h),
            )
            if cur.fetchone():
                raise ConflitoHorario("Esse horário acabou de ser reservado. Escolha outro.")

            # O índice UNIQUE uq_slot_ativo é a garantia final contra corrida
            cur.execute(
                "INSERT INTO agendamentos (cliente_nome, cliente_whatsapp, servico_id, data, hora, status) "
                "VALUES (%s, %s, %s, %s, %s, 'pendente')",
                (nome, whatsapp, servico["id"], d, h),
            )
            novo_id = cur.lastrowid
            ag = buscar_agendamento(novo_id, cur)
        db.commit()
        return ag
    except (pymysql.err.IntegrityError, pymysql.err.OperationalError) as exc:
        db.rollback()
        if _erro_de_concorrencia(exc):
            raise ConflitoHorario("Esse horário acabou de ser reservado. Escolha outro.")
        raise
    except Exception:
        db.rollback()
        raise
    finally:
        if db.open:
            with db.cursor() as cur:
                cur.execute("SELECT RELEASE_LOCK(%s)", (trava_telefone,))


# ---------------------------------------------------------------------
# Mudança de status (painel do barbeiro)
# ---------------------------------------------------------------------
_TRANSICOES = {
    "confirmado": ("pendente",),
    "cancelado": ("pendente", "confirmado"),
}


def alterar_status(ag_id: int, novo_status: str) -> dict:
    if novo_status not in _TRANSICOES:
        raise ErroValidacao("Status inválido.")

    expirar_pendentes()
    db = get_db()
    try:
        db.begin()
        with db.cursor() as cur:
            cur.execute("SELECT status FROM agendamentos WHERE id = %s FOR UPDATE", (ag_id,))
            linha = cur.fetchone()
            if not linha:
                raise NaoEncontrado("Agendamento não encontrado.")
            if linha["status"] == "expirado":
                raise ErroValidacao(MSG_EXPIRADO)
            if linha["status"] not in _TRANSICOES[novo_status]:
                raise ErroValidacao(
                    f"Não é possível mudar de '{linha['status']}' para '{novo_status}'."
                )
            # Ao cancelar, slot_ativo vira NULL e o horário é liberado automaticamente
            cur.execute("UPDATE agendamentos SET status = %s WHERE id = %s", (novo_status, ag_id))
            ag = buscar_agendamento(ag_id, cur)
        db.commit()
        return ag
    except Exception:
        db.rollback()
        raise


# ---------------------------------------------------------------------
# Remarcação (painel do barbeiro)
# ---------------------------------------------------------------------
def remarcar(ag_id: int, data_txt: str, hora_txt: str) -> tuple[dict, date, time]:
    """Move um agendamento ativo para outro dia/horário, mantendo o status.

    Retorna (agendamento_atualizado, data_antiga, hora_antiga).
    O horário antigo é liberado automaticamente; o novo fica bloqueado.
    """
    nova_data = parse_data(data_txt)
    nova_hora = parse_hora(hora_txt)
    _validar_slot(nova_data, nova_hora)

    expirar_pendentes()
    db = get_db()
    try:
        db.begin()
        with db.cursor() as cur:
            cur.execute(
                "SELECT status, data, hora FROM agendamentos WHERE id = %s FOR UPDATE", (ag_id,)
            )
            atual = cur.fetchone()
            if not atual:
                raise NaoEncontrado("Agendamento não encontrado.")
            if atual["status"] == "expirado":
                raise ErroValidacao(MSG_EXPIRADO)
            if atual["status"] not in STATUS_ATIVOS:
                raise ErroValidacao("Só é possível remarcar agendamentos pendentes ou confirmados.")

            data_antiga, hora_antiga = atual["data"], _para_time(atual["hora"])
            if (data_antiga, hora_antiga) == (nova_data, nova_hora):
                raise ErroValidacao("Escolha um dia ou horário diferente do atual.")

            # Verifica se o destino está livre (o UNIQUE garante contra corrida)
            cur.execute(
                "SELECT id FROM agendamentos "
                "WHERE data = %s AND hora = %s AND slot_ativo = 1 AND id <> %s",
                (nova_data, nova_hora, ag_id),
            )
            if cur.fetchone():
                raise ConflitoHorario("Esse horário já está reservado. Escolha outro.")

            cur.execute(
                "UPDATE agendamentos SET data = %s, hora = %s WHERE id = %s",
                (nova_data, nova_hora, ag_id),
            )
            ag = buscar_agendamento(ag_id, cur)
        db.commit()
        return ag, data_antiga, hora_antiga
    except (pymysql.err.IntegrityError, pymysql.err.OperationalError) as exc:
        db.rollback()
        if _erro_de_concorrencia(exc):
            raise ConflitoHorario("Esse horário acabou de ser reservado. Escolha outro.")
        raise
    except Exception:
        db.rollback()
        raise