import os
import sqlite3
from datetime import date
from werkzeug.security import check_password_hash, generate_password_hash

DB_PATH = os.path.join("database", "fakemarket.db")

PLANS = {
    "gratuit": {
        "id": "gratuit",
        "name": "Gratuit",
        "price_dh": 0,
        "period": "/ mois",
        "daily_limit": 5,
        "badge": "Démarrage",
        "description": "Idéal pour vérifier ponctuellement vos achats personnels.",
        "features": [
            "5 analyses d'annonces par jour",
            "Extraction automatique par photo (OCR) et lien",
            "Score de risque d'arnaque dynamique",
            "Accès au Chatbot IA FakeMarket",
        ],
    },
    "pro": {
        "id": "pro",
        "name": "Pro",
        "price_dh": 49,
        "period": "/ mois",
        "daily_limit": None,
        "badge": "Populaire",
        "description": "Pour les acheteurs réguliers qui veulent acheter sans aucun stress.",
        "features": [
            "Analyses d'annonces illimitées",
            "Priorité OCR haute précision & analyse de liens",
            "Historique complet de vos dernières analyses",
            "Chatbot IA avancé connecté à vos annonces",
        ],
    },
    "business": {
        "id": "business",
        "name": "Business",
        "price_dh": 149,
        "period": "/ mois",
        "daily_limit": None,
        "badge": "Revendeurs",
        "description": "Conçu pour les boutiques, revendeurs et professionnels du smartphone.",
        "features": [
            "Tout le pack Pro inclus en illimité",
            "Vérification rapide multi-annonces",
            "Détection avancée des anomalies de prix marché",
            "Support prioritaire dédié 7j/7",
        ],
    },
}


def get_connection():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                plan TEXT NOT NULL DEFAULT 'gratuit',
                daily_analyses INTEGER NOT NULL DEFAULT 0,
                last_analysis_date TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def create_user(full_name, email, password, plan="gratuit"):
    email_clean = email.strip().lower()
    if plan not in PLANS:
        plan = "gratuit"
    password_hash = generate_password_hash(password)
    try:
        with get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO users (full_name, email, password_hash, plan)
                VALUES (?, ?, ?, ?)
                """,
                (full_name.strip(), email_clean, password_hash, plan),
            )
            conn.commit()
            return cursor.lastrowid, None
    except sqlite3.IntegrityError:
        return None, "Un compte existe déjà avec cette adresse e-mail."


def authenticate_user(email, password):
    email_clean = email.strip().lower()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email_clean,)
        ).fetchone()
    if row and check_password_hash(row["password_hash"], password):
        return dict(row)
    return None


def get_user_by_id(user_id):
    if not user_id:
        return None
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not row:
        return None
    user = dict(row)
    today_str = date.today().isoformat()
    if user.get("last_analysis_date") != today_str:
        user["daily_analyses"] = 0
    return user


def update_user_plan(user_id, plan_id):
    if plan_id not in PLANS:
        return False
    with get_connection() as conn:
        conn.execute("UPDATE users SET plan = ? WHERE id = ?", (plan_id, user_id))
        conn.commit()
    return True


def check_and_increment_quota(user_id):
    user = get_user_by_id(user_id)
    if not user:
        return True, None

    plan_info = PLANS.get(user["plan"], PLANS["gratuit"])
    daily_limit = plan_info["daily_limit"]
    today_str = date.today().isoformat()
    count_today = user["daily_analyses"] if user.get("last_analysis_date") == today_str else 0

    if daily_limit is not None and count_today >= daily_limit:
        return False, (
            f"Vous avez atteint votre limite de {daily_limit} analyses aujourd'hui "
            f"avec le plan Gratuit. Passez au plan Pro pour des analyses illimitées."
        )

    with get_connection() as conn:
        conn.execute(
            "UPDATE users SET daily_analyses = ?, last_analysis_date = ? WHERE id = ?",
            (count_today + 1, today_str, user_id),
        )
        conn.commit()
    return True, None
