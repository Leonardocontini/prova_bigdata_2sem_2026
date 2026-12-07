import csv
import json
import os
import tempfile

from mercadofacil.estagios import dw, ml, nlp, nosql, rdd, sql, stream, viz, wordcount


def ler_csv(caminho):
    with open(caminho, encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def executar(entrada, saida):
    with tempfile.TemporaryDirectory() as tmp:
        def temp(nome):
            return os.path.join(tmp, nome)

        wordcount.executar(os.path.join(entrada, "titles.txt"), temp("wordcount.csv"))
        stream.executar(os.path.join(entrada, "events.jsonl"), temp("event_counts.csv"))
        nosql.executar(os.path.join(entrada, "products.json"), temp("catalog_query.json"))
        rdd.executar(os.path.join(entrada, "events.jsonl"), temp("revenue_by_user.csv"))
        sql.executar(entrada, temp("revenue_by_category.csv"))
        ml.executar(os.path.join(entrada, "features.parquet"), temp("ml_metrics.json"))
        nlp.executar(os.path.join(entrada, "reviews.jsonl"), temp("sentiment.csv"))
        dw.executar(temp("revenue_by_category.csv"), temp("top_categories.csv"))
        viz.executar(temp("top_categories.csv"), temp("dashboard_dataset.csv"))

        event_counts = {l["event_type"]: int(l["count"]) for l in ler_csv(temp("event_counts.csv"))}

        with open(temp("catalog_query.json"), encoding="utf-8") as arquivo:
            produtos_por_categoria = json.load(arquivo)

        usuarios_com_receita = len(ler_csv(temp("revenue_by_user.csv")))

        ranking = sorted(ler_csv(temp("top_categories.csv")), key=lambda l: int(l["rank"]))
        categorias_ranqueadas = [l["category"] for l in ranking]
        top_category = categorias_ranqueadas[0] if categorias_ranqueadas else None

        with open(temp("ml_metrics.json"), encoding="utf-8") as arquivo:
            ml_accuracy = json.load(arquivo)["accuracy"]

        sentiment_counts = {"neg": 0, "neu": 0, "pos": 0}
        for linha in ler_csv(temp("sentiment.csv")):
            sentiment_counts[linha["sentiment"]] += 1

        resumo = {
            "event_counts": event_counts,
            "products_por_categoria": produtos_por_categoria,
            "usuarios_com_receita": usuarios_com_receita,
            "categorias_ranqueadas": categorias_ranqueadas,
            "top_category": top_category,
            "ml_accuracy": ml_accuracy,
            "sentiment_counts": sentiment_counts,
        }

    with open(saida, "w", encoding="utf-8") as arquivo:
        json.dump(resumo, arquivo, ensure_ascii=False, sort_keys=True, indent=2)
        arquivo.write("\n")