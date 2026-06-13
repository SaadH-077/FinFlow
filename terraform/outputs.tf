output "bigquery_dataset" {
  value = google_bigquery_dataset.finflow.dataset_id
}

output "staging_bucket" {
  value = google_storage_bucket.staging.name
}
