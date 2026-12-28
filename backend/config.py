"""Configurações da aplicação, lidas do arquivo .env."""
import os
from datetime import time
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


def _secret_key() -> str:
    """A chave assina o login do painel: quem a conhece entra sem senha. Por isso não há valor padrão."""
    chave = os.getenv("SECRET_KEY", "").strip()
    if len(chave) < 32 or "troque" in chave.lower():
        raise RuntimeError(
            "SECRET_KEY ausente ou fraca no backend/.env (mínimo de 32 caracteres). Gere uma com: "
            'python -c "import secrets; print(secrets.token_hex(32))"'
        )
    return chave


def _ligado(nome: str) -> bool:
    return os.getenv(nome, "").strip().lower() in ("1", "true", "sim")


def _inteiro_positivo(nome: str, padrao: int) -> int:
    valor = int(os.getenv(nome, str(padrao)))
    if valor < 1:
        raise ValueError(f"{nome} precisa ser 1 ou mais.")
    return valor


def _hora(valor: str) -> time:
    h, m = valor.strip().split(":")
    return time(int(h), int(m))


def _horarios_semana() -> dict[int, tuple[time, time]]:
    """Expediente por dia da semana (0=segunda ... 6=domingo) -> (abertura, fechamento).

    Formato de HORARIOS_ATENDIMENTO: "1-5=09:00-18:30;6=09:00-12:00"
      (grupos separados por ";", dias como intervalo "1-5", lista "1,3" ou um só "6").
    Sem HORARIOS_ATENDIMENTO, usa o formato antigo: DIAS_FUNCIONAMENTO + HORA_ABERTURA/HORA_FECHAMENTO.
    """
    texto = os.getenv("HORARIOS_ATENDIMENTO", "").strip()
    if not texto:
        abre = _hora(os.getenv("HORA_ABERTURA", "09:00"))
        fecha = _hora(os.getenv("HORA_FECHAMENTO", "19:00"))
        dias = os.getenv("DIAS_FUNCIONAMENTO", "1,2,3,4,5")
        return {int(d): (abre, fecha) for d in dias.split(",") if d.strip()}

    resultado = {}
    for grupo in filter(None, (g.strip() for g in texto.split(";"))):
        dias_txt, horas_txt = grupo.split("=")
        abre, fecha = (_hora(h) for h in horas_txt.split("-"))
        for parte in dias_txt.split(","):
            if "-" in parte:
                ini, fim = (int(p) for p in parte.split("-"))
                dias = range(ini, fim + 1)
            else:
                dias = [int(parte)]
            for d in dias:
                if not 0 <= d <= 6:
                    raise ValueError(f"HORARIOS_ATENDIMENTO: dia inválido {d} (use 0 a 6).")
                resultado[d] = (abre, fecha)
    return resultado


class Config:
    SECRET_KEY = _secret_key()

    # Sessão (autenticação do painel)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _ligado("COOKIE_SEGURO")  # 1 no site publicado (HTTPS)
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 horas
    LOGIN_MAX_FALHAS = _inteiro_positivo("LOGIN_MAX_FALHAS", 5)
    LOGIN_BLOQUEIO_MIN = _inteiro_positivo("LOGIN_BLOQUEIO_MIN", 15)

    # MySQL
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "3306"))
    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "barbearia")
    DB_SSL = _ligado("DB_SSL")              # 1 para bancos online que exigem TLS
    DB_SSL_CA = os.getenv("DB_SSL_CA", "")  # certificado do provedor, se ele fornecer um

    # Barbearia
    BARBEARIA_NOME = os.getenv("BARBEARIA_NOME", "Fio Nobre Barbearia")
    BARBEIRO_WHATSAPP = os.getenv("BARBEIRO_WHATSAPP", "")
    FUSO_HORARIO = ZoneInfo(os.getenv("FUSO_HORARIO", "America/Sao_Paulo"))
    HORARIOS_SEMANA = _horarios_semana()          # {dia: (abertura, fechamento)}
    DIAS_FUNCIONAMENTO = set(HORARIOS_SEMANA)
    DURACAO_SLOT_MIN = int(os.getenv("DURACAO_SLOT_MIN", "45"))
    DIAS_ANTECEDENCIA_MAX = int(os.getenv("DIAS_ANTECEDENCIA_MAX", "60"))
    MAX_AGENDAMENTOS_POR_TELEFONE = _inteiro_positivo("MAX_AGENDAMENTOS_POR_TELEFONE", 2)
    PENDENTE_EXPIRA_HORAS = _inteiro_positivo("PENDENTE_EXPIRA_HORAS", 2)

    # Estabelecimento (seção institucional do site)
    ENDERECO = os.getenv("ENDERECO", "")
    FORMAS_PAGAMENTO = [
        f.strip()
        for f in os.getenv("FORMAS_PAGAMENTO", "Dinheiro,Cartão de Crédito,Cartão de Débito,Pix").split(",")
        if f.strip()
    ]
    INSTAGRAM_URL = os.getenv("INSTAGRAM_URL", "")

    # CORS
    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
