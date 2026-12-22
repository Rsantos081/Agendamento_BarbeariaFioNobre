"""Cria (ou redefine a senha de) um usuário administrador/barbeiro.

Uso:
    python create_admin.py
"""
import getpass

from app import app
from services.auth_service import criar_ou_atualizar_admin


def main() -> None:
    usuario = input("Usuário do barbeiro: ").strip()
    if not usuario:
        print("Usuário não pode ser vazio.")
        return
    senha = getpass.getpass("Senha: ")
    if len(senha) < 6:
        print("A senha precisa ter pelo menos 6 caracteres.")
        return
    if senha != getpass.getpass("Confirme a senha: "):
        print("As senhas não conferem.")
        return

    with app.app_context():
        criar_ou_atualizar_admin(usuario, senha)
    print(f"Administrador '{usuario}' salvo com sucesso (senha armazenada com hash).")


if __name__ == "__main__":
    main()
