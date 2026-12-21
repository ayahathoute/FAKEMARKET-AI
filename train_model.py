import json
import os
import warnings
import joblib
import pandas as pd

from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

warnings.filterwarnings("ignore", category=FutureWarning)

DATASET_PATH = "dataset/phones_extended.csv"
MODEL_PATH = "models/phone_model.pkl"
COMPARISON_PATH = "models/model_comparison.json"

if not os.path.exists(DATASET_PATH):
    raise FileNotFoundError(f"Dataset introuvable : {DATASET_PATH}")

df = pd.read_csv(DATASET_PATH)
if df.empty or "suspicious" not in df.columns:
    raise ValueError("Dataset invalide ou colonne 'suspicious' absente.")

X = df.drop(columns=["suspicious"])
y = df["suspicious"]

categorical_features = ["brand", "model", "condition"]
numerical_features = [
    "storage_gb",
    "ram_gb",
    "age_years",
    "price_dh",
    "seller_age_months",
    "seller_reviews",
    "contact_verified",
]
expected_columns = categorical_features + numerical_features
X = X[expected_columns].copy()

for col in numerical_features:
    X[col] = pd.to_numeric(X[col], errors="coerce")
for col in categorical_features:
    X[col] = X[col].astype("string").replace({"": pd.NA})

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)


def build_preprocessor():
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore")),
    ])
    num_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    return ColumnTransformer([
        ("categorical", cat_pipe, categorical_features),
        ("numerical", num_pipe, numerical_features),
    ])


MODEL_DEFINITIONS = {
    "Random Forest": RandomForestClassifier(
        n_estimators=150, max_depth=10, random_state=42, class_weight="balanced"
    ),
    "Gradient Boosting": GradientBoostingClassifier(
        n_estimators=100, learning_rate=0.1, max_depth=3, random_state=42
    ),
    "SVM (Support Vector Machine)": CalibratedClassifierCV(
        SVC(kernel="rbf", C=1.0, class_weight="balanced", random_state=42),
        cv=3,
    ),
    "Logistic Regression": LogisticRegression(
        max_iter=1000, class_weight="balanced", random_state=42
    ),
    "K-Nearest Neighbors (KNN)": KNeighborsClassifier(n_neighbors=5),
    "Decision Tree": DecisionTreeClassifier(
        max_depth=6, class_weight="balanced", random_state=42
    ),
}

cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
results = []
trained_pipelines = {}

print("\n" + "=" * 78)
print("   FAKEMARKET AI - COMPARAISON DE 6 MODELES DE MACHINE LEARNING")
print("=" * 78)
print(
    f"Dataset : {len(df)} annonces "
    f"(Normal: {int((y == 0).sum())} | Suspect: {int((y == 1).sum())})"
)
print(f"Split   : {len(X_train)} entraînement / {len(X_test)} test (80% / 20%)")
print("-" * 78)
print(
    f"{'Modèle':<30} {'Test Acc':>10} {'CV (5-fold)':>12} "
    f"{'Précision':>10} {'Rappel':>10} {'F1-Score':>10}"
)
print("-" * 78)

for name, estimator in MODEL_DEFINITIONS.items():
    pipeline = Pipeline([
        ("preprocessor", build_preprocessor()),
        ("classifier", estimator),
    ])

    cv_scores = cross_val_score(pipeline, X, y, cv=cv, scoring="accuracy")
    cv_mean = float(cv_scores.mean())
    cv_std = float(cv_scores.std())

    pipeline.fit(X_train, y_train)
    y_pred = pipeline.predict(X_test)

    test_acc = float(accuracy_score(y_test, y_pred))
    prec = float(precision_score(y_test, y_pred, zero_division=0))
    rec = float(recall_score(y_test, y_pred, zero_division=0))
    f1 = float(f1_score(y_test, y_pred, zero_division=0))

    print(
        f"{name:<30} {test_acc * 100:>9.2f}% {cv_mean * 100:>11.2f}% "
        f"{prec * 100:>9.2f}% {rec * 100:>9.2f}% {f1 * 100:>9.2f}%"
    )

    trained_pipelines[name] = pipeline
    results.append({
        "name": name,
        "test_accuracy": round(test_acc * 100, 2),
        "cv_accuracy": round(cv_mean * 100, 2),
        "cv_std": round(cv_std * 100, 2),
        "precision": round(prec * 100, 2),
        "recall": round(rec * 100, 2),
        "f1_score": round(f1 * 100, 2),
    })

print("-" * 78)

results.sort(
    key=lambda r: (r["cv_accuracy"], r["test_accuracy"], r["f1_score"]),
    reverse=True,
)
best = results[0]
best_name = best["name"]
best_pipeline = trained_pipelines[best_name]

print(f"\n>>> MEILLEUR MODELE SELECTIONNE : {best_name}")
print(
    f"    Accuracy Test : {best['test_accuracy']}% | "
    f"Validation croisée (5-fold) : {best['cv_accuracy']}% "
    f"(+/- {best['cv_std']}%) | F1-Score : {best['f1_score']}%"
)

print("\n" + "=" * 78)
print("   RESULTATS DETAILLES DE CHAQUE MODELE (MATRICE + RAPPORT)")
print("=" * 78)

for res in results:
    m_name = res["name"]
    m_pipe = trained_pipelines[m_name]
    y_pred_m = m_pipe.predict(X_test)
    tag = "  <-- MEILLEUR MODELE" if m_name == best_name else ""
    print(f"\n--- {m_name}{tag} ---")
    print(
        f"Test Acc : {res['test_accuracy']}% | "
        f"CV (5-fold) : {res['cv_accuracy']}% (+/- {res['cv_std']}%) | "
        f"F1-Score : {res['f1_score']}%"
    )
    print("Matrice de confusion :")
    print(confusion_matrix(y_test, y_pred_m, labels=[0, 1]))
    print("Rapport de classification :")
    print(
        classification_report(
            y_test,
            y_pred_m,
            labels=[0, 1],
            target_names=["Non suspect", "Suspect"],
            zero_division=0,
        )
    )

os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
joblib.dump(best_pipeline, MODEL_PATH)

with open(COMPARISON_PATH, "w", encoding="utf-8") as f:
    json.dump({"selected_model": best_name, "models": results}, f, ensure_ascii=False, indent=2)

print("MODELE SAUVEGARDE :", MODEL_PATH)
