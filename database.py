import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# Carrega o arquivo .env no desenvolvimento local (no Render as variáveis já existem).
load_dotenv()


def _url_do_banco():
    """Lê DATABASE_URL do ambiente. Sem senha escrita no código."""
    url = os.environ.get("DATABASE_URL", "").strip()

    if url:
        # O Render às vezes entrega postgres://. O SQLAlchemy 2.1 também precisa
        # do driver explícito psycopg2, que já está no requirements.txt.
        if url.startswith("postgres://"):
            url = "postgresql://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    # SQLite só para desenvolvimento local. No Render o banco é obrigatório.
    if os.environ.get("RENDER"):
        raise RuntimeError(
            "DATABASE_URL não está definida. No Render, abra o serviço → Environment "
            "e adicione a URL do banco PostgreSQL."
        )

    return "sqlite:///local.db"


DATABASE_URL = _url_do_banco()
USANDO_SQLITE = DATABASE_URL.startswith("sqlite")

connect_args = {}
if USANDO_SQLITE:
    connect_args["check_same_thread"] = False
else:
    # Evita o site ficar minutos tentando conectar se o banco estiver fora do ar.
    connect_args["connect_timeout"] = 5

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_timeout=5,
    connect_args=connect_args,
)

SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

_tabelas_prontas = False


def init_db():
    """Cria as tabelas na primeira vez que o banco for usado, não na importação."""
    global _tabelas_prontas
    if _tabelas_prontas:
        return
    Base.metadata.create_all(bind=engine)
    _tabelas_prontas = True
