"""Autenticação do painel do barbeiro (senha com hash + sessão Flask)."""
from datetime import timedelta
from functools import wraps

from flask import current_app, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from relogio import agora
from services.agendamento_service import ErroNegocio


class LoginBloqueado(ErroNegocio):
    status_http = 429


def _registrar_tentativa(usuario: str) -> bool:
    """Conta a tentativa ANTES de conferir a senha, para que tentativas simultâneas não furem o limite.

    Retorna True se esta é a última permitida. Levanta LoginBloqueado se o limite já foi atingido.
    O login certo apaga a contagem (_limpar_tentativas).
    """
    cfg = current_app.config
    bloqueio = timedelta(minutes=cfg["LOGIN_BLOQUEIO_MIN"])
    momento = agora()
    db = get_db()
    try:
        db.begin()
        with db.cursor() as cur:
            # Cria a linha se não existir e já a deixa travada até o commit
            cur.execute(
                "INSERT INTO tentativas_login (usuario, falhas, ultima_em) VALUES (%s, 0, %s) "
                "ON DUPLICATE KEY UPDATE falhas = falhas",
                (usuario, momento),
            )
            cur.execute(
                "SELECT falhas, ultima_em FROM tentativas_login WHERE usuario = %s FOR UPDATE", (usuario,)
            )
            linha = cur.fetchone()
            libera_em = linha["ultima_em"] + bloqueio
            falhas = linha["falhas"] if momento < libera_em else 0
            if falhas >= cfg["LOGIN_MAX_FALHAS"]:
                minutos = max(1, -(-int((libera_em - momento).total_seconds()) // 60))
                raise LoginBloqueado(f"Muitas senhas erradas. Tente de novo em {minutos} min.")
            falhas += 1
            cur.execute(
                "UPDATE tentativas_login SET falhas = %s, ultima_em = %s WHERE usuario = %s",
                (falhas, momento, usuario),
            )
        db.commit()
        return falhas >= cfg["LOGIN_MAX_FALHAS"]
    except Exception:
        db.rollback()
        raise


def _limpar_tentativas(usuario: str) -> None:
    db = get_db()
    with db.cursor() as cur:
        cur.execute("DELETE FROM tentativas_login WHERE usuario = %s", (usuario,))
    db.commit()


def verificar_credenciais(usuario: str, senha: str) -> dict | None:
    if not isinstance(usuario, str) or not isinstance(senha, str) or not 1 <= len(usuario) <= 50:
        return None
    ultima = _registrar_tentativa(usuario)
    with get_db().cursor() as cur:
        cur.execute("SELECT id, usuario, senha_hash FROM admins WHERE usuario = %s", (usuario,))
        admin = cur.fetchone()
    if admin and check_password_hash(admin["senha_hash"], senha):
        _limpar_tentativas(usuario)
        return {"id": admin["id"], "usuario": admin["usuario"]}
    if ultima:
        minutos = current_app.config["LOGIN_BLOQUEIO_MIN"]
        raise LoginBloqueado(f"Muitas senhas erradas. Tente de novo em {minutos} min.")
    return None


def iniciar_sessao(admin: dict) -> None:
    session.clear()
    session.permanent = True
    session["admin_id"] = admin["id"]
    session["admin_usuario"] = admin["usuario"]


def encerrar_sessao() -> None:
    session.clear()


def admin_logado() -> dict | None:
    if "admin_id" in session:
        return {"id": session["admin_id"], "usuario": session["admin_usuario"]}
    return None


def login_obrigatorio(func):
    """Decorator: bloqueia a rota com 401 se não houver admin na sessão."""

    @wraps(func)
    def wrapper(*args, **kwargs):
        if not admin_logado():
            return jsonify({"erro": "Não autenticado."}), 401
        return func(*args, **kwargs)

    return wrapper


def criar_ou_atualizar_admin(usuario: str, senha: str) -> None:
    senha_hash = generate_password_hash(senha)
    db = get_db()
    with db.cursor() as cur:
        cur.execute(
            "INSERT INTO admins (usuario, senha_hash) VALUES (%s, %s) "
            "ON DUPLICATE KEY UPDATE senha_hash = VALUES(senha_hash)",
            (usuario, senha_hash),
        )
        # Redefinir a senha também desfaz um bloqueio de login
        cur.execute("DELETE FROM tentativas_login WHERE usuario = %s", (usuario,))
    db.commit()
