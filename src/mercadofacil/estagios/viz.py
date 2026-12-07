import csv
import os


def executar(entrada, saida):
    caminho = os.path.join(entrada, "top_categories.csv") if os.path.isdir(entrada) else entrada

    with open(caminho, encoding="utf-8", newline="") as arquivo:
        linhas = [
            (linha["category"], float(linha["revenue"]), int(linha["rank"]))
            for linha in csv.DictReader(arquivo)
        ]

    total = sum(receita for _, receita, _ in linhas)
    linhas.sort(key=lambda linha: linha[2])

    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue", "rank", "pct_share"])
        for categoria, receita, posicao in linhas:
            participacao = receita / total * 100 if total else 0.0
            escritor.writerow([categoria, f"{receita:.2f}", posicao, f"{participacao:.2f}"])