import csv
import json
import os
import signal
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

PREFIXO = "/receita-por-categoria/"


def ler_csv(caminho):
    with open(caminho, encoding="utf-8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def carregar_dados(pasta):
    receita = sorted(
        (
            {"category": l["category"], "revenue": l["revenue"]}
            for l in ler_csv(os.path.join(pasta, "revenue_by_category.csv"))
        ),
        key=lambda item: item["category"],
    )
    top = sorted(
        (
            {
                "category": l["category"],
                "revenue": l["revenue"],
                "rank": int(l["rank"]),
                "pct_share": l["pct_share"],
            }
            for l in ler_csv(os.path.join(pasta, "dashboard_dataset.csv"))
        ),
        key=lambda item: item["rank"],
    )
    with open(os.path.join(pasta, "pipeline_summary.json"), encoding="utf-8") as arquivo:
        resumo = json.load(arquivo)
    return {"receita": receita, "top": top, "resumo": resumo}


class Manipulador(BaseHTTPRequestHandler):
    def responder(self, status, corpo, cabecalhos=None):
        dados = json.dumps(corpo, ensure_ascii=False, sort_keys=True).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(dados)))
        for nome, valor in (cabecalhos or {}).items():
            self.send_header(nome, valor)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(dados)

    def rotear(self):
        caminho = urlsplit(self.path).path
        dados = self.server.dados
        if caminho == "/health":
            return 200, {"status": "ok"}
        if caminho == "/receita-por-categoria":
            return 200, dados["receita"]
        if caminho == "/top-categorias":
            return 200, dados["top"]
        if caminho == "/resumo":
            return 200, dados["resumo"]
        if caminho.startswith(PREFIXO):
            bruto = caminho[len(PREFIXO):]
            if bruto and "/" not in bruto:
                nome = unquote(bruto)
                for item in dados["receita"]:
                    if item["category"] == nome:
                        return 200, item
                return 404, {"erro": f"categoria não encontrada: {nome}"}
        return None

    def tratar(self):
        resultado = self.rotear()
        if resultado is None:
            self.responder(404, {"erro": "caminho não encontrado"})
            return
        if self.command != "GET":
            self.responder(405, {"erro": "método não permitido"}, {"Allow": "GET"})
            return
        status, corpo = resultado
        self.responder(status, corpo)

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = tratar


class Servidor(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, endereco, dados):
        super().__init__(endereco, Manipulador)
        self.dados = dados


def criar_servidor(entrada, porta):
    return Servidor(("0.0.0.0", porta), carregar_dados(entrada))


def executar(entrada, porta):
    servidor = criar_servidor(entrada, porta)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()