import json
import os

import pandas as pd
from sklearn.metrics import accuracy_score
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier

FEATURES = ["price", "price_ratio", "user_bucket"]
ROTULO = "converteu"


def executar(entrada, saida):
    caminho = os.path.join(entrada, "features.parquet") if os.path.isdir(entrada) else entrada
    dados = pd.read_parquet(caminho)

    X = dados[FEATURES]
    y = dados[ROTULO]

    X_treino, X_teste, y_treino, y_teste = train_test_split(
        X, y, test_size=0.3, random_state=42, shuffle=True
    )

    modelo = DecisionTreeClassifier(random_state=42)
    modelo.fit(X_treino, y_treino)

    acuracia = round(float(accuracy_score(y_teste, modelo.predict(X_teste))), 4)

    with open(saida, "w", encoding="utf-8") as arquivo:
        json.dump({"accuracy": acuracia}, arquivo, sort_keys=True)
        arquivo.write("\n")