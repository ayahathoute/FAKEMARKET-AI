import math
import os
import uuid
from urllib.parse import urlparse

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from chatbot import answer_user_question
from database import (
    PLANS,
    authenticate_user,
    check_and_increment_quota,
    create_user,
    get_user_by_id,
    init_db,
    update_user_plan,
)
from extract_info import extract_product_info
from link_analyzer import LinkAnalysisError, analyze_listing_url
from ocr import extract_text
from predict import analyze_phone
from price_analysis import analyze_price

app = Flask(__name__)
app.secret_key = os.environ.get("FAKEMARKET_SECRET_KEY", "fakemarket-ai-secret-key-2026")

UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
init_db()


@app.context_processor
def inject_user():
    user = get_user_by_id(session.get("user_id"))
    plan_info = PLANS.get(user["plan"], PLANS["gratuit"]) if user else None
    remaining = None
    if user and plan_info:
        if plan_info["daily_limit"] is not None:
            remaining = max(0, plan_info["daily_limit"] - user["daily_analyses"])
    return {
        "current_user": user,
        "current_plan": plan_info,
        "remaining_analyses": remaining,
        "plans": PLANS,
    }


def is_valid_url(url):
    try:
        parsed = urlparse(url)
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    except ValueError:
        return False


def to_number(value):
    try:
        if value is None or value == "":
            return None
        number = float(value)
        return number if math.isfinite(number) else None
    except (ValueError, TypeError):
        return None


def is_explicitly_unverified(value):
    if value is None or value == "" or str(value).strip().lower() == "unknown":
        return False
    if isinstance(value, str):
        return value.strip().lower() in ("0", "false", "no", "non", "off")
    return value is False or value == 0


def compute_dynamic_scam_percentage(ml_result, price_result, data):
    """Calcule un pourcentage d'arnaque nuancé et réaliste entre 3% et 100%."""
    reasons = []
    seller_signals = []

    price_risk = 22.0
    price_ratio = None
    price_status = price_result.get("status") if isinstance(price_result, dict) else None

    if price_status == "model_unknown":
        price_risk = 28.0
        reasons.append(price_result.get("message", "Modèle non encore référencé dans la base de prix."))
    elif isinstance(price_result, dict) and price_result.get("price_ratio") is not None:
        price_ratio = float(price_result["price_ratio"])
        ref_price = price_result.get("reference_price")

        if 90 <= price_ratio <= 120:
            price_risk = 4.0 + abs(100.0 - price_ratio) * 0.45
            reasons.append(
                f"Le prix ({data.get('price_dh'):.0f} DH) est aligné avec le marché (~{ref_price:.0f} DH)."
            )
        elif price_ratio > 120:
            price_risk = min(30.0, 10.0 + (price_ratio - 120.0) * 0.35)
            reasons.append(
                f"Le prix est supérieur à la moyenne du marché ({price_ratio:.0f} % de la médiane ~{ref_price:.0f} DH)."
            )
        elif price_ratio >= 76:
            price_risk = 15.0 + (90.0 - price_ratio) * 1.45
            reasons.append(
                f"Le prix est légèrement inférieur au marché ({price_ratio:.0f} % de la médiane ~{ref_price:.0f} DH)."
            )
        elif price_ratio >= 52:
            price_risk = 38.0 + (76.0 - price_ratio) * 1.75
            reasons.append(
                f"Prix anormalement bas : {price_ratio:.0f} % du prix médian ({ref_price:.0f} DH)."
            )
        else:
            price_risk = min(100.0, 80.0 + (52.0 - price_ratio) * 0.65)
            reasons.append(
                f"Prix extrêmement bas ({price_ratio:.0f} % du marché) : très fort indicateur d'arnaque."
            )

    ml_score = ml_result.get("score")
    ml_risk = price_risk if ml_score is None else float(ml_score)

    seller_risk = 8.0
    seller_age = to_number(data.get("seller_age_months"))
    seller_reviews = to_number(data.get("seller_reviews"))
    contact_verified = data.get("contact_verified")
    battery = to_number(data.get("battery"))
    condition = str(data.get("condition") or "").strip().lower()

    if seller_age is not None:
        if seller_age <= 1:
            seller_risk += 30.0
            seller_signals.append("Le compte vendeur est très récent (<= 1 mois).")
        elif seller_age <= 3:
            seller_risk += 14.0
            seller_signals.append("Le compte vendeur est assez récent.")
        elif seller_age >= 18:
            seller_risk -= 4.0

    if seller_reviews is not None:
        if seller_reviews == 0:
            seller_risk += 26.0
            seller_signals.append("Le vendeur n'a aucun avis.")
        elif seller_reviews <= 3:
            seller_risk += 10.0
        elif seller_reviews >= 20:
            seller_risk -= 3.0

    if is_explicitly_unverified(contact_verified):
        seller_risk += 28.0
        seller_signals.append("Le contact du vendeur n'est pas vérifié.")
    elif str(contact_verified).strip() == "1":
        seller_risk -= 3.0

    if battery is not None:
        if battery < 75:
            seller_risk += 12.0
            reasons.append(f"Santé de batterie faible ({battery:.0f} %).")
        elif condition == "neuf" and battery < 98:
            seller_risk += 22.0
            reasons.append(f"Incohérence : annoncé Neuf mais batterie à {battery:.0f} %.")

    if condition == "neuf" and price_ratio is not None and price_ratio < 75:
        seller_risk += 18.0
        reasons.append("Un téléphone annoncé Neuf bien sous le prix du marché est très suspect.")

    seller_risk = max(2.0, min(100.0, seller_risk))

    combined = (0.48 * price_risk) + (0.32 * ml_risk) + (0.20 * seller_risk)

    if price_ratio is not None and price_ratio <= 42 and ml_risk >= 65:
        combined = max(combined, 88.0 + min(12.0, (42.0 - price_ratio) * 0.4))
    if price_ratio is not None and price_ratio <= 32 and len(seller_signals) >= 2:
        combined = min(100.0, max(combined, 95.0))

    if (
        price_ratio is not None
        and 88 <= price_ratio <= 122
        and len(seller_signals) == 0
        and ml_risk < 45
    ):
        combined = min(combined, 24.0)

    scam_percentage = int(round(max(3.0, min(100.0, combined))))
    reasons.extend(seller_signals)

    if scam_percentage >= 70:
        risk_label = "ÉLEVÉ"
        level = "Risque d'arnaque élevé"
        result_type = "danger"
        message = (
            f"Risque estimé à {scam_percentage} %. Plusieurs signaux forts indiquent "
            f"une annonce potentiellement frauduleuse. Ne versez aucun acompte."
        )
    elif scam_percentage >= 35:
        risk_label = "MOYEN"
        level = "Vigilance recommandée"
        result_type = "warning"
        message = (
            f"Risque estimé à {scam_percentage} %. Certains éléments (prix ou vendeur) "
            f"méritent une vérification attentive avant tout achat."
        )
    else:
        risk_label = "FAIBLE"
        level = "Annonce globalement cohérente"
        result_type = "success"
        message = (
            f"Risque estimé à {scam_percentage} %. Les informations semblent cohérentes "
            f"avec le marché marocain. Vérifiez tout de même l'appareil en main propre."
        )

    return {
        "scam_percentage": scam_percentage,
        "risk_label": risk_label,
        "level": level,
        "type": result_type,
        "ml_score": ml_score,
        "price_status": price_status,
        "seller_signals": seller_signals,
        "reasons": reasons,
        "message": message,
    }


@app.route("/")
def home():
    return render_template("index.html", active_page="home")


@app.route("/analyse")
def analyze_page():
    return render_template("analyze.html", active_page="analyze")


@app.route("/chatbot")
def chatbot_page():
    last_context = session.get("last_analysis_context")
    return render_template(
        "chatbot.html",
        active_page="chatbot",
        last_context=last_context,
    )


@app.route("/abonnements")
def subscriptions_page():
    return render_template("subscriptions.html", active_page="subscriptions")


@app.route("/subscribe", methods=["POST"])
def subscribe_plan():
    plan_id = request.form.get("plan_id", "").strip().lower()
    if plan_id not in PLANS:
        flash("Plan d'abonnement invalide.", "error")
        return redirect(url_for("subscriptions_page"))

    if not session.get("user_id"):
        flash("Connectez-vous ou créez un compte pour activer un abonnement.", "warning")
        return redirect(url_for("login", next=url_for("subscriptions_page")))

    update_user_plan(session["user_id"], plan_id)
    plan_name = PLANS[plan_id]["name"]
    flash(f"Félicitations ! Votre abonnement « {plan_name} » est maintenant actif.", "success")
    return redirect(url_for("subscriptions_page"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("analyze_page"))

    next_url = request.args.get("next") or request.form.get("next") or ""

    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Veuillez renseigner votre e-mail et votre mot de passe.", "error")
            return render_template("login.html", active_page="login", next_url=next_url)

        user = authenticate_user(email, password)
        if not user:
            flash("Adresse e-mail ou mot de passe incorrect.", "error")
            return render_template("login.html", active_page="login", next_url=next_url)

        session["user_id"] = user["id"]
        flash(f"Bienvenue, {user['full_name']} !", "success")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect(url_for("analyze_page"))

    return render_template("login.html", active_page="login", next_url=next_url)


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("analyze_page"))

    selected_plan = request.args.get("plan", "gratuit").strip().lower()
    if selected_plan not in PLANS:
        selected_plan = "gratuit"

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        plan = request.form.get("plan", "gratuit").strip().lower()

        if len(full_name) < 2:
            flash("Veuillez indiquer votre nom complet.", "error")
            return render_template("register.html", active_page="register", selected_plan=plan)

        if "@" not in email or "." not in email:
            flash("Veuillez saisir une adresse e-mail valide.", "error")
            return render_template("register.html", active_page="register", selected_plan=plan)

        if len(password) < 6:
            flash("Le mot de passe doit contenir au moins 6 caractères.", "error")
            return render_template("register.html", active_page="register", selected_plan=plan)

        if password != confirm_password:
            flash("Les deux mots de passe ne correspondent pas.", "error")
            return render_template("register.html", active_page="register", selected_plan=plan)

        user_id, err = create_user(full_name, email, password, plan=plan)
        if err:
            flash(err, "error")
            return render_template("register.html", active_page="register", selected_plan=plan)

        session["user_id"] = user_id
        flash(f"Compte créé avec succès ! Bienvenue sur FakeMarket AI, {full_name}.", "success")
        return redirect(url_for("analyze_page"))

    return render_template("register.html", active_page="register", selected_plan=selected_plan)


@app.route("/logout")
def logout():
    session.pop("user_id", None)
    session.pop("last_analysis_context", None)
    flash("Vous avez été déconnecté.", "success")
    return redirect(url_for("home"))


@app.route("/analyze", methods=["POST"])
def analyze():
    listing_url = request.form.get("listingUrl", "").strip()
    image = request.files.get("listingImage")
    has_image = image is not None and image.filename != ""

    if bool(listing_url) == bool(has_image):
        return jsonify({"success": False, "message": "Fournissez un lien OU une photo."}), 400

    if has_image:
        if "." not in image.filename:
            return jsonify({"success": False, "message": "Format de fichier invalide."}), 400
        ext = image.filename.rsplit(".", 1)[-1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            return jsonify({"success": False, "message": "Format d'image non autorisé."}), 400

        filepath = os.path.join(app.config["UPLOAD_FOLDER"], f"{uuid.uuid4()}.{ext}")
        try:
            image.save(filepath)
            extracted_text = extract_text(filepath)
            product_info = extract_product_info(extracted_text)
            return jsonify({
                "success": True,
                "source_type": "image",
                "message": "Informations extraites de la photo avec succès.",
                "extracted_text": extracted_text,
                "product_info": product_info,
            })
        except Exception as error:
            print("Erreur OCR :", error)
            return jsonify({
                "success": False,
                "message": "Impossible de lire le texte de cette photo (vérifiez Tesseract OCR).",
            }), 500
        finally:
            if os.path.exists(filepath):
                os.remove(filepath)

    if listing_url:
        if not is_valid_url(listing_url):
            return jsonify({"success": False, "message": "L'adresse du lien est invalide."}), 400
        try:
            link_result = analyze_listing_url(listing_url)
            product_info = {
                "brand": link_result.get("brand"),
                "model": link_result.get("model"),
                "storage_gb": link_result.get("storage_gb"),
                "ram_gb": link_result.get("ram_gb"),
                "price_dh": link_result.get("price_dh"),
                "condition": link_result.get("condition"),
                "battery": link_result.get("battery"),
                "age_years": link_result.get("age_years"),
            }
            return jsonify({
                "success": True,
                "source_type": "url",
                "message": "Annonce récupérée et analysée avec succès.",
                "title": link_result.get("title"),
                "description": link_result.get("description"),
                "extracted_text": link_result.get("extracted_text"),
                "product_info": product_info,
                "image_url": link_result.get("image_url"),
                "source_url": link_result.get("source_url"),
            })
        except LinkAnalysisError as error:
            return jsonify({"success": False, "message": str(error)}), 400
        except Exception as error:
            print("Erreur lien :", error)
            return jsonify({
                "success": False,
                "message": "Impossible d'analyser cette annonce pour le moment.",
            }), 500


@app.route("/analyze-phone", methods=["POST"])
def analyze_phone_route():
    try:
        if session.get("user_id"):
            allowed, quota_msg = check_and_increment_quota(session["user_id"])
            if not allowed:
                return jsonify({"success": False, "message": quota_msg, "quota_exceeded": True}), 403

        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"success": False, "message": "Données JSON invalides."}), 400

        if not data.get("brand"):
            return jsonify({"success": False, "message": "La marque du téléphone est nécessaire."}), 400

        price = to_number(data.get("price_dh"))
        if price is None or price <= 0:
            return jsonify({"success": False, "message": "Veuillez saisir un prix valide."}), 400

        data["price_dh"] = price

        ml_result = analyze_phone(data)

        price_result = None
        if ml_result.get("level") != "Informations insuffisantes":
            price_result = analyze_price(
                brand=data.get("brand"),
                price=price,
                model=data.get("model"),
                storage_gb=data.get("storage_gb"),
                condition=data.get("condition"),
            )

        global_diagnosis = compute_dynamic_scam_percentage(ml_result, price_result, data)

        session["last_analysis_context"] = {
            "phone_data": {
                "brand": data.get("brand"),
                "model": data.get("model"),
                "storage_gb": data.get("storage_gb"),
                "price_dh": data.get("price_dh"),
                "battery": data.get("battery"),
                "condition": data.get("condition"),
            },
            "price_analysis": {
                "status": price_result.get("status") if isinstance(price_result, dict) else None,
                "reference_price": price_result.get("reference_price") if isinstance(price_result, dict) else None,
                "price_ratio": price_result.get("price_ratio") if isinstance(price_result, dict) else None,
            },
            "global_diagnosis": {
                "scam_percentage": global_diagnosis.get("scam_percentage"),
                "risk_label": global_diagnosis.get("risk_label"),
                "reasons": global_diagnosis.get("reasons", [])[:5],
            },
        }

        return jsonify({
            "success": True,
            "result": ml_result,
            "price_analysis": price_result,
            "global_diagnosis": global_diagnosis,
        })
    except Exception as error:
        print("Erreur analyse-phone :", error)
        return jsonify({
            "success": False,
            "message": "Une erreur est survenue pendant l'analyse.",
        }), 500


@app.route("/chat", methods=["POST"])
def chat_route():
    payload = request.get_json(silent=True) or {}
    user_message = payload.get("message", "")
    context = payload.get("context") or session.get("last_analysis_context") or {}
    reply = answer_user_question(user_message, context=context)
    return jsonify({"success": True, "reply": reply})


@app.errorhandler(413)
def file_too_large(error):
    return jsonify({"success": False, "message": "La photo dépasse la taille maximale de 8 Mo."}), 413


if __name__ == "__main__":
    app.run(debug=True)
