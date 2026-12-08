output "bucket_name" {
  value = var.bucket_name
}

output "glue_job_name" {
  value = aws_glue_job.etl.name
}

output "crawler_name" {
  value = aws_glue_crawler.gold.name
}

output "database_name" {
  value = aws_glue_catalog_database.gold.name
}