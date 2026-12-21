
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline

# 1. Charger le dataset
df = pd.read_csv("dataset/phones.csv")

# 2. Séparer les caractéristiques et la cible
X = df.drop("suspicious", axis=1)
y = df["suspicious"]

# 3. Identifier les colonnes
categorical_features = ["brand", "model", "condition"]
numerical_features = [
    "storage_gb",
    "ram_gb",
    "age_years",
    "price_dh",
    "seller_age_months",
    "seller_reviews",
    "contact_verified"
]

# 4. Séparer les données
X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

# 5. Préparer les transformations
preprocessor = ColumnTransformer(
    transformers=[
        ("categorical", OneHotEncoder(handle_unknown="ignore"),
         categorical_features),
        ("numerical", StandardScaler(), numerical_features)
    ]
)

# 6. Apprendre les transformations uniquement sur les données d'entraînement
X_train_processed = preprocessor.fit_transform(X_train)
X_test_processed = preprocessor.transform(X_test)

# 7. Afficher les résultats
print("PREPROCESSING TERMINE !")
print("\nDonnées d'entraînement :", X_train_processed.shape)
print("Données de test :", X_test_processed.shape)
print("\nClasses entraînement :", y_train.values)
print("Classes test :", y_test.values)
