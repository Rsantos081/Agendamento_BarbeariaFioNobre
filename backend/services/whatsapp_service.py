"""Geração centralizada dos links wa.me com mensagens padronizadas."""
import re
from datetime import date, time
from urllib.parse import quote

from flask import current_app


def normalizar_telefone(numero: str) -> str:
    """Mantém só dígitos e garante o DDI 55 (Brasil).

    Aceita '(11) 99999-8888', '11999998888', '+55 11 99999-8888' etc.
    """
    digitos = re.sub(r"\D", "", numero or "")
    if len(digitos) in (10, 11):  # DDD + número, sem DDI
        digitos = "55" + digitos
    return digitos


def telefone_valido(numero: str) -> bool:
    digitos = normalizar_telefone(numero)
    return digitos.startswith("55") and len(digitos) in (12, 13)


def _fmt_data(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _fmt_hora(h: time) -> str:
    return h.strftime("%H:%M")


def _link(numero: str, mensagem: str) -> str:
    return f"https://wa.me/{normalizar_telefone(numero)}?text={quote(mensagem)}"


# ---------------------------------------------------------------------
# Mensagens
# ---------------------------------------------------------------------
def link_novo_pedido_para_barbeiro(ag: dict) -> str:
    """Cliente -> barbeiro: envia os dados do agendamento solicitado."""
    msg = (
        f"Olá! Acabei de solicitar um agendamento pelo site da {current_app.config['BARBEARIA_NOME']}.\n\n"
        f"*Pedido nº {ag['id']}*\n"
        f"Nome: {ag['cliente_nome']}\n"
        f"WhatsApp: {ag['cliente_whatsapp']}\n"
        f"Serviço: {ag['servico_nome']}\n"
        f"Data: {_fmt_data(ag['data'])}\n"
        f"Horário: {_fmt_hora(ag['hora'])}\n\n"
        f"Aguardo a confirmação. Obrigado!"
    )
    return _link(current_app.config["BARBEIRO_WHATSAPP"], msg)


# ---------------------------------------------------------------------
# Mensagens barbeiro -> cliente (texto puro, editável no painel)
# ---------------------------------------------------------------------
def mensagem_confirmacao(ag: dict) -> str:
    """Agendamento confirmado."""
    return (
        f"Olá, {ag['cliente_nome']}! ✅\n\n"
        f"Seu agendamento na {current_app.config['BARBEARIA_NOME']} está *CONFIRMADO*.\n\n"
        f"Serviço: {ag['servico_nome']}\n"
        f"Data: {_fmt_data(ag['data'])}\n"
        f"Horário: {_fmt_hora(ag['hora'])}\n\n"
        f"Te esperamos! Caso não possa comparecer, avise com antecedência."
    )


def mensagem_cancelamento(ag: dict) -> str:
    """Horário recusado/cancelado."""
    return (
        f"Olá, {ag['cliente_nome']}.\n\n"
        f"Infelizmente não foi possível confirmar seu agendamento de "
        f"{ag['servico_nome']} em {_fmt_data(ag['data'])} às {_fmt_hora(ag['hora'])} "
        f"— o horário foi cancelado.\n\n"
        f"Por favor, escolha outra data e horário pelo nosso site. "
        f"Desculpe o transtorno!"
    )


def mensagem_expirado(ag: dict) -> str:
    """Pedido que venceu sem confirmação."""
    return (
        f"Olá, {ag['cliente_nome']}.\n\n"
        f"Seu pedido de {ag['servico_nome']} para {_fmt_data(ag['data'])} às {_fmt_hora(ag['hora'])} "
        f"expirou antes de ser confirmado, e o horário foi liberado.\n\n"
        f"Se ainda tiver interesse, escolha um novo horário pelo nosso site ou responda esta mensagem. "
        f"Desculpe o transtorno!"
    )


def mensagem_contato_pendente(ag: dict) -> str:
    """Contato sobre um pedido ainda pendente."""
    return (
        f"Olá, {ag['cliente_nome']}! Recebemos seu pedido de {ag['servico_nome']} "
        f"para {_fmt_data(ag['data'])} às {_fmt_hora(ag['hora'])}."
    )


def mensagem_remarcacao(ag: dict, data_antiga: date, hora_antiga: time) -> str:
    """Agendamento movido para outro dia/horário."""
    situacao = (
        "Seu horário continua *CONFIRMADO*. Te esperamos!"
        if ag["status"] == "confirmado"
        else "O novo horário está reservado e *aguardando confirmação*."
    )
    return (
        f"Olá, {ag['cliente_nome']}! 🔄\n\n"
        f"Seu agendamento na {current_app.config['BARBEARIA_NOME']} foi *REMARCADO*.\n\n"
        f"Serviço: {ag['servico_nome']}\n"
        f"Antes: {_fmt_data(data_antiga)} às {_fmt_hora(hora_antiga)}\n"
        f"*Agora: {_fmt_data(ag['data'])} às {_fmt_hora(ag['hora'])}*\n\n"
        f"{situacao}\n"
        f"Se o novo horário não for bom para você, é só responder esta mensagem."
    )


def mensagem_por_status(ag: dict) -> str:
    if ag["status"] == "confirmado":
        return mensagem_confirmacao(ag)
    if ag["status"] == "cancelado":
        return mensagem_cancelamento(ag)
    if ag["status"] == "expirado":
        return mensagem_expirado(ag)
    return mensagem_contato_pendente(ag)


def pacote(numero: str, mensagem: str) -> dict:
    """Número + texto padrão + link pronto. O painel usa o texto para o barbeiro editar."""
    return {
        "numero": normalizar_telefone(numero),
        "mensagem": mensagem,
        "url": _link(numero, mensagem),
    }


def pacote_para_cliente(ag: dict, mensagem: str) -> dict:
    return pacote(ag["cliente_whatsapp"], mensagem)


# Atalhos que devolvem só o link (compatibilidade)
def link_confirmacao_para_cliente(ag: dict) -> str:
    return _link(ag["cliente_whatsapp"], mensagem_confirmacao(ag))


def link_cancelamento_para_cliente(ag: dict) -> str:
    return _link(ag["cliente_whatsapp"], mensagem_cancelamento(ag))


def link_contato_pendente_para_cliente(ag: dict) -> str:
    return _link(ag["cliente_whatsapp"], mensagem_contato_pendente(ag))


def link_contato_barbearia() -> str:
    """Visitante -> barbeiro: contato geral a partir do site."""
    msg = f"Olá! Vim pelo site da {current_app.config['BARBEARIA_NOME']} e gostaria de mais informações."
    return _link(current_app.config["BARBEIRO_WHATSAPP"], msg)


def link_interesse_plano(nome_plano: str, preco: float) -> str:
    """Visitante -> barbeiro: interesse em um plano mensalista."""
    valor = f"R$ {preco:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    msg = (
        f"Olá! Vim pelo site da {current_app.config['BARBEARIA_NOME']} e tenho interesse "
        f"no plano mensalista *{nome_plano}* ({valor}). Pode me passar mais detalhes?"
    )
    return _link(current_app.config["BARBEIRO_WHATSAPP"], msg)


def formatar_telefone(numero: str) -> str:
    """5511999998888 -> (11) 99999-8888"""
    n = normalizar_telefone(numero)
    if n.startswith("55"):
        n = n[2:]
    if len(n) == 11:
        return f"({n[:2]}) {n[2:7]}-{n[7:]}"
    if len(n) == 10:
        return f"({n[:2]}) {n[2:6]}-{n[6:]}"
    return numero


def link_para_cliente_por_status(ag: dict) -> str:
    return _link(ag["cliente_whatsapp"], mensagem_por_status(ag))
