import json
import socket
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pytest

from mercadofacil.estagios.api import criar_servidor


@pytest.fixture
def base(tmp_path):
    (tmp_path / "revenue_by_category.csv").write_text(
        "category,revenue\nmoda,251.16\ncasa e jardim,10.50\nlivros,885.52\n", encoding="utf-8"
    )
    (tmp_path / "top_categories.csv").write_text(
        "category,revenue,rank\nlivros,885.52,1\nmoda,251.16,2\n", encoding="utf-8"
    )
    (tmp_path / "dashboard_dataset.csv").write_text(
        "category,revenue,rank,pct_share\nmoda,251.16,2,22.10\nlivros,885.52,1,77.90\n",
        encoding="utf-8",
    )
    (tmp_path / "pipeline_summary.json").write_text(
        json.dumps({"top_category": "livros"}), encoding="utf-8"
    )
    servidor = criar_servidor(str(tmp_path), 0)
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_address[1]}"
    servidor.shutdown()
    servidor.server_close()


def chamar(url, metodo="GET"):
    pedido = urllib.request.Request(url, method=metodo, data=b"" if metodo != "GET" else None)
    try:
        with urllib.request.urlopen(pedido, timeout=5) as resposta:
            return resposta.status, json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as erro:
        return erro.code, json.loads(erro.read().decode("utf-8"))


def test_health(base):
    assert chamar(base + "/health") == (200, {"status": "ok"})


def test_receita_ordenada_por_categoria(base):
    status, corpo = chamar(base + "/receita-por-categoria")
    assert status == 200
    assert [i["category"] for i in corpo] == ["casa e jardim", "livros", "moda"]
    assert corpo[1] == {"category": "livros", "revenue": "885.52"}


def test_categoria_existente_e_com_espaco(base):
    assert chamar(base + "/receita-por-categoria/livros")[1] == {
        "category": "livros",
        "revenue": "885.52",
    }
    status, corpo = chamar(base + "/receita-por-categoria/casa%20e%20jardim")
    assert status == 200 and corpo["revenue"] == "10.50"


def test_categoria_inexistente(base):
    status, corpo = chamar(base + "/receita-por-categoria/nada")
    assert status == 404 and "erro" in corpo


def test_top_categorias_ordenado_por_rank(base):
    status, corpo = chamar(base + "/top-categorias")
    assert status == 200
    assert [i["rank"] for i in corpo] == [1, 2]
    assert corpo[0]["pct_share"] == "77.90"


def test_resumo(base):
    assert chamar(base + "/resumo") == (200, {"top_category": "livros"})


def test_caminho_inexistente(base):
    status, corpo = chamar(base + "/nada")
    assert status == 404 and "erro" in corpo


def test_metodo_nao_permitido(base):
    status, corpo = chamar(base + "/health", "POST")
    assert status == 405 and "erro" in corpo


def test_requisicoes_concorrentes(base):
    with ThreadPoolExecutor(max_workers=20) as pool:
        resultados = list(pool.map(lambda _: chamar(base + "/health")[0], range(60)))
    assert resultados == [200] * 60


def test_conexao_parada_nao_bloqueia_outras(base):
    porta = int(base.rsplit(":", 1)[1])
    parada = socket.create_connection(("127.0.0.1", porta))
    try:
        assert chamar(base + "/health") == (200, {"status": "ok"})
    finally:
        parada.close()