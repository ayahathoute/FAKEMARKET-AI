
import pandas as pd

# Charger le dataset
df = pd.read_csv("dataset/phones.csv")

# Afficher les 5 premières annonces
print("PREMIERES ANNONCES :")
print(df.head())

# Afficher les dimensions du dataset
print("\nDIMENSIONS :")
print(df.shape)

# Vérifier les types de données
print("\nINFORMATIONS :")
df.info()

# Vérifier les valeurs manquantes
print("\nVALEURS MANQUANTES :")
print(df.isnull().sum())
