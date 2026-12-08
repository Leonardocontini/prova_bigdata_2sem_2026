# Visualização da receita por categoria

> **Nota sobre os dados:** `saida/dashboard_dataset.csv` não estava disponível na pasta recebida. Para não apresentar números inventados como se fossem da MercadoFacil, os gráficos abaixo usam um **benchmark público aproximado** do Brazilian E-Commerce Public Dataset da Olist (2016–2018). Não são resultados da amostra da prova e devem ser regenerados com `dashboard_dataset.csv` quando ele estiver disponível.

## Gráfico 1 — Concentração de receita

![Participação da receita: nove maiores categorias versus demais categorias](img/concentracao_receita.png)

- **Pergunta de negócio:** Quais categorias concentram a maior parte da receita?
- **Leitura:** Em uma análise pública do conjunto Olist, as nove maiores entre mais de 70 categorias respondem por cerca de 57% da receita; as demais ficam com aproximadamente 43%.
- **Justificativa do tipo:** A rosca resume a participação de dois grupos que compõem o todo e destaca a concentração. Para comparar cada categoria individualmente, barras seriam mais precisas; esse detalhamento depende do CSV real.
- **Base:** participação aproximada publicada em uma análise do conjunto Olist. Os percentuais foram arredondados.

## Gráfico 2 — Receita média por grupo de categorias

![Receita média por categoria nos grupos top 9 e demais](img/media_receita_grupos.png)

- **Pergunta de negócio:** A receita média por categoria é equilibrada entre as categorias líderes e a cauda longa?
- **Leitura:** Usando a receita total aproximada de R$ 13,18 milhões reportada para o conjunto Olist e a participação de 57%, a média estimada é de cerca de **R$ 835 mil** por categoria no grupo das nove líderes e **R$ 93 mil** nas demais (estimativa ilustrativa; ver conta abaixo).
- **Justificativa do tipo:** Barras horizontais facilitam comparar os dois valores e ler os rótulos. A escala comum deixa clara a diferença entre a média das líderes e a média da cauda longa.
- **Cálculo:** `R$ 13,18 mi × 57% ÷ 9 ≈ R$ 835 mil`; `R$ 13,18 mi × 43% ÷ 61 ≈ R$ 93 mil`. Para a conta, “mais de 70” foi aproximado para 70 categorias, portanto 61 categorias fora do top 9. O resultado é uma média de grupo, não receita de categoria individual.

## Uso dos resultados da prova

Assim que `saida/dashboard_dataset.csv` estiver disponível, os gráficos devem ser refeitos diretamente desse arquivo. No primeiro, somar `pct_share` das categorias do recorte de líderes e comparar com o restante; no segundo, exibir `revenue` por `category`, ordenado por `rank`. Isso evita misturar o benchmark externo com os resultados sintéticos da MercadoFacil.

**Fontes do benchmark:** [análise do conjunto Olist com concentração por categoria e receita total](https://github.com/pai-puella/sql-ecommerce-sales-analysis) e [análise de vendas Olist que reporta R$ 1,23 milhão em Health & Beauty](https://github.com/amit690/olist-ecommerce-sql-analysis/blob/main/sql_file/04_revenue_analysis.sql). São análises públicas de terceiros sobre dados históricos; valores e metodologias podem divergir e não representam o mercado atual nem a MercadoFacil.
