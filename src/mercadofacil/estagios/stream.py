import csv
import os
import tempfile

from pyspark.sql import SparkSession
from pyspark.sql.types import StringType, StructField, StructType

LINHAS_POR_ARQUIVO = 1000


def dividir_em_arquivos(entrada, pasta):
    indice = 0
    escritas = 0
    destino = None
    with open(entrada, encoding="utf-8") as origem:
        for linha in origem:
            if not linha.strip():
                continue
            if destino is None or escritas >= LINHAS_POR_ARQUIVO:
                if destino is not None:
                    destino.close()
                caminho = os.path.join(pasta, f"parte_{indice:06d}.jsonl")
                destino = open(caminho, "w", encoding="utf-8")
                indice += 1
                escritas = 0
            destino.write(linha if linha.endswith("\n") else linha + "\n")
            escritas += 1
    if destino is not None:
        destino.close()
    return indice


def escrever_csv(saida, linhas):
    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["event_type", "count"])
        escritor.writerows(linhas)


def executar(entrada, saida):
    with tempfile.TemporaryDirectory() as pasta:
        total_arquivos = dividir_em_arquivos(entrada, pasta)
        if total_arquivos == 0:
            escrever_csv(saida, [])
            return

        spark = (
            SparkSession.builder.master("local[2]")
            .appName("stream")
            .config("spark.sql.shuffle.partitions", "2")
            .config("spark.ui.enabled", "false")
            .config("spark.driver.bindAddress", "127.0.0.1")
            .getOrCreate()
        )
        spark.sparkContext.setLogLevel("ERROR")

        try:
            esquema = StructType([StructField("event_type", StringType())])
            fluxo = (
                spark.readStream.schema(esquema)
                .option("maxFilesPerTrigger", 1)
                .json(pasta)
            )
            contagem = fluxo.groupBy("event_type").count()

            consulta = (
                contagem.writeStream.outputMode("complete")
                .format("memory")
                .queryName("contagem_eventos")
                .trigger(availableNow=True)
                .start()
            )
            consulta.awaitTermination()

            linhas = (
                spark.sql(
                    "SELECT event_type, count FROM contagem_eventos "
                    "WHERE event_type IS NOT NULL ORDER BY event_type"
                )
                .collect()
            )
            escrever_csv(saida, [(l["event_type"], l["count"]) for l in linhas])
        finally:
            spark.stop()