# Optional cloud extension: provisions a BigQuery dataset (sandbox-compatible,
# genuinely free — no billing account required) and a GCS staging bucket.
# Demonstrates IaC; the default FinFlow deployment is fully local.

terraform {
  required_version = ">= 1.5"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_bigquery_dataset" "finflow" {
  dataset_id    = "finflow"
  friendly_name = "FinFlow warehouse"
  description   = "Gold-layer marts exported from the local FinFlow pipeline"
  location      = var.region

  # BigQuery sandbox: tables expire automatically (60-day sandbox limit).
  default_table_expiration_ms = 1000 * 60 * 60 * 24 * 55

  labels = {
    project = "finflow"
    env     = "portfolio"
  }
}

resource "google_storage_bucket" "staging" {
  name                        = "${var.project_id}-finflow-staging"
  location                    = var.region
  force_destroy               = true
  uniform_bucket_level_access = true

  lifecycle_rule {
    condition { age = 7 } # staging files are transient
    action { type = "Delete" }
  }
}
