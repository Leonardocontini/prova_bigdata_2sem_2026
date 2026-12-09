# Decisões técnicas

Legenda: **(medido)** = número obtido nas minhas execuções; **(estimado)** = média ou extrapolação a partir do medido, a ser substituída quando eu medir.

Dados de referência (medidos): a amostra tem 60 eventos, 10 produtos e 15 reviews. O dataset em escala pequeno (`--volume 20000`) tem 20.000 eventos, 1.000 produtos e 5.000 reviews. Nele, `events.jsonl` ocupa ~2,5 MB (~125 bytes por linha) e `events.parquet` ~421 KB. Extrapolando para 5.000.000 de eventos: ~625 MB em JSONL (estimado).

---

## Ambiente de execução (Dockerfile e run.sh)
- **Problema:** a correção constrói a imagem do meu `Dockerfile` e roda `./run.sh` sem rede, com Python 3.10, JDK 17 e as versões do `requirements.txt`.
- **Escolha:** imagem base `python:3.10-slim-bookworm`, com `openjdk-17-jre-headless` e `procps` instalados via `apt`, e dependências instaladas com `pip install -r requirements.txt` durante o build. O `run.sh` é fino e delega a `python -m mercadofacil.cli`, que valida argumentos com `argparse`.
- **Alternativas consideradas:** partir de uma imagem com JDK 17 e instalar o Python 3.10 por cima; escrever o despachante inteiro em bash.
- **Por que a escolha:** o Debian bookworm traz o `openjdk-17` no repositório padrão, então a instalação é uma linha. O pyspark 3.5.1 exige uma JVM e o `procps` fornece o `ps`, usado pelos scripts do Spark. O `argparse` devolve código diferente de 0 para estágio desconhecido (2) e para entrada inexistente (1), o que testei no container (medido).
- **Limitações e riscos:** a imagem fica grande por causa do JDK e do pyspark. Cada chamada do `run.sh` inicia um interpretador Python novo, e o Spark leva cerca de 4 a 8 s para subir (medido pelo horário do log da validação).
- **O que mudaria em outro cenário:** em produção eu fixaria o digest da imagem base para builds reprodutíveis e usaria build em múltiplos estágios para reduzir o tamanho.

## wordcount
- **Problema:** contar as palavras de `titles.txt`, em que cada título é "adjetivo substantivo marca". O vocabulário é fechado: 5 adjetivos, 8 substantivos e 5 marcas, ou seja, no máximo 18 palavras distintas (lido no `gerar_dados.py`).
- **Escolha:** MapReduce com as etapas explícitas em Python puro: `mapear` emite pares `(palavra, 1)`, `embaralhar` agrupa por chave e `reduzir` soma. A saída é ordenada por `count` decrescente e `word` crescente.
- **Alternativas consideradas:** Spark RDD com `flatMap` e `reduceByKey`; Hadoop Streaming real.
- **Por que a escolha:** `titles.txt` tem 10 linhas na amostra e ~21 KB com 1.000 títulos (medido). Com tão poucas chaves distintas, o agrupamento cabe em um dicionário. Subir uma JVM custaria segundos para um trabalho de milissegundos.
- **Limitações e riscos:** roda em um único processo e o shuffle é em memória, então reproduz o paradigma mas não distribui de verdade. Não escalaria para um arquivo maior que a memória.
- **O que mudaria em outro cenário:** com títulos em texto livre (vocabulário aberto, gigabytes), eu usaria Spark ou Hadoop de verdade.

## stream
- **Problema:** contar eventos por `event_type` consumindo `events.jsonl` como fluxo. São 60 linhas na amostra e ~5 milhões na escala (~625 MB, estimado). O `event_type` tem só 3 valores.
- **Escolha:** Spark Structured Streaming com fonte de arquivos. O arquivo é dividido em partes de 1.000 linhas numa pasta temporária, lidas com `maxFilesPerTrigger=1`, `trigger(availableNow=True)`, agregação `groupBy().count()` em modo `complete` e saída em tabela de memória.
- **Alternativas consideradas:** Kafka com um consumidor; o `DStream` antigo do Spark.
- **Por que a escolha:** a correção roda sem rede e sem serviços extras, e o Kafka exigiria um broker dentro do container. O Spark já está na imagem. Com 3 chaves distintas, o estado acumulado é minúsculo. Na amostra a soma 14 + 6 + 40 = 60 bate com `wc -l` (medido).
- **Limitações e riscos:** a chegada dos eventos é simulada (não há produtor real). Em 5 milhões de linhas seriam 5.000 arquivos e 5.000 micro-lotes, o que seria lento (~25 min, estimado a ~0,3 s por lote). Aumentar `LINHAS_POR_ARQUIVO` reduziria isso.
- **O que mudaria em outro cenário:** em produção os eventos viriam de um tópico Kafka, com checkpoint para tolerar falhas.

## NoSQL
- **Problema:** responder "quantos produtos por categoria" a partir de `products.json`. São 10 produtos na amostra (4 eletrônicos, 3 livros, 3 moda, medido) e 1.000 em escala.
- **Escolha:** modelo de documentos. Cada produto é um documento autocontido (`product_id`, `category`, `brand`, `price`, `title`) e a consulta é um agrupamento com contagem sobre a coleção. O parser normaliza `product_id` para `int` e `price` para `float`, e a propriedade `parse(print(parse(x))) == parse(x)` é provada com testes de propriedade (hypothesis).
- **Alternativas consideradas:** chave-valor (só busca por chave, não agrega); MongoDB real.
- **Por que a escolha:** o registro tem schema fixo e a única consulta é uma agregação por campo, que o modelo de documentos expressa naturalmente. Um MongoDB real exigiria um serviço extra, inexistente no ambiente de correção.
- **Limitações e riscos:** a "coleção" é uma lista em memória, sem índices, persistência nem distribuição. O round-trip foi provado pelos testes (2 passaram, medido).
- **O que mudaria em outro cenário:** com um catálogo de milhões de itens e consultas frequentes por categoria, eu usaria um banco de documentos com índice em `category`.

## RDD
- **Problema:** somar o `price` das compras por usuário. Na amostra são 6 compras de 6 usuários (medido). O gerador fixa os usuários em `user_id` de 1000 a 1049, então a saída tem no máximo 50 linhas, qualquer que seja o volume.
- **Escolha:** API de baixo nível do Spark (`SparkContext`, `textFile`, `filter`, `map`, `reduceByKey`, `sortByKey`, com `collect` como ação), com `Decimal` para os valores.
- **Alternativas consideradas:** `groupByKey` e depois somar; a API de DataFrame (proibida neste estágio pelo enunciado).
- **Por que a escolha:** o `reduceByKey` combina valores dentro de cada partição antes do shuffle, então move no máximo 50 chaves por partição, enquanto o `groupByKey` moveria todos os valores. O `Decimal` evita erro de ponto flutuante e dá o mesmo resultado independentemente da ordem de soma entre partições.
- **Limitações e riscos:** o `collect` traz o resultado inteiro ao driver, o que é seguro para 50 linhas. O `Decimal` e o `json.loads` por linha em Python são mais lentos que o caminho do DataFrame.
- **O que mudaria em outro cenário:** com milhões de usuários eu gravaria com `saveAsTextFile` ou usaria DataFrame, sem `collect`.

## SQL
- **Problema:** receita por categoria, juntando `events.parquet` e `products.parquet`. Na amostra são 3 categorias: eletrônicos 679,58, livros 885,52 e moda 251,16 (medido).
- **Escolha:** Spark SQL com views temporárias, `INNER JOIN` por `product_id`, filtro `purchase` e `SUM` sobre `CAST(price AS DECIMAL(38,6))`, arredondado a 2 casas.
- **Alternativas consideradas:** a API de DataFrame (`join` + `groupBy().agg()`); `LEFT JOIN`.
- **Por que a escolha:** o enunciado exige a agregação em SQL. O `price` está em `float64` no Parquet (medido), então somar em `DECIMAL` evita erro de arredondamento. O `INNER JOIN` evita uma categoria nula no resultado. Medi 0 compras sem produto na amostra, e o gerador sorteia os `product_id` dos eventos do próprio catálogo, então nesses dados os dois joins dão o mesmo resultado.
- **Limitações e riscos:** o `INNER JOIN` descarta compras de produto inexistente sem aviso. Em produção essas linhas deveriam ser registradas para auditoria.
- **O que mudaria em outro cenário:** se houvesse compras órfãs, eu as separaria em uma tabela de auditoria e reportaria a receita descartada.

## ML
- **Problema:** prever `converteu` a partir de `price`, `price_ratio` e `user_bucket`. Só 6 de 60 eventos são compras na amostra (10%) e 1.987 de 20.000 em escala (9,9%, medido).
- **Escolha:** `DecisionTreeClassifier(random_state=42)` do scikit-learn, divisão 70/30 com `random_state=42`, acurácia arredondada a 4 casas. Resultado na amostra: 0,9444, ou seja, 17 acertos em 18 exemplos de teste (medido).
- **Alternativas consideradas:** regressão logística; Spark MLlib.
- **Por que a escolha:** o enunciado fixa o scikit-learn e a árvore para o resultado ser reproduzível. O `features.parquet` cabe em memória: 5 milhões de linhas × 3 colunas de 8 bytes ≈ 120 MB (estimado). A `event_type_idx` fica de fora porque identifica o rótulo (`converteu` vale 1 exatamente quando o evento é `purchase`), o que seria vazamento de dados.
- **Limitações e riscos:** a classe é desbalanceada, então a acurácia engana: prever sempre "não converteu" já acerta ~90% (medido em 20.000 eventos: 90,07%). O gerador sorteia o tipo do evento independentemente de preço e usuário, então essas features carregam pouco sinal, e a árvore deve ficar perto da linha de base.
- **O que mudaria em outro cenário:** eu avaliaria com precisão, recall e F1 da classe positiva, e não só a acurácia.

## NLP
- **Problema:** classificar o sentimento de cada review por léxico. Na amostra são 15 reviews: 10 `neg`, 3 `neu` e 2 `pos` (medido). O gerador usa só 9 frases fixas, em minúsculas e sem pontuação.
- **Escolha:** Python puro. O texto é dividido por espaço em branco, os tokens positivos e negativos são contados com conjuntos (`set`) e o empate (inclusive 0 a 0) dá `neu`.
- **Alternativas consideradas:** processar em Spark; um modelo treinado (TF-IDF com regressão logística).
- **Por que a escolha:** o enunciado fixa o léxico e a regra de contagem. Como o texto não tem maiúsculas nem pontuação, a comparação exata funciona sem normalizar. Com 5.000 reviews em escala pequena (medido) não há motivo para distribuir.
- **Limitações e riscos:** o método não trata negação nem contexto. "nao gostei" tem 1 positivo e 1 negativo e vira `neu`; "pessimo quebrou rapido nao recomendo" contém `recomendo` (positivo) mas tem mais negativos. Maiúsculas ou pontuação (`"Excelente!"`) não casariam com o léxico.
- **O que mudaria em outro cenário:** com texto livre eu normalizaria (minúsculas, acentos, pontuação) e treinaria um classificador.

## DW
- **Problema:** gerar o ranking das 5 maiores categorias por receita. O gerador tem exatamente 5 categorias fixas (eletrônicos, livros, casa, esporte, moda), então o corte em 5 nunca elimina nada nos dados gerados. A amostra tem 3.
- **Escolha:** Python puro com `Decimal`, ordenando por `(-receita, categoria)` e numerando com `enumerate(start=1)`.
- **Alternativas consideradas:** pandas (`sort_values` e `head`); Spark com função de janela `RANK`.
- **Por que a escolha:** a entrada é uma tabela agregada, com uma linha por categoria (no máximo 5 linhas), então uma ferramenta distribuída não traria ganho. O `Decimal` detecta empates de verdade, sem os falsos empates do `float`.
- **Limitações e riscos:** categorias empatadas recebem ranks diferentes (desempate alfabético), e não o mesmo rank. O corte em 5 só foi exercitado com um CSV de 7 categorias criado à mão.
- **O que mudaria em outro cenário:** com milhares de categorias e ranking por período, eu usaria `RANK`/`DENSE_RANK` em SQL no Data Warehouse.

## visualização
- **Problema:** calcular a participação de cada categoria na receita (`pct_share`) a partir do top de categorias.
- **Escolha:** Python puro. O total é a soma das receitas do arquivo de entrada e `pct_share = receita / total × 100`, com 2 casas.
- **Alternativas consideradas:** pandas; `Decimal` no cálculo do percentual.
- **Por que a escolha:** são no máximo 5 linhas. O `float` com `f"{x:.2f}"` segue a regra de formatação do enunciado. Na amostra: 48,76, 37,42 e 13,83 (medido).
- **Limitações e riscos:** o `float` pode arredondar diferente do `Decimal` em empates na terceira casa. A soma dos percentuais arredondados nem sempre fecha 100,00: na amostra dá 100,01 (medido).
- **O que mudaria em outro cenário:** se o percentual fosse usado em relatórios financeiros, eu usaria `Decimal` e distribuiria o resto do arredondamento.

## pipeline integrado
- **Problema:** rodar os estágios em sequência a partir da pasta bruta e consolidar um `pipeline_summary.json` com 7 chaves.
- **Escolha:** o `pipeline` importa os estágios e chama a função `executar` de cada um, com os arquivos intermediários numa pasta temporária (`tempfile`) que é apagada ao final.
- **Alternativas consideradas:** chamar `./run.sh <estágio>` de cada um como subprocesso.
- **Por que a escolha:** reaproveita o código já testado, sem lógica duplicada, e a pasta temporária não deixa lixo no disco. Rodou em menos de 1 minuto na amostra, com 3 sessões Spark em sequência (medido pelo horário dos arquivos).
- **Limitações e riscos:** se um estágio falha, o pipeline inteiro falha. Todos rodam no mesmo processo, então um vazamento de memória de um estágio afeta os seguintes. O resumo conferiu com as saídas dos estágios isolados (10 de 10 arquivos idênticos, medido).
- **O que mudaria em outro cenário:** em produção eu usaria um orquestrador (por exemplo, Airflow) com retentativa por estágio e isolamento em processos separados.

## api
- **Problema:** servir consultas sobre os resultados, com respostas em JSON, atendendo requisições concorrentes em processo próprio, pronta em até 30 s e sem rede.
- **Escolha:** `ThreadingHTTPServer` da biblioteca padrão, com os 3 arquivos de resultado lidos uma vez na inicialização (poucos KB) e uma thread por requisição. Erros no formato `{"erro": ...}` com 404 e 405.
- **Alternativas consideradas:** Flask ou FastAPI com uvicorn; o `HTTPServer` básico, que atende uma requisição por vez.
- **Por que a escolha:** Flask e FastAPI não estão no `requirements.txt` e a correção roda sem rede, então não seriam instaláveis. O `HTTPServer` básico não cumpre a concorrência exigida. Os dados são pequenos e só lidos, então não há risco de corrida entre threads. Testei com 10 testes automatizados (passaram, medido) e 50 requisições em 20 paralelas, todas com status 200 (medido).
- **Limitações e riscos:** uma thread por requisição não escala para milhares de conexões simultâneas. Não há autenticação, TLS nem conexão persistente.
- **O que mudaria em outro cenário:** em produção eu usaria um servidor ASGI atrás de um balanceador, com autenticação e TLS.

---

## Nuvem (AWS)

### Alternativa ao recurso bloqueado para criar o bucket
- **Problema:** o `aws_s3_bucket` é bloqueado por uma SCP do Learner Lab, e o bucket precisa ser esvaziado e removido no `destroy`.
- **Escolha:** criar o bucket pela AWS CLI dentro de um `terraform_data` com `local-exec` (`create-bucket` e bloqueio de acesso público no apply, `s3 rb --force` no destroy).
- **Alternativas consideradas:** o recurso nativo `aws_s3_bucket` (bloqueado, segundo o enunciado); `aws_s3_directory_bucket`.
- **Por que a escolha:** a CLI usa a LabRole e as credenciais do Lab, e o `rb --force` esvazia e remove o bucket em um comando.
- **Limitações e riscos:** o Terraform não gerencia o estado do bucket, então o `plan` não percebe se ele for alterado por fora. O apply depende da CLI instalada e das credenciais válidas. [CONFIRMAR o erro real da SCP no apply]
- **O que mudaria em outro cenário:** fora do Lab, eu usaria o recurso nativo com `force_destroy = true`.

### Definição e propósito das camadas
- **Problema:** separar o dado como chegou do dado confiável e do dado pronto para consulta.
- **Escolha:** `raw` guarda os arquivos sem alteração, `silver` tem Parquet tipado, validado e sem duplicatas, `gold` tem tabelas de negócio e `quarentena` guarda os rejeitados com o motivo.
- **Alternativas consideradas:** uma camada única com o dado já tratado.
- **Por que a escolha:** o raw permite reprocessar sem reenviar. A silver é a base confiável. Na amostra em escala de 20.000 eventos, o Parquet ocupa ~421 KB contra ~2,5 MB do JSONL (medido, razão de ~1/6), o que reduz o armazenamento e o volume lido.
- **Limitações e riscos:** três cópias do dado aumentam o armazenamento. A estimativa para 4 TB é ~US$ 94 por mês só no raw (estimado).
- **O que mudaria em outro cenário:** com dados sensíveis, eu aplicaria mascaramento na silver, e não no raw.

### Regras de validação da silver e tratamento dos rejeitados
- **Problema:** impedir que registros inválidos distorçam a receita.
- **Escolha:** seis regras, na ordem, uma por linha: JSON inválido, campo nulo, tipo inválido, `event_type` fora do domínio, preço menor ou igual a zero e duplicata por `event_id` (fica a primeira ocorrência). Cada linha rejeitada vai para `quarentena/` com o motivo.
- **Alternativas consideradas:** descartar os rejeitados sem registro; corrigir os valores automaticamente.
- **Por que a escolha:** guardar o motivo permite auditar e corrigir na origem. A leitura com todos os campos como texto impede que um valor ruim derrube o job. Nos dados gerados, 20.000 eventos resultaram em 20.000 distintos e 0 nulos, 0 preços negativos e só 3 tipos de evento (medido), então as regras são preventivas. Um teste com um arquivo sujo feito à mão passou e cobre os 6 motivos (medido).
- **Limitações e riscos:** a tabela de produtos só descarta nulos e repetidos, sem quarentena própria. O preço zero foi tratado como inválido por decisão minha, pois o enunciado não define.
- **O que mudaria em outro cenário:** com dados reais eu mediria a taxa de rejeição por motivo e alertaria quando ela passasse de um limite.

### Escolha das tabelas gold
- **Problema:** entregar ao menos 2 tabelas de negócio, uma delas a receita por categoria.
- **Escolha:** `receita_por_categoria` (mesma regra do estágio `sql`) e `conversao_por_categoria` (views, add_to_cart, compras e taxa de conversão em %).
- **Alternativas consideradas:** receita por usuário; receita por dia.
- **Por que a escolha:** a conversão reaproveita o join de eventos com produtos e responde a uma pergunta de negócio real. O gerador tem 5 categorias fixas, então cada tabela gold tem no máximo 5 linhas e é rápida de consultar.
- **Limitações e riscos:** o `INNER JOIN` descarta eventos de produto inexistente. A taxa de conversão fica nula se não houver visualizações.
- **O que mudaria em outro cenário:** com mais dimensões (por exemplo, marca e dia), eu particionaria a gold por data.

### Tipo e número de workers do job
- **Problema:** dimensionar o Glue Job para o teste e para o cenário de 1 TB por base.
- **Escolha:** `G.1X` (1 DPU = 4 vCPU e 16 GB) com 2 workers para o teste, que é o mínimo de um job `glueetl`. Para 1 TB por base, 20 workers: ~40 DPU-horas por execução (estimado), US$ 17,60 por execução e ~2 horas de duração.
- **Alternativas consideradas:** `G.2X`; Glue Flex (mais barato, sem garantia de início).
- **Por que a escolha:** com escala linear, mais workers reduzem o tempo e mantêm o custo em DPU-hora quase igual. O job lê `events` e `products` (2 TB), já que reviews e features ficam só no raw.
- **Limitações e riscos:** a vazão (~50 GB de JSONL por DPU-hora, estimada) é a premissa mais frágil. A escala pode não ser linear por causa do shuffle da deduplicação. [SUBSTITUIR pelo `ExecutionTime` medido]
- **O que mudaria em outro cenário:** com reprocessamento diário completo, o Glue custaria ~US$ 528 por mês e eu passaria a processar só os dados novos.

### Organização física dos dados comparada no Athena
- **Problema:** mostrar como a organização da mesma tabela muda o volume escaneado.
- **Escolha:** comparar `events` da silver em Parquet sem partição e em Parquet particionado por `event_type`, criado com CTAS, com a consulta `SELECT count(*), sum(price) ... WHERE event_type = 'purchase'`.
- **Alternativas consideradas:** particionar por categoria; comparar JSONL com Parquet.
- **Por que a escolha:** as compras são ~10% dos eventos (1.987 de 20.000, medido), então a tabela particionada deve escanear em torno de 10% do que a outra escaneia (estimado). O Athena cobra por TB escaneado, então menos bytes lidos significa menos custo.
- **Limitações e riscos:** com 20.000 eventos os arquivos são pequenos, o custo fixo da consulta domina o tempo e o mínimo de 10 MB por consulta mascara a diferença. A comparação só fica convincente com o volume completo. [SUBSTITUIR pelos bytes e tempos reais do Athena]
- **O que mudaria em outro cenário:** com `event_type` de baixa cardinalidade (3 valores), a partição funciona bem. Para um campo com milhões de valores (por exemplo, `user_id`), ela geraria arquivos minúsculos demais, e eu usaria outra estratégia.