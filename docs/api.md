# API de consulta

Serviço HTTP local, só de leitura, que expõe os resultados dos estágios anteriores.
Implementado com `ThreadingHTTPServer` da biblioteca padrão do Python (uma thread por requisição).
A escolha está justificada em `docs/DECISOES.md`.

## Como subir

A API roda dentro do container, em primeiro plano, até ser encerrada (`Ctrl+C`).

Entrada: um diretório com `revenue_by_category.csv`, `top_categories.csv`, `dashboard_dataset.csv` e
`pipeline_summary.json`. A API lê os arquivos uma vez, na inicialização, e nunca escreve nada.
Ela usa `revenue_by_category.csv`, `dashboard_dataset.csv` e `pipeline_summary.json`; se algum desses
faltar, o servidor não sobe e o comando termina com código 1.

Porta padrão (8000), com os resultados da pasta `saida/` (na raiz do repositório):

```bash
docker run --rm -p 8000:8000 -v "$PWD/saida:/saida:ro" mercadofacil ./run.sh api --input /saida
```

Outra porta (9000): a porta publicada (`-p`) e a do `--port` têm de ser a mesma.

```bash
docker run --rm -p 9000:9000 -v "$PWD/saida:/saida:ro" mercadofacil ./run.sh api --input /saida --port 9000
```

Para encerrar: `Ctrl+C` no terminal em que a API roda, ou `docker stop <container>`.

## Como saber que está pronta

```bash
curl -s localhost:8000/health
```

Resposta esperada: `{"status": "ok"}`. Para esperar até 30 segundos:

```bash
for i in $(seq 1 30); do curl -sf localhost:8000/health && break; sleep 1; done
```

## Formato geral

- Todas as respostas são JSON em UTF-8, com as chaves ordenadas (`Content-Type: application/json; charset=utf-8`).
- `revenue` e `pct_share` são texto com 2 casas decimais; `rank` é inteiro.
- Só o método `GET` é aceito.

## Endpoints

### `GET /health`
Verifica se o serviço está de pé.

```bash
curl -s localhost:8000/health
```
```json
{"status": "ok"}
```

### `GET /receita-por-categoria`
Lista a receita de cada categoria, ordenada por `category`.

```bash
curl -s localhost:8000/receita-por-categoria
```
```json
[{"category": "eletronicos", "revenue": "679.58"}, {"category": "livros", "revenue": "885.52"}, {"category": "moda", "revenue": "251.16"}]
```

### `GET /receita-por-categoria/{categoria}`
Devolve a receita de uma categoria. Nomes com espaço devem ir codificados na URL (`%20`).
Se a categoria não existir, responde `404`.

```bash
curl -s localhost:8000/receita-por-categoria/livros
```
```json
{"category": "livros", "revenue": "885.52"}
```

### `GET /top-categorias`
Conteúdo de `dashboard_dataset.csv`, ordenado por `rank`.

```bash
curl -s localhost:8000/top-categorias
```
```json
[{"category": "livros", "pct_share": "48.76", "rank": 1, "revenue": "885.52"}, {"category": "eletronicos", "pct_share": "37.42", "rank": 2, "revenue": "679.58"}, {"category": "moda", "pct_share": "13.83", "rank": 3, "revenue": "251.16"}]
```

### `GET /resumo`
Conteúdo de `pipeline_summary.json`.

```bash
curl -s localhost:8000/resumo
```
```json
{"categorias_ranqueadas": ["livros", "eletronicos", "moda"], "event_counts": {"add_to_cart": 14, "purchase": 6, "view": 40}, "ml_accuracy": 0.9444, "products_por_categoria": {"eletronicos": 4, "livros": 3, "moda": 3}, "sentiment_counts": {"neg": 10, "neu": 3, "pos": 2}, "top_category": "livros", "usuarios_com_receita": 6}
```

## Erros

Todo erro devolve `{"erro": "<mensagem>"}`.

| Situação | Status | Corpo |
|---|---|---|
| Categoria inexistente | `404` | `{"erro": "categoria não encontrada: inexistente"}` |
| Caminho inexistente | `404` | `{"erro": "caminho não encontrado"}` |
| Método diferente de GET em caminho existente | `405` | `{"erro": "método não permitido"}` |

O `405` traz também o cabeçalho `Allow: GET`.

```bash
curl -i localhost:8000/receita-por-categoria/inexistente
```
```
HTTP/1.0 404 Not Found
Content-Type: application/json; charset=utf-8

{"erro": "categoria não encontrada: inexistente"}
```

```bash
curl -i localhost:8000/nada
```
```
HTTP/1.0 404 Not Found
Content-Type: application/json; charset=utf-8

{"erro": "caminho não encontrado"}
```

```bash
curl -i -X POST localhost:8000/health
```
```
HTTP/1.0 405 Method Not Allowed
Content-Type: application/json; charset=utf-8
Allow: GET

{"erro": "método não permitido"}
```

## Concorrência

Cada requisição é atendida em uma thread própria, então uma conexão lenta ou parada não bloqueia as outras.
Verificado com 50 requisições ao `/health`, 20 em paralelo, todas com status `200`:

```bash
seq 1 50 | xargs -P 20 -I{} curl -s -o /dev/null -w "%{http_code}\n" localhost:8000/health | sort | uniq -c
```
```
     50 200
```

## Testes

Os testes estão em `tests/test_api.py` e cobrem os cinco endpoints, os erros 404 e 405, categorias com
espaço no nome, requisições concorrentes e uma conexão parada que não bloqueia as demais.

```bash
docker run --rm -e PYTHONPATH=/app/src mercadofacil python -m pytest tests/test_api.py -q
```

## Limitações

Sem autenticação nem TLS. Uma thread por requisição não escala para milhares de conexões simultâneas.
Os dados são lidos só na inicialização: se os arquivos mudarem, é preciso reiniciar a API.