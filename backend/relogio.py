"""Hora oficial do sistema: sempre a da barbearia, não a do servidor (que costuma ser UTC)."""
from datetime import datetime

from flask import current_app


def agora() -> datetime:
    """Data e hora atuais no fuso da barbearia, sem tzinfo (o mesmo formato das colunas do banco)."""
    return datetime.now(current_app.config["FUSO_HORARIO"]).replace(tzinfo=None, microsecond=0)


def deslocamento_utc() -> str:
    """Fuso no formato do MySQL, ex.: '-03:00'."""
    texto = datetime.now(current_app.config["FUSO_HORARIO"]).strftime("%z")
    return f"{texto[:3]}:{texto[3:]}"
