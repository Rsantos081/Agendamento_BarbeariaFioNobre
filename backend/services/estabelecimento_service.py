"""Informações institucionais da barbearia (localização, horários, contato)."""
from urllib.parse import quote

from flask import current_app

from services import whatsapp_service as wpp

DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]


def _nome_intervalo(inicio: int, fim: int) -> str:
    if inicio == fim:
        return DIAS[inicio].capitalize()
    if fim == inicio + 1:
        return f"{DIAS[inicio].capitalize()} e {DIAS[fim]}"
    return f"{DIAS[inicio].capitalize()} a {DIAS[fim]}"


def _juntar(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else ", ".join(nomes[:-1]) + " e " + nomes[-1]


def _fmt_hora(h) -> str:
    """09:00 -> '09h' | 18:30 -> '18h30'"""
    return f"{h:%H}h" if h.minute == 0 else f"{h:%H}h{h:%M}"


def horarios_atendimento() -> list[dict]:
    """Agrupa dias seguidos com o mesmo expediente:
    [{'dias': 'Terça a sábado', 'horario': '09h às 18h30'}, {'dias': 'Domingo', 'horario': '09h às 12h'}, ...]
    """
    semana = current_app.config["HORARIOS_SEMANA"]
    abertos = sorted(semana)

    linhas, inicio = [], None
    for i, dia in enumerate(abertos):
        if inicio is None:
            inicio = dia
        proximo = abertos[i + 1] if i + 1 < len(abertos) else None
        if proximo != dia + 1 or semana[proximo] != semana[dia]:
            abre, fecha = semana[dia]
            linhas.append({"dias": _nome_intervalo(inicio, dia),
                           "horario": f"{_fmt_hora(abre)} às {_fmt_hora(fecha)}"})
            inicio = None

    fechados = [DIAS[d] for d in range(7) if d not in semana]
    if fechados:
        linhas.append({"dias": _juntar(fechados).capitalize(), "horario": "Fechado"})
    return linhas


def dados_estabelecimento() -> dict:
    cfg = current_app.config
    endereco = cfg["ENDERECO"]

    redes = []
    for nome, chave, icone in (
        ("Instagram", "INSTAGRAM_URL", "instagram"),
        ("Facebook", "FACEBOOK_URL", "facebook"),
        ("TikTok", "TIKTOK_URL", "tiktok"),
    ):
        if cfg[chave]:
            # "https://www.instagram.com/fn_fionobrebarber/" -> "@fn_fionobrebarber"
            perfil = cfg[chave].rstrip("/").split("?")[0].rsplit("/", 1)[-1].lstrip("@")
            redes.append({"nome": nome, "url": cfg[chave], "icone": icone, "usuario": f"@{perfil}"})

    numero = wpp.normalizar_telefone(cfg["BARBEIRO_WHATSAPP"])
    return {
        "nome": cfg["BARBEARIA_NOME"],
        "endereco": endereco,
        "maps_url": (
            f"https://www.google.com/maps/search/?api=1&query={quote(endereco)}" if endereco else None
        ),
        "atendimento": horarios_atendimento(),
        "formas_pagamento": cfg["FORMAS_PAGAMENTO"],
        "redes_sociais": redes,
        "contato": {
            "telefone": wpp.formatar_telefone(numero),
            "whatsapp_url": wpp.link_contato_barbearia(),
            "tel_url": f"tel:+{numero}",
        },
    }
