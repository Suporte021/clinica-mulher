# Clínica da Mulher

Site em Flask. As senhas e a URL do banco **não** ficam no código: vêm de variáveis de ambiente.

## Variáveis de ambiente

| Nome | Para que serve |
| --- | --- |
| `DATABASE_URL` | URL do PostgreSQL. No Render, use a Internal Database URL. |
| `SECRET_KEY` | Chave secreta das sessões e do CSRF. |
| `ADMIN_USERNAME` | Usuário da página `/admin`. |
| `ADMIN_PASSWORD` | Senha da página `/admin`. |

Copie `.env.example` para `.env` no seu computador. O arquivo `.env` não deve ir para o GitHub.

Se `DATABASE_URL` estiver vazia **e** o site não estiver no Render, o projeto usa SQLite (`local.db`) só para teste local.

## Rodar no computador

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# edite o .env
python app.py
```

Abra http://127.0.0.1:5000

## Render (Web Service)

- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `gunicorn app:app --bind 0.0.0.0:$PORT --timeout 30`

Cadastre no Environment do serviço: `DATABASE_URL`, `SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`.

O Render preenche `PORT` sozinho.

## Contas antigas

Se ainda existir senha antiga em texto puro no banco, o login aceita essa senha **uma vez** e grava o hash. Se preferir, apague os usuários antigos e peça para cada pessoa criar a conta de novo em `/cadastro`.
