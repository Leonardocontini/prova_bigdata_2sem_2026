import csv
import os
from decimal import Decimal

TOP = 5


def executar(entrada, saida):
    caminho = os.path.join(entrada, "revenue_by_category.csv") if os.path.isdir(entrada) else entrada

    with open(caminho, encoding="utf-8", newline="") as arquivo:
        categorias = [(linha["category"], Decimal(linha["revenue"])) for linha in csv.DictReader(arquivo)]

    categorias.sort(key=lambda par: (-par[1], par[0]))

    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank"])
        for posicao, (categoria, receita) in enumerate(categorias[:TOP], start=1):
            escritor.writerow([categoria, f"{receita:.2f}", posicao])