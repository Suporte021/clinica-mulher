import hmac
import os
from collections import defaultdict
from time import time

from dotenv import load_dotenv
from flask import Flask, abort, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.security import check_password_hash, generate_password_hash

from database import SessionLocal, init_db
from models import User

load_dotenv()


def require_env(nome):
    """Lê uma variável obrigatória. Sem valor padrão inseguro."""
    valor = os.environ.get(nome, "").strip()
    if not valor:
        raise RuntimeError(
            f"A variável de ambiente {nome} não está definida. "
            "Configure-a no Render (Environment) ou no arquivo .env local."
        )
    return valor


app = Flask(__name__)
app.secret_key = require_env("SECRET_KEY")
ADMIN_USERNAME = require_env("ADMIN_USERNAME")
ADMIN_PASSWORD = require_env("ADMIN_PASSWORD")

# Cookies de sessão mais seguros.
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = bool(os.environ.get("RENDER"))

csrf = CSRFProtect(app)

# Limite simples de tentativas de login (memória do processo).
_tentativas = defaultdict(list)
MAX_TENTATIVAS = 5
JANELA_SEGUNDOS = 15 * 60


def _ip_cliente():
    return request.headers.get("X-Forwarded-For", request.remote_addr or "desconhecido").split(",")[0].strip()


def muitas_tentativas(chave):
    agora = time()
    recentes = [t for t in _tentativas[chave] if agora - t < JANELA_SEGUNDOS]
    _tentativas[chave] = recentes
    return len(recentes) >= MAX_TENTATIVAS


def registrar_tentativa(chave):
    _tentativas[chave].append(time())


def senha_ja_esta_em_hash(senha_salva):
    return senha_salva.startswith(("scrypt:", "pbkdf2:", "argon2:"))


def conferir_senha(usuario, senha_digitada, db):
    """Aceita hash novo. Se ainda existir senha antiga em texto puro, migra no login."""
    if senha_ja_esta_em_hash(usuario.password):
        return check_password_hash(usuario.password, senha_digitada)

    if usuario.password == senha_digitada:
        usuario.password = generate_password_hash(senha_digitada)
        db.commit()
        return True
    return False


def abrir_banco():
    try:
        init_db()
        return SessionLocal()
    except SQLAlchemyError:
        app.logger.exception("Não foi possível conectar ao banco de dados")
        abort(
            503,
            description="Não foi possível conectar ao banco de dados. Tente de novo em instantes.",
        )


@app.after_request
def cabecalhos_de_seguranca(resposta):
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["X-Frame-Options"] = "DENY"
    resposta.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resposta.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    resposta.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "img-src 'self' https://cdn-icons-png.flaticon.com data:; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://cdnjs.cloudflare.com; "
        "font-src 'self' https://fonts.gstatic.com https://cdnjs.cloudflare.com; "
        "script-src 'self' 'unsafe-inline'"
    )
    return resposta


@app.route("/health")
def health():
    # Usado para o Render saber que o processo subiu, sem esperar o banco.
    return {"status": "ok"}, 200


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        return render_template("login.html", erro=None)

    chave = f"login:{_ip_cliente()}"
    if muitas_tentativas(chave):
        return render_template(
            "login.html",
            erro="Muitas tentativas. Espere alguns minutos e tente de novo.",
        ), 429

    username = (request.form.get("usuario") or "").strip()
    password = request.form.get("senha") or ""

    db = abrir_banco()
    try:
        usuario = db.query(User).filter(User.username == username).first()
        if usuario and conferir_senha(usuario, password, db):
            session.clear()
            session["user_id"] = usuario.id
            session["username"] = usuario.username
            return redirect(url_for("resultado"))
    finally:
        db.close()

    registrar_tentativa(chave)
    return render_template("login.html", erro="Email ou senha inválidos."), 401


@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "GET":
        return render_template("cadastro.html", erro=None)

    username = (request.form.get("usuario") or "").strip()
    password = request.form.get("senha") or ""

    if not username or not password:
        return render_template("cadastro.html", erro="Preencha email e senha."), 400

    db = abrir_banco()
    try:
        existente = db.query(User).filter(User.username == username).first()
        if existente:
            return render_template("cadastro.html", erro="Este email já está cadastrado."), 409

        novo = User(username=username, password=generate_password_hash(password))
        db.add(novo)
        db.commit()
        db.refresh(novo)

        session.clear()
        session["user_id"] = novo.id
        session["username"] = novo.username
        return redirect(url_for("resultado"))
    finally:
        db.close()


@app.route("/resultado")
def resultado():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    return render_template("resultado.html", usuario=f"Email: {session.get('username')}")


@app.route("/sair", methods=["POST"])
def sair():
    session.clear()
    return redirect(url_for("home"))


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if request.method == "POST" and not session.get("is_admin"):
        chave = f"admin:{_ip_cliente()}"
        if muitas_tentativas(chave):
            return render_template(
                "admin_login.html",
                erro="Muitas tentativas. Espere alguns minutos e tente de novo.",
            ), 429

        usuario = request.form.get("usuario") or ""
        senha = request.form.get("senha") or ""
        usuario_ok = hmac.compare_digest(usuario, ADMIN_USERNAME)
        senha_ok = hmac.compare_digest(senha, ADMIN_PASSWORD)
        if usuario_ok and senha_ok:
            session.clear()
            session["is_admin"] = True
            return redirect(url_for("admin"))

        registrar_tentativa(chave)
        return render_template("admin_login.html", erro="Usuário ou senha de admin inválidos."), 401

    if not session.get("is_admin"):
        return render_template("admin_login.html", erro=None)

    db = abrir_banco()
    try:
        usuarios = db.query(User).order_by(User.id).all()
        # Não envia a senha/hash para a página.
        lista = [{"id": u.id, "username": u.username} for u in usuarios]
    finally:
        db.close()

    return render_template("admin.html", usuarios=lista)


@app.route("/admin/sair", methods=["POST"])
def admin_sair():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", "5000"))
    debug = os.environ.get("FLASK_DEBUG") == "1"
    app.run(host="0.0.0.0", port=porta, debug=debug)
