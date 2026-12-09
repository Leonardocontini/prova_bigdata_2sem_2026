import json

from mercadofacil.catalogo import parse


class Colecao:
    def __init__(self, documentos):
        self.documentos = list(documentos)

    def agrupar_contar(self, campo):
        contagem = {}
        for documento in self.documentos:
            chave = documento[campo]
            contagem[chave] = contagem.get(chave, 0) + 1
        return contagem


def executar(entrada, saida):
    with open(entrada, encoding="utf-8") as arquivo:
        colecao = Colecao(parse(arquivo.read()))

    resultado = colecao.agrupar_contar("category")

    with open(saida, "w", encoding="utf-8") as arquivo:
        json.dump(resultado, arquivo, ensure_ascii=False, sort_keys=True, indent=2)
        arquivo.write("\n")