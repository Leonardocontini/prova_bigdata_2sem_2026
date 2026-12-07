# Planejamento do Projeto — MercadoFacil

## 1. Problema de negócio

A MercadoFacil é um marketplace de e-commerce que possui dados de eventos dos usuários, produtos, avaliações e informações relacionadas às compras.

O objetivo é desenvolver uma plataforma de dados capaz de organizar, processar e analisar essas informações, permitindo identificar padrões de comportamento dos usuários, desempenho dos produtos e receitas por categoria.

## 2. Objetivos

- Construir um pipeline de processamento de dados ponta a ponta.
- Processar os dados fornecidos em diferentes formatos.
- Identificar a quantidade de eventos por tipo.
- Calcular a receita gerada por usuários e categorias.
- Aplicar técnicas de Machine Learning para classificação.
- Analisar o sentimento das avaliações dos produtos.
- Disponibilizar os resultados por meio de uma API.
- Preparar uma infraestrutura escalável utilizando serviços AWS.

## 3. Dados e fontes

Os dados serão fornecidos pelo repositório da prova e gerados pelo script `gerar_dados.py`.

Os principais arquivos são:

- `events.jsonl`: eventos realizados pelos usuários.
- `products.json`: catálogo de produtos.
- `reviews.jsonl`: avaliações dos produtos.
- `titles.txt`: títulos dos produtos.
- `features.parquet`: dados preparados para Machine Learning.

Inicialmente será utilizada a amostra fornecida pelo professor. Posteriormente, será utilizado o conjunto de dados em escala para os testes de processamento na nuvem.

## 4. Ferramentas de Big Data

| Ferramenta | Utilização |
|---|---|
| Python | Desenvolvimento do pipeline |
| Hadoop / MapReduce | Processamento distribuído de palavras |
| Kafka / Streaming | Processamento de eventos em fluxo |
| NoSQL | Modelagem e consulta do catálogo |
| Apache Spark | Processamento distribuído |
| Spark SQL | Consultas e agregações |
| Scikit-learn | Machine Learning |
| Pandas | Manipulação de dados |
| Terraform | Provisionamento da infraestrutura |
| AWS S3 | Armazenamento dos dados |
| AWS Glue | Processamento ETL |
| AWS Athena | Consultas analíticas |
| Docker | Padronização do ambiente |

## 5. Arquitetura

O projeto será desenvolvido inicialmente em ambiente local, utilizando Python e Docker para executar e testar os estágios do pipeline.

Na etapa de nuvem, os dados serão armazenados no Amazon S3 e processados pelo AWS Glue, organizados nas camadas Raw, Silver e Gold.

O AWS Glue Data Catalog será utilizado para catalogar os dados, enquanto o Amazon Athena permitirá executar consultas analíticas.

Uma API local será responsável por disponibilizar os resultados do processamento.

O desenho da arquitetura será incluído em `docs/img/arquitetura.png`.

## 6. Riscos

- Grande volume de dados pode aumentar o tempo de processamento.
- Dados inválidos ou duplicados podem comprometer os resultados.
- Problemas de configuração podem impedir a execução dos serviços AWS.
- As credenciais temporárias do AWS Academy podem expirar.
- Dados de usuários precisam ser tratados com cuidado para evitar exposição de informações pessoais.

## 7. Cronograma

| Etapa | Atividade |
|---|---|
| 1 | Preparação do ambiente e planejamento |
| 2 | Desenvolvimento dos estágios de processamento |
| 3 | Integração do pipeline e desenvolvimento da API |
| 4 | Desenvolvimento e testes da infraestrutura Terraform |
| 5 | Implementação do processamento na AWS |
| 6 | Consultas no Athena e coleta de evidências |
| 7 | Finalização da documentação e testes gerais |