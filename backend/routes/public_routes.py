"""Rotas públicas (área do cliente)."""
from flask import Blueprint, jsonify, request

from services import agendamento_service as ags
from services import estabelecimento_service as est
from services import whatsapp_service as wpp

public_bp = Blueprint("public", __name__, url_prefix="/api")


def _parse_mes(texto: str) -> tuple[int, int]:
    try:
        ano, mes = (int(p) for p in texto.split("-"))
        if not 1 <= mes <= 12:
            raise ValueError
        return ano, mes
    except (AttributeError, ValueError):
        raise ags.ErroValidacao("Mês inválido. Use o formato AAAA-MM.")


@public_bp.get("/servicos")
def listar_servicos():
    return jsonify(ags.listar_servicos())


@public_bp.get("/estabelecimento")
def estabelecimento():
    return jsonify(est.dados_estabelecimento())


@public_bp.get("/disponibilidade/mes")
def disponibilidade_mes():
    ano, mes = _parse_mes(request.args.get("mes", ""))
    return jsonify(ags.disponibilidade_mes(ano, mes, request.args.get("servico_id")))


@public_bp.get("/disponibilidade")
def disponibilidade_dia():
    d = ags.parse_data(request.args.get("data"))
    return jsonify(ags.disponibilidade_dia(d, request.args.get("servico_id")))


@public_bp.post("/agendamentos")
def criar_agendamento():
    dados = request.get_json(silent=True) or {}
    ag = ags.criar_agendamento(
        nome=dados.get("nome"),
        whatsapp=dados.get("whatsapp"),
        servico_id=dados.get("servico_id"),
        data_txt=dados.get("data"),
        hora_txt=dados.get("hora"),
    )
    return (
        jsonify(
            {
                "mensagem": "Pedido enviado! Aguardando confirmação do barbeiro.",
                "agendamento": ags.serializar(ag),
                "whatsapp_url": wpp.link_novo_pedido_para_barbeiro(ag),
            }
        ),
        201,
    )
