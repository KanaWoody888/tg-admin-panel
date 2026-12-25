"""Точка входа для Vercel.

Все настройки задаются переменными окружения (Settings → Environment Variables):
  BOT_TOKEN       — токен бота от @BotFather (нужен для рассылки)
  ADMIN_PASSWORD  — пароль для входа в панель
  SECRET_KEY      — любая длинная случайная строка
"""

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
ROOT_DIR = BASE_DIR.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import requests
from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import database as db

ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
SECRET_KEY = os.environ.get("SECRET_KEY", "pomennyai-na-sluchainuyu-stroku")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")

app = Flask(
    __name__,
    template_folder=str(ROOT_DIR / "templates"),
    static_folder=str(ROOT_DIR / "static"),
)
app.secret_key = SECRET_KEY

# База в /tmp может быть пустой после холодного старта — создаём таблицу сразу
db.init_db()


def bot_token_ready() -> bool:
    return bool(BOT_TOKEN)


@app.before_request
def require_login():
    if request.endpoint in (None, "login", "static"):
        return
    if not session.get("admin"):
        return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        if request.form.get("password") == ADMIN_PASSWORD:
            session["admin"] = True
            return redirect(url_for("dashboard"))
        error = "Неверный пароль"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
def dashboard():
    return render_template("dashboard.html", stats=db.get_stats(), db_path=db.DB_PATH)


@app.route("/users")
def users():
    users_list = db.get_users_page(0, 200)[1]
    return render_template("users.html", users=users_list)


@app.post("/users/<int:user_id>/ban")
def ban_user(user_id: int):
    if db.set_ban(user_id, True):
        flash(f"Пользователь {user_id} забанен.")
    else:
        flash("Пользователь не найден.")
    return redirect(url_for("users"))


@app.post("/users/<int:user_id>/unban")
def unban_user(user_id: int):
    if db.set_ban(user_id, False):
        flash(f"Пользователь {user_id} разбанен.")
    else:
        flash("Пользователь не найден.")
    return redirect(url_for("users"))


@app.route("/broadcast", methods=["GET", "POST"])
def broadcast():
    if request.method == "POST":
        text = (request.form.get("text") or "").strip()
        if not text:
            flash("Сообщение пустое.")
            return redirect(url_for("broadcast"))
        if not bot_token_ready():
            flash("Не задана переменная окружения BOT_TOKEN — добавь её в настройках Vercel.")
            return redirect(url_for("broadcast"))
        sent, failed = send_broadcast(text)
        flash(f"Рассылка завершена: доставлено {sent}, не доставлено {failed}.")
        return redirect(url_for("broadcast"))
    return render_template("broadcast.html", recipients=len(db.all_user_ids()))


def send_broadcast(text: str) -> tuple[int, int]:
    """Шлёт сообщение всем небаненным пользователям через Bot API."""
    sent = failed = 0
    for uid in db.all_user_ids():
        try:
            resp = requests.post(
                f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                json={"chat_id": uid, "text": text},
                timeout=10,
            )
            if resp.ok and resp.json().get("ok"):
                sent += 1
            else:
                failed += 1
        except requests.RequestException:
            failed += 1
    return sent, failed
