import csv
import os

from pyspark.sql import SparkSession

CONSULTA = """
SELECT p.category AS category,
       ROUND(SUM(CAST(e.price AS DECIMAL(38, 6))), 2) AS revenue
FROM events e
INNER JOIN products p ON e.product_id = p.product_id
WHERE e.event_type = 'purchase'
GROUP BY p.category
ORDER BY p.category
"""


def executar(entrada, saida):
    spark = (
        SparkSession.builder.master("local[2]")
        .appName("sql")
        .config("spark.sql.shuffle.partitions", "2")
        .config("spark.ui.enabled", "false")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")

    try:
        spark.read.parquet(os.path.join(entrada, "events.parquet")).createOrReplaceTempView("events")
        spark.read.parquet(os.path.join(entrada, "products.parquet")).createOrReplaceTempView("products")
        linhas = spark.sql(CONSULTA).collect()
    finally:
        spark.stop()

    with open(saida, "w", encoding="utf-8", newline="") as arquivo:
        escritor = csv.writer(arquivo, lineterminator="\n")
        escritor.writerow(["category", "revenue"])
        for linha in linhas:
            escritor.writerow([linha["category"], f"{linha['revenue']:.2f}"])