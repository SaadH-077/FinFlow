variable "project_id" {
  description = "GCP project id (BigQuery sandbox works without billing)"
  type        = string
}

variable "region" {
  description = "GCP region — EU keeps data in Europe (GDPR)"
  type        = string
  default     = "europe-west3" # Frankfurt
}
