import csv
import json

POSITIVOS = {
    "excelente", "adorei", "recomendo", "otima", "rapida", "satisfeito",
    "perfeito", "funcionou", "bem", "gostei", "muito", "bastante", "super",
    "qualidade",
}
NEGATIVOS = {
    "pessimo", "quebrou", "nao", "ruim", "defeito", "horrivel",
    "decepcionado", "fraco", "perda",
}


def classificar(tokens):
    pos = sum(1 for t in tokens if t in POSITIVOS)
    neg = sum(1 for t in tokens if t in NEGATIVOS)
    if pos > neg:
        return "pos"
    if neg > pos:
        return "neg"
    return "neu"


def chave_ordenacao(linhas):
    ids = [linha[0] for linha in linhas]
    if all(str(i).lstrip("-").isdigit() for i in ids):
        return lambda linha: int(linha[0])
    return lambda linha: str(linha[0])


def executar(entrada, saida):
    linhas = []
    with open(entrada, encoding="utf-8") as arquivo:
        for registro in arquivo:
            if not registro.strip():
                continue
            review = json.loads(registro)
            tokens = review["text"].split()
            linhas.append((review["review_id"], len(tokens), classificar(tokens)))

    linhas.sort(key=chave_ordenacao(linhas))

    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["review_id", "tokens", "sentiment"])
        escritor.writerows(linhas)