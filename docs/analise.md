# Análise

## 1. Resultados

### Amostra (60 eventos, 10 produtos, 15 reviews)

| Resultado | Valor |
|---|---|
| Eventos por tipo | `view` 40, `add_to_cart` 14, `purchase` 6 |
| Usuários com ao menos uma compra | 6 (uma compra por usuário) |
| Produtos por categoria | eletrônicos 4, livros 3, moda 3 |
| Receita por categoria | livros 885,52; eletrônicos 679,58; moda 251,16 |
| Categoria líder | livros: 205,94 a mais que a segunda (eletrônicos), ou 48,76% do total |
| Participação (`pct_share`) | 48,76% + 37,42% + 13,83% = 100,01% (arredondamento) |
| Acurácia do modelo | 0,9444 |
| Sentimento | 10 `neg`, 3 `neu`, 2 `pos` |

Só 3 das 5 categorias do gerador aparecem na amostra, porque há apenas 10 produtos.


## 2. Avaliação crítica do modelo

**Linha de base escolhida: classificador que sempre prevê a classe majoritária** (`DummyClassifier`,
`most_frequent`). Escolhi essa porque a classe positiva é rara: só ~10% dos eventos são compras
(6 de 60 na amostra; 1.987 de 20.000 em escala, ou 9,9%). Um "modelo" que nunca prevê conversão já acerta ~90%.

| | Acurácia |
|---|---|
| Baseline, amostra (conjunto de teste de 18 exemplos) | 0,886 |
| Árvore de decisão, amostra | 0,9444 (17 acertos em 18) |
| Baseline, escala | 32 (≈ 0,90) |
| Árvore de decisão, escala | 0,944 |

Na amostra, o conjunto de teste tem 18 exemplos e cada erro
vale 5,6 pontos percentuais, então a diferença para a baseline pode ser um único exemplo, e não prova
que o modelo aprendeu algo. Em escala, as features são independentes do rótulo (o gerador sorteia o tipo do
evento sem olhar preço, produto nem usuário), então não há sinal a aprender. Uma árvore sem limite de
profundidade tende a decorar o ruído e ficar *abaixo* da baseline.

A acurácia sozinha é uma métrica ruim aqui. Para a classe rara, eu usaria precisão, recall e F1 da classe
`converteu = 1`.

### Por que `event_type_idx` não pode ser feature

`converteu` vale 1 exatamente quando o evento é `purchase`, e `event_type_idx` é o tipo do evento em número.
Incluí-la daria ao modelo o próprio rótulo (vazamento de dados): ele acertaria ~100% sem aprender nada.
Na prática, o tipo do evento só é conhecido depois que a compra acontece, então não está disponível no
momento em que se quer prever a conversão.

## 3. Sentimento vs. rating

| rating | neg | neu | pos |
|---|---|---|---|
| 1 a 2 | 8 | 0| 0 |
| 3 | 5 | 0 | 0 |
| 4 a 5 | 0 | 0 | 6 |

Rating médio por sentimento: neg 8, neu 0, pos 6.

Leitura: pelo código do gerador, o `rating` é sorteado a partir do sentimento da frase (positiva: 4 a 5,
negativa: 1 a 2, neutra: 3), e cada uma das 9 frases fixas cai no sentimento do léxico que lhe corresponde.
Por isso a concordância esperada é de 100%. [CONFIRMAR no cruzamento acima.] Isso não é uma boa notícia
sobre o método: o gerador e o léxico foram feitos para combinar. Em reviews reais, essa concordância seria
bem menor.

## 4. Limitações da abordagem de sentimento e melhorias

- **Negação:** "nao gostei" tem um negativo (`nao`) e um positivo (`gostei`), dá empate e vira `neu`,
  embora seja negativa. "nao recomendo" só é `neg` quando há outros tokens negativos para vencer o `recomendo`.
- **Contexto e ironia:** o método conta palavras isoladas, então não distingue "muito bom" de "muito ruim"
  (`muito` é positivo na lista).
- **Normalização:** a comparação é exata. "Excelente!" (maiúscula e pontuação) e "otimo" (sem acento) não casam
  com `excelente` e `otima`. Os dados do gerador não têm esse problema, mas reviews reais teriam.
- **Cobertura do léxico:** são 14 palavras positivas e 9 negativas. Qualquer outra palavra é ignorada, e o texto
  sem nenhuma delas vira `neu`, mesmo quando é opinativo.
- **Pesos iguais:** todas as palavras valem 1, então "pessimo" e "ruim" pesam o mesmo.

**O que eu melhoraria:**
1. Normalizar o texto (minúsculas, remoção de acentos e pontuação) antes de comparar com o léxico.
2. Tratar negação invertendo a polaridade do token seguinte a "nao".
3. Treinar um classificador supervisionado (TF-IDF e regressão logística), usando o `rating` como rótulo,
   com validação separada para medir se supera o léxico.