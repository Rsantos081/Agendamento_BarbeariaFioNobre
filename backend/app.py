"""Ponto de entrada da API Flask do sistema de agendamento."""
import logging
import os

from flask import Flask, jsonify, redirect, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

import db
from config import Config
from routes.admin_routes import admin_bp
from routes.public_routes import public_bp
from services.agendamento_service import ErroNegocio

FRONTEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "frontend"))


def create_app() -> Flask:
    app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path="")
    app.config.from_object(Config)

    # CORS: necessário só quando o frontend roda em outra origem (ex.: Live Server).
    # supports_credentials=True permite enviar o cookie de sessão do painel.
    if app.config["CORS_ORIGINS"]:
        CORS(
            app,
            resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}},
            supports_credentials=True,
        )

    db.init_app(app)
    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    # ---------------- Tratamento de erros (sempre em JSON) ----------------
    @app.errorhandler(ErroNegocio)
    def erro_negocio(exc: ErroNegocio):
        return jsonify({"erro": exc.mensagem}), exc.status_http

    @app.errorhandler(HTTPException)
    def erro_http(exc: HTTPException):
        return jsonify({"erro": exc.description}), exc.code

    @app.errorhandler(Exception)
    def erro_inesperado(exc: Exception):
        logging.exception("Erro inesperado")
        return jsonify({"erro": "Erro interno no servidor."}), 500

    # ---------------- Frontend servido pela mesma origem ----------------
    @app.get("/")
    def index():
        return send_from_directory(FRONTEND_DIR, "index.html")

    @app.get("/admin")
    @app.get("/admin/")
    def admin_index():
        return redirect("/admin/painel.html")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
