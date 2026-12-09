resource "terraform_data" "bucket" {
  input = {
    bucket = var.bucket_name
    region = var.region
  }

  provisioner "local-exec" {
    command = "aws s3api create-bucket --bucket ${self.input.bucket} --region ${self.input.region} && aws s3api put-public-access-block --bucket ${self.input.bucket} --region ${self.input.region} --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"
  }

  provisioner "local-exec" {
    when    = destroy
    command = "aws s3 rb s3://${self.input.bucket} --force --region ${self.input.region}"
  }
}

resource "terraform_data" "script" {
  triggers_replace = filemd5("${path.module}/../job/etl.py")

  provisioner "local-exec" {
    command = "aws s3 cp ${path.module}/../job/etl.py s3://${var.bucket_name}/scripts/etl.py --region ${var.region}"
  }

  depends_on = [terraform_data.bucket]
}

resource "aws_glue_catalog_database" "gold" {
  name = var.database_name
}

resource "aws_glue_job" "etl" {
  name              = "${var.bucket_name}-etl"
  role_arn          = var.lab_role_arn
  glue_version      = "4.0"
  worker_type       = var.glue_worker_type
  number_of_workers = var.glue_workers
  timeout           = 60

  command {
    name            = "glueetl"
    script_location = "s3://${var.bucket_name}/scripts/etl.py"
    python_version  = "3"
  }

  default_arguments = {
    "--input"        = "s3://${var.bucket_name}/raw"
    "--output"       = "s3://${var.bucket_name}"
    "--job-language" = "python"
  }

  depends_on = [terraform_data.script]
}

resource "aws_glue_crawler" "gold" {
  name          = "${var.bucket_name}-gold"
  role          = var.lab_role_arn
  database_name = aws_glue_catalog_database.gold.name

  s3_target {
    path = "s3://${var.bucket_name}/gold/receita_por_categoria"
  }

  s3_target {
    path = "s3://${var.bucket_name}/gold/conversao_por_categoria"
  }

  depends_on = [terraform_data.bucket]
}