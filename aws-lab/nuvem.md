## 1. Reprodução

Todos os comandos na máquina local, na raiz do fork, com credenciais do Lab em `~/.aws/credentials`.

```bash
export AWS_DEFAULT_REGION=us-east-1
export BUCKET=mercadofacil-leonardocontini-6325054

docker build -t mercadofacil .
docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/aws-lab/data:/out" mercadofacil \
  python gerar_dados.py --modo escala --seed 42 --volume 20000 --saida /out/escala-pequena
aws sts get-caller-identity

cp aws-lab/infra/terraform.tfvars.example aws-lab/infra/terraform.tfvars
# editar terraform.tfvars: lab_role_arn e bucket_name
cd aws-lab/infra
terraform init
terraform plan
terraform apply
cd ../..

aws s3 cp aws-lab/data/escala-pequena s3://$BUCKET/raw/ --recursive
aws s3 ls s3://$BUCKET/raw/ --recursive --summarize --human-readable

aws glue start-job-run --job-name ${BUCKET}-etl
aws glue get-job-run --job-name ${BUCKET}-etl --run-id <RUN_ID> \
  --query 'JobRun.[JobRunState,ExecutionTime]'

aws glue start-crawler --name ${BUCKET}-gold
aws glue get-crawler --name ${BUCKET}-gold --query 'Crawler.State'

aws athena start-query-execution \
  --query-string "SELECT * FROM receita_por_categoria" \
  --query-execution-context Database=mercadofacil_gold \
  --result-configuration OutputLocation=s3://$BUCKET/athena-results/

cd aws-lab/infra && terraform destroy
```

## 2. Custo e dimensionamento

### Dimensionamento do Glue Job
- Tipo `G.1X` (1 DPU = 4 vCPU e 16 GB). Com 2 workers é o mínimo permitido para `glueetl`
  e basta para o volume de teste.
- Para 1 TB por base, 20 workers: o custo em DPU-hora é o mesmo de 2 workers se a escala for
  linear, mas o tempo cai cerca de 10 vezes.
- O job lê `events` (1 TB de JSONL, ~8 bilhões de eventos de ~125 bytes) e `products`
  (1 TB de Parquet). Reviews e features só ficam no raw.
- Vazão assumida: ~50 GB de JSONL por DPU-hora e ~100 GB de Parquet por DPU-hora, o que dá ~30 DPU-horas,
  arredondadas para 40 com a gold e a releitura da silver.
  [SUBSTITUIR pela vazão medida: GB lidos ÷ (DPUs × segundos de ExecutionTime ÷ 3600)]
- Duração com 20 workers: 40 DPU-horas ÷ 20 = ~2 horas por execução.

### Preços unitários (us-east-1, consulta em 08/12/2026)

| Item | Preço | Fonte |
|---|---|---|
| Glue ETL (Spark) | US$ 0,44 por DPU-hora, por segundo, mínimo 1 min | https://aws.amazon.com/glue/pricing/ |
| Glue crawler | US$ 0,44 por DPU-hora | https://aws.amazon.com/glue/pricing/ |
| Glue Data Catalog | 1º milhão de objetos e de requisições/mês grátis | https://aws.amazon.com/glue/pricing/ |
| Athena | US$ 5,00 por TB escaneado, mínimo 10 MB por consulta | https://aws.amazon.com/athena/pricing/ |
| S3 Standard | US$ 0,023 por GB-mês; PUT/LIST US$ 0,005 por 1.000; GET US$ 0,0004 por 1.000 | https://aws.amazon.com/s3/pricing/ [CONFIRMAR na página oficial] |

### Premissas
- 4 bases de 1 TB (eventos, produtos, reviews, features): 4 TB no raw.
- Silver: eventos em Parquet ≈ 1/6 do JSONL (medido na amostra: 421 KB contra ~2,5 MB) ≈ 0,17 TB, mais
  produtos ≈ 1 TB: ~1,2 TB. Gold e quarentena: desprezíveis.
- Execução: reprocessamento completo, 4 vezes por mês (semanal).
- Retenção: raw e silver mantidos o ano todo; a silver é sobrescrita a cada execução, então não cresce.
- Consultas: 200 por mês na gold (~10 MB cada, o mínimo cobrado) e 20 por mês de análise na silver,
  cada uma escaneando ~100 GB.
- Requisições S3: ~100 mil PUT/LIST e ~2 milhões de GET por mês.
- Crawler: 2 DPUs, ~6 minutos por execução, 4 vezes por mês.

### Conta (mensal)

| Componente | Conta | US$ |
|---|---|---|
| S3 raw | 4.096 GB × 0,023 | 94,21 |
| S3 silver | 1,2 TB = 1.228,8 GB × 0,023 | 28,26 |
| Glue Job | 4 execuções × 40 DPU-h × 0,44 | 70,40 |
| Crawler | 4 × 2 DPU × 0,1 h × 0,44 | 0,35 |
| Data Catalog | 2 tabelas, dentro da faixa gratuita | 0,00 |
| Athena | ~2 TB escaneados × 5 | 10,00 |
| Requisições S3 | 100 × 0,005 + 2.000 × 0,0004 | 1,30 |
| **Total** | | **≈ 204,52** |

### O que domina o custo e o que mudaria
- O armazenamento do raw (~46%) e o Glue Job (~34%) respondem por cerca de 80% do total.
- Raw: mover os dados com mais de 30 dias para S3 Standard-IA por regra de ciclo de vida
  (por volta de US$ 0,0125 por GB-mês, [CONFIRMAR]) cortaria quase metade desse item.
- Glue: processar só os dados novos de cada dia, em vez do volume inteiro, reduziria as DPU-horas
  proporcionalmente. Se o reprocessamento completo fosse diário (30 por mês), o Glue passaria de
  US$ 70,40 para US$ 528,00 e dominaria o custo.
- Athena: manter os dados em Parquet e particionados mantém o volume escaneado baixo.

## 3. Organização física dos dados

Mesma tabela, `events` da silver, em duas organizações:
- **A**: Parquet sem partição (`silver/events/`).
- **B**: Parquet particionado por `event_type`, criado com CTAS em `experimento/events_por_tipo/`.


Previsão a confirmar: as compras são ~10% dos eventos (1.987 de 20.000 na amostra),
então B deve escanear cerca de 10% do que A escaneia.

Por que a diferença ocorre (rascunho para você validar contra os números medidos): na tabela A o Athena abre
os arquivos de todos os tipos de evento para só então filtrar `event_type = 'purchase'`.
Na tabela B, cada tipo fica em seu próprio prefixo (`event_type=purchase/`) e o Athena nem lista
os outros (poda de partições), lendo só a coluna `price` dos arquivos de compra. Com menos bytes
lidos, a consulta custa menos (US$ 5 por TB) e termina mais rápido.
[SUBSTITUIR: com o seu volume, o tempo pode não cair se os arquivos forem pequenos, porque o custo
fixo da consulta domina. Comente o que você observou.]

## 4. IAM de menor privilégio (descrição, nada foi criado no Lab)

Role de execução do Glue Job (trust policy: `glue.amazonaws.com`):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Sid": "LerRawEScript", "Effect": "Allow", "Action": ["s3:GetObject"],
     "Resource": ["arn:aws:s3:::BUCKET/raw/*", "arn:aws:s3:::BUCKET/scripts/*"]},
    {"Sid": "ListarBucket", "Effect": "Allow", "Action": ["s3:ListBucket", "s3:GetBucketLocation"],
     "Resource": "arn:aws:s3:::BUCKET"},
    {"Sid": "EscreverCamadas", "Effect": "Allow",
     "Action": ["s3:PutObject", "s3:GetObject", "s3:DeleteObject"],
     "Resource": ["arn:aws:s3:::BUCKET/silver/*", "arn:aws:s3:::BUCKET/gold/*", "arn:aws:s3:::BUCKET/quarentena/*"]},
    {"Sid": "Logs", "Effect": "Allow",
     "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
     "Resource": "arn:aws:logs:us-east-1:ACCOUNT_ID:log-group:/aws-glue/*"}
  ]
}
```

- `GetObject` em `silver/*` é necessário porque o job relê a silver para calcular a gold.
- `DeleteObject` é necessário porque o Spark em modo `overwrite` apaga a saída anterior.
- Não há acesso de escrita em `raw/`: a camada raw é imutável para o job.
- O crawler usa uma role separada, só com leitura em `gold/*` e as ações do Catalog
  (`glue:GetDatabase`, `glue:GetTable`, `glue:CreateTable`, `glue:UpdateTable`,
  `glue:BatchCreatePartition`) restritas ao banco `mercadofacil_gold`.