import argparse

from pyspark.sql import SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.types import StringType, StructField, StructType

TIPOS_VALIDOS = ["view", "add_to_cart", "purchase"]
CAMPOS = ["event_id", "user_id", "product_id", "event_type", "price", "ts"]
REGEX_INTEIRO = r"^-?[0-9]+$"
REGEX_NUMERO = r"^-?[0-9]+(\.[0-9]+)?([eE][+-]?[0-9]+)?$"


def juntar(base, *partes):
    return "/".join([base.rstrip("/"), *partes])


def ler_eventos(spark, caminho):
    esquema = StructType(
        [StructField(campo, StringType()) for campo in CAMPOS]
        + [StructField("_corrupt", StringType())]
    )
    return (
        spark.read.schema(esquema)
        .option("mode", "PERMISSIVE")
        .option("columnNameOfCorruptRecord", "_corrupt")
        .json(caminho)
    )


def classificar_eventos(bruto):
    nulo = F.lit(False)
    for campo in CAMPOS:
        nulo = nulo | F.col(campo).isNull() | (F.trim(F.col(campo)) == "")

    tipo_invalido = (
        ~F.col("user_id").rlike(REGEX_INTEIRO)
        | ~F.col("product_id").rlike(REGEX_INTEIRO)
        | ~F.col("ts").rlike(REGEX_INTEIRO)
        | ~F.col("price").rlike(REGEX_NUMERO)
    )

    motivo = (
        F.when(F.col("_corrupt").isNotNull(), F.lit("json_invalido"))
        .when(nulo, F.lit("campo_nulo"))
        .when(tipo_invalido, F.lit("tipo_invalido"))
        .when(~F.col("event_type").isin(TIPOS_VALIDOS), F.lit("event_type_fora_do_dominio"))
        .when(F.col("price").cast("double") <= 0, F.lit("preco_invalido"))
    )
    return bruto.withColumn("motivo", motivo)


def separar_eventos(classificado):
    rejeitados = classificado.filter(F.col("motivo").isNotNull())

    validos = (
        classificado.filter(F.col("motivo").isNull())
        .withColumn("user_id_n", F.col("user_id").cast("long"))
        .withColumn("product_id_n", F.col("product_id").cast("long"))
        .withColumn("ts_n", F.col("ts").cast("long"))
        .withColumn("price_n", F.col("price").cast("double"))
    )

    janela = Window.partitionBy("event_id").orderBy(
        "ts_n", "user_id_n", "product_id_n", "event_type", "price_n"
    )
    numerados = validos.withColumn("posicao", F.row_number().over(janela))

    silver = numerados.filter(F.col("posicao") == 1).select(
        "event_id",
        F.col("user_id_n").alias("user_id"),
        F.col("product_id_n").alias("product_id"),
        "event_type",
        F.col("price_n").alias("price"),
        F.col("ts_n").alias("ts"),
    )

    duplicados = numerados.filter(F.col("posicao") > 1).withColumn("motivo", F.lit("duplicado"))

    colunas = CAMPOS + ["_corrupt", "motivo"]
    quarentena = (
        rejeitados.select(*colunas)
        .unionByName(duplicados.select(*colunas))
        .withColumnRenamed("_corrupt", "linha_corrompida")
    )
    return silver, quarentena


def preparar_produtos(spark, caminho):
    produtos = spark.read.parquet(caminho)
    validos = produtos.filter(F.col("product_id").isNotNull() & F.col("category").isNotNull())
    return validos.dropDuplicates(["product_id"])


def receita_por_categoria(eventos, produtos):
    return (
        eventos.filter(F.col("event_type") == "purchase")
        .join(produtos.select("product_id", "category"), "product_id", "inner")
        .groupBy("category")
        .agg(F.round(F.sum(F.col("price").cast("decimal(38,6)")), 2).alias("revenue"))
        .orderBy("category")
    )


def conversao_por_categoria(eventos, produtos):
    base = eventos.join(produtos.select("product_id", "category"), "product_id", "inner")
    return (
        base.groupBy("category")
        .agg(
            F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("views"),
            F.sum(F.when(F.col("event_type") == "add_to_cart", 1).otherwise(0)).alias("add_to_cart"),
            F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias("purchases"),
        )
        .withColumn(
            "taxa_conversao_pct",
            F.when(F.col("views") > 0, F.round(F.col("purchases") / F.col("views") * 100, 2)),
        )
        .orderBy("category")
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--particoes", type=int, default=200)
    args, _ = parser.parse_known_args()

    spark = SparkSession.builder.appName("mercadofacil-etl").getOrCreate()
    spark.conf.set("spark.sql.shuffle.partitions", str(args.particoes))

    bruto = ler_eventos(spark, juntar(args.input, "events.jsonl"))
    silver, quarentena = separar_eventos(classificar_eventos(bruto))
    produtos = preparar_produtos(spark, juntar(args.input, "products.parquet"))

    caminho_silver_eventos = juntar(args.output, "silver", "events")
    caminho_silver_produtos = juntar(args.output, "silver", "products")
    caminho_quarentena = juntar(args.output, "quarentena", "events")

    silver.write.mode("overwrite").parquet(caminho_silver_eventos)
    produtos.write.mode("overwrite").parquet(caminho_silver_produtos)
    quarentena.write.mode("overwrite").parquet(caminho_quarentena)

    eventos_silver = spark.read.parquet(caminho_silver_eventos)
    produtos_silver = spark.read.parquet(caminho_silver_produtos)

    receita_por_categoria(eventos_silver, produtos_silver).write.mode("overwrite").parquet(
        juntar(args.output, "gold", "receita_por_categoria")
    )
    conversao_por_categoria(eventos_silver, produtos_silver).write.mode("overwrite").parquet(
        juntar(args.output, "gold", "conversao_por_categoria")
    )

    quarentena_lida = spark.read.parquet(caminho_quarentena)
    print("silver_events:", eventos_silver.count())
    print("quarentena_events:", quarentena_lida.count())
    quarentena_lida.groupBy("motivo").count().orderBy("motivo").show(truncate=False)

    spark.stop()


if __name__ == "__main__":
    main()