# Fundamentos de Big Data: MercadoFacil

Medidas feitas na amostra (60 eventos) e nos 20.000 eventos gerados localmente. Os valores do dataset em escala
(5.000.000 de eventos, padrão do `gerar_dados.py`) são **extrapolados** a partir do tamanho médio por linha medido.

## 1. Características de Big Data

Escolhi **Volume**, **Velocidade** e **Variedade**, medidas respectivamente em bytes por evento, eventos por
segundo e número de formatos. Registro também por que **Veracidade** ficou de fora como característica principal.

### Medidas-base (amostra, `wc` e `ls`)

| Arquivo | Conteúdo | Tamanho | Por registro |
|---|---|---|---|
| `events.jsonl` | 60 eventos | 7.730 bytes | 128,8 B |
| `reviews.jsonl` | 15 reviews | 1.772 bytes | 118 B |
| `products.json` | 10 produtos | ~1,4 KB | ~140 B |
| `titles.txt` | 10 títulos | 215 bytes | 21,5 B |

Com 20.000 eventos, `events.jsonl` ocupa ~2,5 MiB (~131 B por evento, coerente com a amostra) e
`events.parquet` ~421 KiB, ou seja, o Parquet tem ~16% do tamanho do JSONL.

### Volume

O gerador deriva o tamanho das demais bases do número de eventos: produtos = eventos ÷ 20 e reviews = eventos ÷ 4
(lido no `gerar_dados.py`). Em escala (extrapolado):

| Base | Registros | Tamanho |
|---|---|---|
| events | 5.000.000 | ≈ 644 MB |
| reviews | 1.250.000 | ≈ 148 MB |
| products | 250.000 | ≈ 35 MB |
| titles | 250.000 | ≈ 5 MB |
| **Total (texto)** | | **≈ 0,83 GB** |

Ponto crítico: **o dataset da prova cabe numa única máquina**. O argumento de Volume vem do crescimento. Se a
MercadoFacil gerar 5 milhões de eventos por dia (premissa), os eventos somam 644 MB por dia, ou ≈ 235 GB por ano
(644,2 MB × 365), só na base de eventos. No cenário de custo usado em `aws-lab/nuvem.md`, cada uma das 4 bases tem
1 TB. É essa trajetória, e não os 0,83 GB de hoje, que justifica uma arquitetura de Big Data.

### Velocidade

5.000.000 de eventos por dia equivalem a 5.000.000 ÷ 86.400 ≈ **58 eventos por segundo** em média. Num marketplace
o tráfego é concentrado, e com um pico de 10 vezes a média (hipótese, não medida) seriam ≈ 580 eventos por segundo.
O estágio `stream` representa esse consumo contínuo: os eventos entram em micro-lotes e a contagem por `event_type`
é atualizada de forma incremental, em vez de reprocessar o histórico.

O campo `ts` do gerador é uma sequência sintética de 1 evento por minuto, então os timestamps dos dados não
refletem a taxa real: 5 milhões de eventos cobririam 9,5 anos de linha do tempo sintética.

### Variedade

| Formato | Onde aparece | Tipo de dado |
|---|---|---|
| JSON Lines | `events`, `reviews` | semiestruturado, um objeto por linha |
| JSON (array) | `products` | semiestruturado |
| Parquet | `events`, `products`, `features` | estruturado e colunar |
| Texto puro | `titles` | não estruturado; o campo `text` das reviews também é texto livre |

São 4 formatos e 3 níveis de estrutura. Isso obriga o pipeline a ter 4 formas de leitura (linhas de texto, JSON
Lines, array JSON e Parquet), e a camada silver unifica o resultado em Parquet tipado.

### Por que Veracidade não foi a característica principal

Nos 20.000 eventos gerados medi 0 nulos, 0 duplicatas por `event_id`, 0 preços negativos e só os 3 tipos de evento
esperados. Os dados da prova são limpos, então a qualidade não é um problema demonstrável aqui. As regras da silver
(`aws-lab/REGRAS_SILVER.md`) são preventivas e foram testadas com um arquivo sujo feito à mão. Com dados reais
(formulários, integrações, falhas de sensor), Veracidade seria central.

## 2. Estratégia de escalabilidade

**Escolha:** escalabilidade **horizontal**, com armazenamento em camadas no S3 (`raw`, `silver`, `gold`) e
processamento distribuído com Spark (AWS Glue), separando armazenamento e computação. A computação é paga só
enquanto roda. Para 1 TB por base, o dimensionamento estimado é de ~40 DPU-horas por execução (~US$ 17,60,
estimado em `aws-lab/nuvem.md`).

**Por que:** com ≈ 235 GB novos por ano só nos eventos, adicionar workers cresce sem limite prático, enquanto uma
única máquina esbarra no teto de disco e memória e é um ponto único de falha. O Parquet na silver reduz o volume
lido a ~16% do JSONL (medido), e a deduplicação por `event_id` se distribui por chave.

**Trade-offs frente a um único servidor:**

| Aspecto | Distribuído (Spark/Glue) | Servidor único |
|---|---|---|
| Custo fixo de partida | Alto: o Spark leva ~4 a 8 s para subir (medido no log da validação) | Milissegundos em Python puro |
| Teto de crescimento | Praticamente nenhum | Limitado pela máquina |
| Complexidade operacional | Cluster, configuração, depuração, sessão do Learner Lab de ~4 h | Baixa |
| Shuffle | Deduplicar e juntar exigem mover dados entre workers | Não existe |
| Custo | Por uso; três cópias do dado (raw, silver, gold) | Fixo, e menor em volume baixo |
| Dependência | Preso aos serviços AWS (Glue, Athena) | Portátil |

**Regra que adotei:** usar processamento distribuído onde o volume cresce além da memória (os eventos) e
Python puro onde o resultado é pequeno por construção (`wordcount` com 18 palavras distintas, `dw` e `viz` com no
máximo 5 categorias, `nlp`). No `ml`, 5 milhões de linhas × 3 colunas de 8 bytes ≈ 120 MB (extrapolado) cabem em
memória.

## 3. Riscos éticos e de privacidade

**Norma:** Lei Geral de Proteção de Dados Pessoais (LGPD, Lei nº 13.709/2018).

### Dados que exigem cuidado

| Dado | Por que exige cuidado |
|---|---|
| `user_id` + histórico de eventos | Permite identificar, direta ou indiretamente, uma pessoa e reconstituir seu perfil de consumo: dado pessoal (art. 5º, I) |
| `price` pago e `ts` | Revelam hábitos, poder aquisitivo e rotina de compra |
| `text` das reviews | Texto livre pode conter nome, endereço, saúde ou outros dados pessoais |
| Categorias e produtos | Num catálogo real, certas compras podem revelar dados sensíveis (art. 11), como saúde ou crença |

Nos dados gerados o `user_id` é só um número (1000 a 1049) e as reviews são 9 frases fixas, sem nome, CPF ou e-mail.
Mesmo assim os trato como se fossem dados reais.

### Medidas

1. **Finalidade e minimização** (art. 6º): o pipeline analítico carrega só os campos necessários e não recebe nome,
   CPF nem endereço.
2. **Pseudonimização:** substituir `user_id` por um hash com sal guardado fora do dado, e entregar a gold
   agregada por categoria, em que nenhuma linha identifica uma pessoa.
3. **Controle de acesso:** bucket privado com bloqueio de acesso público (já no Terraform) e permissões mínimas
   por camada (seção de IAM em `aws-lab/nuvem.md`), com `raw/` somente leitura para o job.
4. **Criptografia** em repouso e em trânsito.
5. **Retenção e eliminação** (art. 16): prazo definido por camada, incluindo a quarentena.
6. **Direitos do titular** (art. 18): manter a rastreabilidade para localizar e excluir os registros de um usuário
   a pedido.
7. **Governança:** relatório de impacto (art. 38), encarregado (art. 41), medidas de segurança (art. 46) e
   comunicação de incidentes (art. 48).
8. **Modelos:** o `ml` faz perfilamento de conversão. Decisões automatizadas sobre pessoas devem poder ser
   revistas (art. 20), e é preciso auditar viés.

## HDFS: blocos e espaço bruto

**Dados da conta:** `events.jsonl` em escala ≈ 5.000.000 × 128,83 B ≈ **644.166.667 bytes** (644,2 MB ou
614,3 MiB), extrapolado da amostra. Bloco de 128 MB = 128 MiB = 134.217.728 bytes. Replicação = 3.

**Número de blocos:** 644.166.667 ÷ 134.217.728 = 4,80, arredondado para cima = **5 blocos**: 4 blocos cheios
(128 MiB) e 1 bloco com 644.166.667 − 4 × 134.217.728 = 107.295.755 bytes (≈ 102,3 MiB).

**Réplicas:** 5 blocos × 3 = **15 réplicas** de bloco, espalhadas pelos DataNodes.

**Espaço bruto:** o HDFS não preenche o bloco, então o último ocupa só o que tem:

```
espaço bruto = tamanho do arquivo × fator de replicação
             = 644.166.667 × 3 ≈ 1.932.500.001 bytes ≈ 1,93 GB (1,80 GiB)
```

A conta ingênua `5 × 128 MiB × 3 = 1.920 MiB ≈ 2,01 GB` superestima em cerca de 4%, porque conta o último bloco
como cheio.

**O que cada parâmetro garante:**

- **Bloco de 128 MB:** divide o arquivo em unidades que podem ser processadas em paralelo (aqui, até 5 tarefas
  `map`), mantém pouco metadado no NameNode (poucos blocos grandes) e amortiza o custo de busca em disco.
- **Replicação 3:** tolera a perda de até 2 réplicas (falha de disco ou de nó) sem perder o dado e permite ler da
  réplica mais próxima à computação (localidade). O custo é guardar 3 vezes o dado: 1,93 GB para 0,64 GB úteis,
  um overhead de 200%.