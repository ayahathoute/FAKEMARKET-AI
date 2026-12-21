import os
import pandas as pd

DATASET_PATH = "dataset/phones_extended.csv"
MIN_SAMPLES = 2
MIN_RELIABLE_SAMPLES = 4
MIN_CRITICAL_SAMPLES = 8


def get_dataset(only_normal=True):
    """Charge le dataset nettoyé. Par défaut ne garde que les annonces normales (suspicious == 0)
    pour établir le vrai prix médian du marché marocain."""
    if not os.path.exists(DATASET_PATH):
        raise FileNotFoundError(f"Dataset introuvable : {DATASET_PATH}")

    df = pd.read_csv(DATASET_PATH)

    if only_normal and "suspicious" in df.columns:
        normal_df = df[df["suspicious"] == 0]
        if not normal_df.empty:
            df = normal_df.copy()

    for col in ["brand", "model", "condition"]:
        if col in df.columns:
            df[col] = df[col].astype("string").str.strip().str.lower()
            df[col] = df[col].replace(["", "unknown", "none", "nan", "null"], pd.NA)

    df["price_dh"] = pd.to_numeric(df["price_dh"], errors="coerce")
    df["storage_gb"] = pd.to_numeric(df["storage_gb"], errors="coerce")
    df = df.dropna(subset=["brand", "model", "price_dh"])
    df = df[df["price_dh"] > 0]
    return df


def find_reference(df, brand, model=None, storage_gb=None, condition=None):
    """Recherche hiérarchique des annonces comparables sur le marché normal.
    Sécurité : si un modèle précis est demandé mais absent du dataset, on ne retombe PAS
    sur la moyenne globale de la marque (évite de comparer un iPhone récent à d'anciens modèles).
    """
    if model:
        same_model = df[(df["brand"] == brand) & (df["model"] == model)]

        if same_model.empty:
            return None, "model_not_found"

        if storage_gb is not None and condition:
            exact = same_model[
                (same_model["storage_gb"] == storage_gb)
                & (same_model["condition"] == condition)
            ]
            if len(exact) >= MIN_SAMPLES:
                return exact, "model_storage_condition"

        if storage_gb is not None:
            same_ms = same_model[same_model["storage_gb"] == storage_gb]
            if len(same_ms) >= MIN_SAMPLES:
                return same_ms, "model_storage"

        if condition:
            same_mc = same_model[same_model["condition"] == condition]
            if len(same_mc) >= MIN_SAMPLES:
                return same_mc, "model_condition"

        if len(same_model) >= MIN_SAMPLES:
            return same_model, "model_only"

        if len(same_model) == 1:
            return same_model, "model_single"

    same_brand = df[df["brand"] == brand]
    if len(same_brand) >= MIN_SAMPLES:
        return same_brand, "brand_only"

    return None, "insufficient"


def get_reliability(sample_count, comparison_level):
    if comparison_level == "brand_only":
        return "Indicative (par marque)", "Aucun modèle précis fourni : comparaison indicative sur la marque."
    if sample_count < 2:
        return "Limitée", "Basée sur une seule référence du même modèle."
    if sample_count < MIN_RELIABLE_SAMPLES:
        return "Moyenne", "Comparaison basée sur quelques annonces comparables."
    if sample_count < MIN_CRITICAL_SAMPLES:
        return "Bonne", "Comparaison basée sur plusieurs annonces du marché."
    return "Élevée", "Référence solide basée sur un large échantillon d'annonces."


def analyze_price(brand, price, model=None, storage_gb=None, condition=None):
    """Compare le prix annoncé aux prix normaux du marché marocain."""
    try:
        price = float(price)
    except (ValueError, TypeError):
        return {"status": "invalid", "message": "Prix invalide ou manquant."}

    if not pd.notna(price) or price <= 0:
        return {"status": "invalid", "message": "Le prix doit être supérieur à zéro."}

    if not isinstance(brand, str) or not brand.strip():
        return {"status": "unknown", "message": "Marque non renseignée."}

    brand_clean = brand.strip().lower()
    model_clean = model.strip().lower() if isinstance(model, str) and model.strip() else None
    cond_clean = condition.strip().lower() if isinstance(condition, str) and condition.strip() else None

    storage_val = None
    if storage_gb not in (None, ""):
        try:
            storage_val = float(storage_gb)
        except (ValueError, TypeError):
            storage_val = None

    df = get_dataset(only_normal=True)
    if brand_clean not in df["brand"].unique():
        return {
            "status": "unknown",
            "message": f"La marque « {brand} » n'est pas encore présente dans notre base de prix.",
            "sample_count": 0,
            "reliability": "Insuffisante",
            "alert_level": "none",
            "is_extremely_low": False,
        }

    reference, level = find_reference(df, brand_clean, model_clean, storage_val, cond_clean)
    if reference is None:
        if level == "model_not_found":
            return {
                "status": "model_unknown",
                "message": (
                    f"Le modèle exact « {model} » n'est pas encore référencé dans notre base de données "
                    f"du marché marocain. Vérifiez le prix officiel neuf avant d'acheter."
                ),
                "advertised_price": round(price, 2),
                "sample_count": 0,
                "comparison_level": "Modèle non référencé",
                "reliability": "Insuffisante",
                "alert_level": "none",
                "is_extremely_low": False,
            }
        return {
            "status": "insufficient",
            "message": "Pas assez d'annonces comparables dans le dataset.",
            "advertised_price": round(price, 2),
            "sample_count": 0,
            "comparison_level": None,
            "reliability": "Insuffisante",
            "alert_level": "none",
            "is_extremely_low": False,
        }

    prices = reference["price_dh"]
    median_price = float(prices.median())
    sample_count = int(len(reference))
    q1 = float(prices.quantile(0.25))
    q3 = float(prices.quantile(0.75))
    observed_min = float(prices.min())
    observed_max = float(prices.max())

    effective_median = median_price
    if cond_clean == "neuf" and level not in ("model_storage_condition", "model_condition"):
        neuf_rows = reference[reference["condition"] == "neuf"]
        if not neuf_rows.empty:
            effective_median = float(neuf_rows["price_dh"].median())
        else:
            effective_median = round(median_price * 1.18, 2)

    price_ratio = price / effective_median
    price_ratio_percent = round(price_ratio * 100, 2)

    reliability, reliability_message = get_reliability(sample_count, level)

    status = "normal"
    alert_level = "none"
    is_extremely_low = False

    if price_ratio <= 0.45:
        status = "low"
        alert_level = "critical"
        is_extremely_low = True
        message = (
            f"Alerte critique : le prix ({price:.0f} DH) représente seulement "
            f"{price_ratio_percent:.0f} % du prix médian du marché ({effective_median:.0f} DH). "
            f"Très fort risque d'arnaque ou de contrefaçon."
        )
    elif price_ratio <= 0.72:
        status = "low"
        alert_level = "warning"
        message = (
            f"Prix anormalement bas : {price:.0f} DH soit {price_ratio_percent:.0f} % "
            f"du prix médian ({effective_median:.0f} DH). Fort risque d'arnaque ou défaut caché."
        )
    elif price_ratio >= 1.40:
        status = "high"
        alert_level = "warning"
        message = (
            f"Prix nettement supérieur au marché ({price_ratio_percent:.0f} % de la médiane "
            f"de {effective_median:.0f} DH)."
        )
    else:
        status = "normal"
        message = (
            f"Prix cohérent avec le marché marocain ({price_ratio_percent:.0f} % "
            f"du prix médian de référence : {effective_median:.0f} DH)."
        )

    level_names = {
        "model_storage_condition": "Même modèle + stockage + état",
        "model_storage": "Même modèle + stockage",
        "model_condition": "Même modèle + état",
        "model_only": "Même modèle",
        "model_single": "Même modèle (1 référence)",
        "brand_only": "Même marque (indicatif)",
    }

    return {
        "status": status,
        "message": message,
        "advertised_price": round(price, 2),
        "alert_level": alert_level,
        "price_ratio": price_ratio_percent,
        "is_extremely_low": is_extremely_low,
        "reference_price": round(effective_median, 2),
        "price_range": {"min": round(q1, 2), "max": round(q3, 2)},
        "observed_min": round(observed_min, 2),
        "observed_max": round(observed_max, 2),
        "comparison_level": level_names.get(level, level),
        "sample_count": sample_count,
        "reliability": reliability,
        "reliability_message": reliability_message,
    }
