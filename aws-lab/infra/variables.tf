variable "region" {
  type    = string
  default = "us-east-1"
}

variable "lab_role_arn" {
  type        = string
  description = "ARN da LabRole do Learner Lab"
}

variable "bucket_name" {
  type        = string
  description = "Nome globalmente único do bucket"
}

variable "database_name" {
  type    = string
  default = "mercadofacil_gold"
}

variable "glue_worker_type" {
  type    = string
  default = "G.1X"
}

variable "glue_workers" {
  type    = number
  default = 2
}