import json

CAMPOS = ["product_id", "category", "brand", "price", "title"]


def normalizar(item):
    return {
        "product_id": int(item["product_id"]),
        "category": item["category"],
        "brand": item["brand"],
        "price": float(item["price"]),
        "title": item["title"],
    }


def parse(texto):
    return [normalizar(item) for item in json.loads(texto)]


def imprimir(produtos):
    return json.dumps(produtos, ensure_ascii=False, indent=2)