"""Rotas do painel do barbeiro (protegidas por login)."""
from flask import Blueprint, jsonify, request

from relogio import agora
from routes.public_routes import _parse_mes
from services import agendamento_service as ags
from services import auth_service as auth
from services import whatsapp_service as wpp

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


def _com_link(ag: dict) -> dict:
    item = ags.serializar(ag)
    item["whatsapp"] = wpp.pacote_para_cliente(ag, wpp.mensagem_por_status(ag))
    item["whatsapp_url"] = item["whatsapp"]["url"]
    return item


def _resposta_acao(mensagem: str, ag: dict, texto_whatsapp: str, **extra) -> dict:
    """Resposta padrão de confirmar/cancelar/remarcar, com a mensagem editável."""
    whatsapp = wpp.pacote_para_cliente(ag, texto_whatsapp)
    return {
        "mensagem": mensagem,
        "agendamento": ags.serializar(ag),
        "whatsapp": whatsapp,
        "whatsapp_url": whatsapp["url"],
        **extra,
    }


# ---------------------------------------------------------------------
# Autenticação
# ---------------------------------------------------------------------
@admin_bp.post("/login")
def login():
    dados = request.get_json(silent=True) or {}
    admin = auth.verificar_credenciais(dados.get("usuario", ""), dados.get("senha", ""))
    if not admin:
        return jsonify({"erro": "Usuário ou senha incorretos."}), 401
    auth.iniciar_sessao(admin)
    return jsonify({"usuario": admin["usuario"]})


@admin_bp.post("/logout")
def logout():
    auth.encerrar_sessao()
    return jsonify({"ok": True})


@admin_bp.get("/me")
@auth.login_obrigatorio
def me():
    return jsonify(auth.admin_logado())


# ---------------------------------------------------------------------
# Agendamentos
# ---------------------------------------------------------------------
@admin_bp.get("/pendentes")
@auth.login_obrigatorio
def pendentes():
    return jsonify({"total": ags.contar_pendentes(), "ultimo_id": ags.ultimo_pedido_id()})


@admin_bp.get("/agendamentos")
@auth.login_obrigatorio
def agendamentos_do_mes():
    mes_txt = request.args.get("mes") or agora().strftime("%Y-%m")
    ano, mes = _parse_mes(mes_txt)

    por_dia: dict[str, list] = {}
    for ag in ags.listar_mes(ano, mes):
        por_dia.setdefault(ag["data"].isoformat(), []).append(_com_link(ag))

    return jsonify(
        {
            "mes": f"{ano:04d}-{mes:02d}",
            "pendentes_total": ags.contar_pendentes(),
            "ultimo_id": ags.ultimo_pedido_id(),
            "dias": [{"data": d, "agendamentos": lista} for d, lista in por_dia.items()],
        }
    )


@admin_bp.patch("/agendamentos/<int:ag_id>/confirmar")
@auth.login_obrigatorio
def confirmar(ag_id: int):
    ag = ags.alterar_status(ag_id, "confirmado")
    return jsonify(_resposta_acao("Agendamento confirmado.", ag, wpp.mensagem_confirmacao(ag)))


@admin_bp.patch("/agendamentos/<int:ag_id>/cancelar")
@auth.login_obrigatorio
def cancelar(ag_id: int):
    ag = ags.alterar_status(ag_id, "cancelado")
    return jsonify(
        _resposta_acao("Agendamento cancelado. O horário foi liberado.", ag, wpp.mensagem_cancelamento(ag))
    )


@admin_bp.patch("/agendamentos/<int:ag_id>/remarcar")
@auth.login_obrigatorio
def remarcar(ag_id: int):
    dados = request.get_json(silent=True) or {}
    ag, data_antiga, hora_antiga = ags.remarcar(ag_id, dados.get("data"), dados.get("hora"))
    return jsonify(
        _resposta_acao(
            "Agendamento remarcado. O horário antigo foi liberado.",
            ag,
            wpp.mensagem_remarcacao(ag, data_antiga, hora_antiga),
            anterior={"data": data_antiga.isoformat(), "hora": hora_antiga.strftime("%H:%M")},
        )
    )
