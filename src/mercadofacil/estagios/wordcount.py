import csv
from collections import defaultdict


def mapear(linha):
    return [(palavra, 1) for palavra in linha.split()]


def embaralhar(pares):
    grupos = defaultdict(list)
    for palavra, valor in pares:
        grupos[palavra].append(valor)
    return grupos


def reduzir(palavra, valores):
    return palavra, sum(valores)


def executar(entrada, saida):
    pares = []
    with open(entrada, encoding="utf-8") as arquivo:
        for linha in arquivo:
            pares.extend(mapear(linha))

    grupos = embaralhar(pares)
    resultado = [reduzir(palavra, valores) for palavra, valores in grupos.items()]
    resultado.sort(key=lambda par: (-par[1], par[0]))

    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["word", "count"])
        escritor.writerows(resultado)