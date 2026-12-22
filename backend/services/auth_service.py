"""Autenticação do painel do barbeiro (senha com hash + sessão Flask)."""
from functools import wraps

from flask import jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db


def verificar_credenciais(usuario: str, senha: str) -> dict | None:
    with get_db().cursor() as cur:
        cur.execute("SELECT id, usuario, senha_hash FROM admins WHERE usuario = %s", (usuario,))
        admin = cur.fetchone()
    if admin and check_password_hash(admin["senha_hash"], senha or ""):
        return {"id": admin["id"], "usuario": admin["usuario"]}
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
    db.commit()
