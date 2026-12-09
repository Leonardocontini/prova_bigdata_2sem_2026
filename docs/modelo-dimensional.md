# Modelo dimensional: MercadoFacil

Modelo em estrela (esquema estrela) para análise de comportamento e receita. O DDL está em
`docs/modelo-dimensional.sql` (PostgreSQL). Este é um **modelo proposto**: ele não foi carregado nem executado
no pipeline da prova. As tabelas gold do `aws-lab` são agregados que podem ser derivados dele (seção 7).

```mermaid
erDiagram
    dim_data        ||--o{ fato_evento : data_sk
    dim_usuario     ||--o{ fato_evento : usuario_sk
    dim_produto     ||--o{ fato_evento : produto_sk
    dim_tipo_evento ||--o{ fato_evento : tipo_evento_sk
    dim_produto     ||--o{ fato_review : produto_sk
```

## 1. Processo de negócio

Navegação e compra no marketplace: o usuário visualiza um produto, coloca no carrinho e compra. As perguntas do
negócio são de receita (quanto, de quê, quando) e de funil (quantos visualizam, quantos compram).

## 2. Grão

**Cada linha de `fato_evento` é um evento individual de um usuário sobre um produto** (`view`, `add_to_cart`
ou `purchase`), identificado por `event_id`.

Por que esse grão e não outro:

- **É o menor nível disponível** nos dados (`events`). Do evento é possível agregar para dia, categoria, usuário ou
  qualquer combinação, e o contrário não vale: uma tabela já agregada não volta ao evento.
- **Só compras não responderia ao funil.** As compras são ~9,9% dos eventos (1.987 de 20.000, medido). Uma tabela só
  de compras seria dez vezes menor, mas perderia as visualizações e os carrinhos, então não daria para calcular a taxa
  de conversão nem o abandono de carrinho.
- **Custo assumido:** é a tabela maior do modelo. Com a premissa de 5 milhões de eventos por dia
  (`docs/fundamentos.md`), seriam ≈ 1,8 bilhão de linhas por ano. A mitigação é particionar a tabela por `data_sk`
  (por mês) e usar armazenamento colunar.

O grão de `fato_review` é uma avaliação de produto (`review_id`).

## 3. Tabela fato

### `fato_evento`

| Coluna | Tipo | Papel |
|---|---|---|
| `event_id` | VARCHAR(20), PK | Dimensão degenerada: identificador do evento, sem tabela própria. Garante um registro por evento |
| `data_sk`, `usuario_sk`, `produto_sk`, `tipo_evento_sk` | chaves estrangeiras | Ligam às dimensões |
| `ts_evento` | TIMESTAMP (UTC) | Instante exato, convertido do `ts` em epoch (a hora do dia fica aqui) |
| `qtd_evento` | SMALLINT = 1 | Medida: contagem de eventos |
| `preco_evento` | NUMERIC(12,2) | Medida: preço registrado no evento |
| `receita` | NUMERIC(14,2) | Medida: `preco_evento` quando o evento é compra, 0 nos demais |

**Aditividade das medidas**

| Medida | Pode somar? | Observação |
|---|---|---|
| `qtd_evento` | Sim, em qualquer dimensão | Base das contagens por tipo |
| `receita` | Sim, em qualquer dimensão | Já vale 0 fora das compras, então `SUM(receita)` é a receita correta |
| `preco_evento` | **Não** entre tipos de evento | Visualizações e carrinhos também carregam preço. Somá-lo não é receita. Serve para média, mínimo e máximo |

A coluna `receita` separada existe justamente para que ninguém some o `preco_evento` de todos os eventos por engano.

### `fato_review` (extensão)

Medidas: `rating` (não aditiva, usar média), `qtd_review` (aditiva), `qtd_tokens` e `sentimento` (`pos`, `neu`, `neg`,
calculado pelo estágio `nlp`). Liga só a `dim_produto`: a review da origem não tem usuário nem data.

## 4. Dimensões e chaves

| Dimensão | Chave natural | Chave substituta (surrogate) | Atributos |
|---|---|---|---|
| `dim_data` | `data` | `data_sk` = AAAAMMDD (inteiro) | ano, trimestre, mês, dia, dia da semana, fim de semana |
| `dim_usuario` | `user_id` | `usuario_sk` (identidade) | `user_bucket` (= `user_id` mod 10, usado no ML) |
| `dim_produto` | `product_id` | `produto_sk` (identidade) | categoria, marca, título, preço de catálogo, vigência |
| `dim_tipo_evento` | `tipo_evento` | `tipo_evento_sk` (1 a 3) | `eh_compra`, ordem no funil |

**Por que chave substituta e não o `product_id` direto:**

1. **Histórico.** `dim_produto` é SCD tipo 2: se um produto mudar de categoria ou de preço, ganha uma nova linha
   (`vigente_de`, `vigente_ate`, `versao_atual`), e os eventos antigos continuam apontando para a versão que valia
   na época. Com a chave natural, a receita histórica mudaria de categoria retroativamente. Nos dados gerados o
   catálogo não muda, então hoje cada produto tem uma única versão.
2. **Independência da origem.** Se o sistema de origem reaproveitar ou reformatar um `product_id`, o warehouse não quebra.
3. **Membro "desconhecido".** O `produto_sk = -1` recebe eventos de um `product_id` que não existe no catálogo.
   Isso corrige uma limitação que registrei no estágio `sql`, em que o `INNER JOIN` descartava essas linhas em silêncio:
   no modelo, elas ficam na fato, na categoria `desconhecida`, e a receita não some.

**`dim_usuario`:** o dado só conhece o `user_id`, um número de 1000 a 1049, ou seja, 50 usuários distintos
(lido no `gerar_dados.py`). Não há nome, região nem idade, então a dimensão é quase só a chave. Mantive-a como
tabela própria para receber atributos futuros e mantive-a **pseudonimizada**: nenhum dado pessoal direto entra nela
(ver a seção de privacidade em `docs/fundamentos.md`).

**`dim_data`:** o `ts` vem em epoch (segundos). `data_sk` é derivado dele (AAAAMMDD) e o instante completo fica em
`ts_evento`. Optei por não criar `dim_hora`: a hora do dia sai de `EXTRACT(HOUR FROM ts_evento)` quando necessária.

**`dim_tipo_evento`:** tabela pequena (3 linhas) em vez de uma coluna de texto na fato, para guardar a regra de
negócio `eh_compra` num único lugar.

## 5. Mapeamento da origem

| Origem | Destino |
|---|---|
| `events.event_id` | `fato_evento.event_id` |
| `events.user_id` | `dim_usuario.user_id`, por meio de `usuario_sk` |
| `events.product_id` | `dim_produto.product_id`, por meio de `produto_sk` (inexistente: `-1`) |
| `events.event_type` | `dim_tipo_evento.tipo_evento` |
| `events.price` | `fato_evento.preco_evento`; `receita` = `price` se for `purchase`, senão 0 |
| `events.ts` | `fato_evento.ts_evento` (UTC) e `data_sk` |
| `products.*` | `dim_produto` |
| `reviews.*` e `sentiment.csv` | `fato_review` |

A carga parte da **camada silver**, que já entregou os eventos tipados, sem duplicatas e com `price > 0`.
Por isso a fato pode ter `PRIMARY KEY (event_id)` e `CHECK (preco_evento > 0)`.

## 6. Consulta analítica

**Pergunta de negócio:** *quais categorias mais faturam em um mês e qual a taxa de conversão
(compras ÷ visualizações) de cada uma?*

Escolhi essa pergunta porque usa a fato inteira (os três tipos de evento) e três dimensões, e porque ela é
a que um gestor faria para decidir onde investir em divulgação: uma categoria pode faturar bastante e converter mal,
ou o contrário.

```sql
WITH base AS (
    SELECT p.categoria,
           SUM(CASE WHEN t.tipo_evento = 'view'        THEN f.qtd_evento ELSE 0 END) AS visualizacoes,
           SUM(CASE WHEN t.tipo_evento = 'add_to_cart' THEN f.qtd_evento ELSE 0 END) AS carrinhos,
           SUM(CASE WHEN t.eh_compra                   THEN f.qtd_evento ELSE 0 END) AS compras,
           SUM(f.receita)                                                            AS receita
    FROM fato_evento f
    JOIN dim_produto     p ON p.produto_sk     = f.produto_sk
    JOIN dim_tipo_evento t ON t.tipo_evento_sk = f.tipo_evento_sk
    JOIN dim_data        d ON d.data_sk        = f.data_sk
    WHERE d.ano = 2024
      AND d.mes = 1
    GROUP BY p.categoria
)
SELECT categoria, visualizacoes, carrinhos, compras,
       ROUND(100.0 * compras / NULLIF(visualizacoes, 0), 2) AS taxa_conversao_pct,
       receita
FROM base
ORDER BY receita DESC;
```

- Cada linha do resultado é uma categoria. O `NULLIF` evita divisão por zero em categorias sem visualizações.
- Os filtros `ano` e `mes` vêm de `dim_data`: é a dimensão que permite recortar por período sem mexer na fato.

**Verificação com os dados da prova:** ao carregar a amostra, a coluna `receita` deve coincidir com o
`revenue_by_category.csv` do estágio `sql` (eletrônicos 679,58; livros 885,52; moda 251,16). As 60 linhas da
amostra caem todas em 01/01/2024, então o filtro `ano = 2024, mes = 1` as inclui por inteiro.
[PREENCHER com a saída real da consulta depois de carregar a amostra]

O arquivo `modelo-dimensional.sql` traz também uma segunda consulta, sobre `fato_review`: os produtos com
mais reviews negativas.

## 7. Relação com o pipeline

As tabelas gold implementadas no `aws-lab` são agregados deste modelo:

- `receita_por_categoria` equivale a `SUM(receita)` agrupado por `dim_produto.categoria`.
- `conversao_por_categoria` equivale à consulta da seção 6, sem o filtro de período.

## 8. Limitações

- O modelo não foi executado no pipeline: o DDL foi escrito para PostgreSQL e as consultas dependem da carga.
- `dim_usuario` quase não tem atributos, porque os dados não trazem nenhum.
- `fato_review` não tem data nem usuário, porque a origem não os fornece. Por isso não dá para analisar reviews no tempo.
- O SCD tipo 2 não é exercitado pelos dados gerados, que têm catálogo estático.
- A fato de eventos é grande. Em escala real exige particionamento por data e armazenamento colunar.