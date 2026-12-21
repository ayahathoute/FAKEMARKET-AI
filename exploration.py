
import pandas as pd

# Charger le dataset
df = pd.read_csv("dataset/phones.csv")

# 1. Vérifier les doublons
print("NOMBRE DE DOUBLONS :")
print(df.duplicated().sum())

# 2. Examiner les marques
print("\nMARQUES DISPONIBLES :")
print(df["brand"].value_counts())

# 3. Examiner les états des téléphones
print("\nETATS DES TELEPHONES :")
print(df["condition"].value_counts())

# 4. Examiner les annonces suspectes
print("\nREPARTITION DES ANNONCES :")
print(df["suspicious"].value_counts())

# 5. Statistiques des prix
print("\nSTATISTIQUES DES PRIX :")
print(df["price_dh"].describe())

# 6. Vérifier les valeurs numériques
print("\nVERIFICATION DES DONNEES :")
print(df.describe())
