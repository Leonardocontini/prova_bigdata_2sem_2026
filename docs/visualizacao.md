# Visualização

Os dois gráficos são de pizza e usam dados reais da amostra gerados pelo pipeline: a receita por
categoria vem do `dashboard_dataset.csv` e o sentimento dos reviews vem da saída do estágio `nlp`.

## Gráfico 1: participação de cada categoria na receita

![Participação de cada categoria na receita](img/participacao_faturamento.png)

- **Pergunta de negócio:** a receita da MercadoFacil está concentrada em uma categoria dominante ou
  é equilibrada entre as categorias?
- **Leitura:** nenhuma categoria passa de 50% da receita (Livros tem 48,76%), mas Livros e
  Eletrônicos juntas respondem por cerca de 86%, e Moda fica com 13,83%.
- **Por que pizza:** a pergunta é sobre a parte de cada categoria no todo, e a pizza mostra isso
  diretamente, porque as fatias somam 100% da receita (R$ 1.816,26 na amostra). Com apenas 3
  categorias de tamanhos bem diferentes, as fatias são fáceis de distinguir, e cada rótulo traz o
  valor em reais e o percentual. Com muitas categorias ou fatias parecidas, as barras seriam melhores.

## Gráfico 2: distribuição de sentimentos dos reviews

![Distribuição de sentimentos dos reviews](img/sentimentos_pizza.png)

- **Pergunta de negócio:** que parte dos reviews é negativa, neutra e positiva?
- **Leitura:** dos 15 reviews da amostra, 66,67% são negativos (10), 20,00% neutros (3) e 13,33%
  positivos (2); os negativos sozinhos formam mais de dois terços do total.
- **Por que pizza:** a pergunta é sobre a proporção de cada sentimento no total de reviews. Com 3
  fatias de tamanhos bem diferentes, a proporção aparece à primeira vista, e o rótulo mostra a
  contagem e o percentual. As cores vermelha, cinza e verde seguem a convenção negativo, neutro e
  positivo.

## Observações

- Os percentuais de receita vêm da coluna `pct_share` do `dashboard_dataset.csv`. Os valores
  arredondados (48,76 + 37,42 + 13,83) somam 100,01, por causa do arredondamento de cada linha em
  2 casas. Os de sentimento (66,67 + 20,00 + 13,33) somam 100,00.
- A amostra tem 3 categorias, embora o gerador defina 5. O gráfico 1 reflete as 3 categorias
  presentes nos 10 produtos da amostra.
- Com apenas 15 reviews, cada review vale 6,67 pontos percentuais. A distribuição é descritiva e não
  permite generalizar para a base completa.
- O sentimento vem de um léxico de palavras (estágio `nlp`), que não trata negação nem pontuação. A
  predominância de negativos mostra o que o léxico classificou, e não necessariamente a opinião dos
  clientes.
- Os gráficos foram gerados com `matplotlib`, que não faz parte do `requirements.txt`. Os scripts
  estão em `scripts/`: `grafico_participacao.py` e `grafico_sentimentos_pizza.py`.