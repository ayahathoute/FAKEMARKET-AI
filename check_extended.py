
import pandas as pd

df = pd.read_csv("dataset/phones_extended.csv")

print("NOMBRE D'ANNONCES :", len(df))

print("\nDIMENSIONS :", df.shape)

print("\nMARQUES :")
print(df["brand"].value_counts())

print("\nREPARTITION DES CLASSES :")
print(df["suspicious"].value_counts())

print("\nDOUBLONS :", df.duplicated().sum())

print("\nVALEURS MANQUANTES :")
print(df.isnull().sum())
