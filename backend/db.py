"""Conexão com o MySQL (uma conexão por requisição, guardada em flask.g)."""
import ssl

import pymysql
import pymysql.cursors
from flask import current_app, g

from relogio import deslocamento_utc


def _contexto_ssl(cfg) -> ssl.SSLContext | None:
    """TLS com verificação do certificado (DB_SSL=1). Sem DB_SSL_CA, usa as autoridades do sistema."""
    if not cfg["DB_SSL"]:
        return None
    return ssl.create_default_context(cafile=cfg["DB_SSL_CA"] or None)


def get_db() -> pymysql.connections.Connection:
    if "db" not in g:
        cfg = current_app.config
        g.db = pymysql.connect(
            host=cfg["DB_HOST"],
            port=cfg["DB_PORT"],
            user=cfg["DB_USER"],
            password=cfg["DB_PASSWORD"],
            database=cfg["DB_NAME"],
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
            ssl=_contexto_ssl(cfg),
            # criado_em/atualizado_em são preenchidos pelo MySQL: usa o fuso da barbearia
            init_command=f"SET time_zone = '{deslocamento_utc()}'",
            autocommit=False,  # transações controladas manualmente nos services
        )
    return g.db


def close_db(_exc=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
