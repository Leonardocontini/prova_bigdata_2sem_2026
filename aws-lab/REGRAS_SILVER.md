# Regras da camada silver

Job: `aws-lab/job/etl.py`. Entrada: `raw/events.jsonl` e `raw/products.parquet`.
Saída: `silver/events`, `silver/products`, `quarentena/events` e `gold/*`.

## Propósito das camadas

- **raw**: os arquivos do dataset enviados sem alteração. Serve de fonte de verdade para reprocessar.
- **silver**: dados tipados e validados, sem duplicatas. É a base confiável para qualquer análise.
- **gold**: tabelas de negócio prontas para consulta no Athena.
- **quarentena**: registros rejeitados, guardados com o motivo, para auditoria e correção na origem.

## Regras de eventos

Cada linha recebe no máximo um motivo, na ordem abaixo. A primeira regra que falha decide, então
uma linha rejeitada por uma regra não é contada de novo por outra.

| Ordem | Motivo na quarentena | O que rejeita | Por quê |
|---|---|---|---|
| 1 | `json_invalido` | Linha que não é um JSON válido (o texto original vai em `linha_corrompida`). | Não dá para extrair campos de uma linha quebrada. |
| 2 | `campo_nulo` | Qualquer um dos 6 campos ausente, nulo ou em branco. | Evento incompleto não pode ser atribuído a usuário, produto ou momento. |
| 3 | `tipo_invalido` | `user_id`, `product_id` ou `ts` que não são inteiros, ou `price` que não é número. | A leitura é feita com tudo como texto, para um valor ruim não derrubar o job. |
| 4 | `event_type_fora_do_dominio` | `event_type` diferente de `view`, `add_to_cart` e `purchase`. | Só esses três tipos têm significado para o negócio. |
| 5 | `preco_invalido` | `price` menor ou igual a 0. | Preço negativo é erro; preço zero também foi tratado como inválido (decisão minha, o enunciado não define). |
| 6 | `duplicado` | Segunda ocorrência em diante de um mesmo `event_id`. | Um evento contado duas vezes infla a receita. Fica a primeira por `ts`, com desempate fixo. |

A deduplicação só atua sobre linhas que passaram nas regras 1 a 5.

## Tipos na silver

`user_id`, `product_id` e `ts` em `long`, `price` em `double`, `event_id` e `event_type` em texto.

## Regras de produtos

- Descarta produtos com `product_id` ou `category` nulos.
- Mantém um registro por `product_id` (`dropDuplicates`).
- Não há quarentena de produtos. Limitação: se houver duplicado, o registro mantido não é determinístico.

## Decisão sobre eventos de produto inexistente

Esses eventos são válidos e ficam na silver. Na gold, o `INNER JOIN` com produtos os deixa de fora
(mesma regra do estágio `sql`), então a receita da gold pode ser menor que a soma de todas as compras.

## Tabelas gold

- `receita_por_categoria`: soma de `price` dos eventos `purchase`, por categoria, em `DECIMAL(38,6)` arredondada a 2 casas.
- `conversao_por_categoria`: `views`, `add_to_cart`, `purchases` e `taxa_conversao_pct` (compras ÷ views × 100, 2 casas; nula se não houver views).

## Resultado nos dados gerados

Preencha depois de rodar o job (local e na AWS): linhas em raw, em silver e em quarentena, por motivo.
O dataset gerado pelo `gerar_dados.py` não tem sujeira (0 nulos, 0 negativos, 0 duplicatas, 3 tipos de evento),
então as regras são preventivas e foram provadas com um arquivo sujo feito à mão em `tests/test_etl.py`.