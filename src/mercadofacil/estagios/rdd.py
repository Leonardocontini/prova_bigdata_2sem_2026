import csv
import json
from decimal import Decimal

from pyspark import SparkConf, SparkContext


def ler_evento(linha):
    return json.loads(linha, parse_float=Decimal)


def e_compra(evento):
    return evento["event_type"] == "purchase"


def par_usuario_valor(evento):
    return int(evento["user_id"]), Decimal(evento["price"])


def somar(a, b):
    return a + b


def executar(entrada, saida):
    conf = (
        SparkConf()
        .setMaster("local[2]")
        .setAppName("rdd")
        .set("spark.ui.enabled", "false")
        .set("spark.driver.bindAddress", "127.0.0.1")
    )
    sc = SparkContext(conf=conf)
    sc.setLogLevel("ERROR")

    try:
        receita = (
            sc.textFile(entrada)
            .filter(lambda linha: linha.strip() != "")
            .map(ler_evento)
            .filter(e_compra)
            .map(par_usuario_valor)
            .reduceByKey(somar)
            .sortByKey()
        )
        linhas = receita.collect()
    finally:
        sc.stop()

    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["user_id", "revenue"])
        for usuario, total in linhas:
            escritor.writerow([usuario, f"{total:.2f}"])