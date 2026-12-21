import json
import os
import joblib
import pandas as pd

MODEL_PATH = "models/phone_model.pkl"
COMPARISON_PATH = "models/model_comparison.json"

model = joblib.load(MODEL_PATH)

COLUMNS = [
    "brand",
    "model",
    "storage_gb",
    "ram_gb",
    "age_years",
    "condition",
    "price_dh",
    "seller_age_months",
    "seller_reviews",
    "contact_verified",
]

NUMERIC_COLUMNS = [
    "storage_gb",
    "ram_gb",
    "age_years",
    "price_dh",
    "seller_age_months",
    "seller_reviews",
    "contact_verified",
]

UNKNOWN_VALUES = {"", "unknown", "none", "null", "nan"}


def get_model_comparison():
    """Retourne les résultats de comparaison des 6 modèles ML."""
    if os.path.exists(COMPARISON_PATH):
        with open(COMPARISON_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    return None


def analyze_phone(data):
    """Prédit la probabilité d'arnaque avec le meilleur modèle ML sauvegardé."""
    df = pd.DataFrame([data], columns=COLUMNS)

    for col in ["brand", "model", "condition"]:
        df[col] = df[col].apply(
            lambda v: None
            if isinstance(v, str) and v.strip().lower() in UNKNOWN_VALUES
            else v
        )

    for col in NUMERIC_COLUMNS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    missing_fields = df.columns[df.isna().any()].tolist()

    if pd.isna(df["brand"].iloc[0]) or pd.isna(df["price_dh"].iloc[0]):
        return {
            "prediction": None,
            "score": None,
            "level": "Informations insuffisantes",
            "explanation": "La marque et le prix sont nécessaires pour effectuer l'analyse.",
            "missing_fields": missing_fields,
        }

    prediction = int(model.predict(df)[0])
    probabilities = model.predict_proba(df)[0]
    classes = list(model.classes_)
    suspicious_index = classes.index(1)
    score = float(probabilities[suspicious_index]) * 100.0

    comparison = get_model_comparison()
    selected_name = comparison.get("selected_model", "Modèle ML") if comparison else "Modèle ML"

    if prediction == 1:
        level = "Risque élevé"
        explanation = (
            f"Le modèle IA ({selected_name}) détecte des caractéristiques "
            f"proches des annonces suspectes de son jeu d'entraînement."
        )
    else:
        level = "Risque faible selon le modèle"
        explanation = (
            f"Le modèle IA ({selected_name}) classe cette annonce parmi "
            f"les profils normaux du marché."
        )

    return {
        "prediction": prediction,
        "score": round(score, 2),
        "level": level,
        "model_name": selected_name,
        "explanation": explanation,
        "missing_fields": missing_fields,
    }
