# ⚠️ 第4コマ改修用スターター：現在はメイントピックしかなく、DLQ・Cloud Functions Gen2・専用SA・API Gateway が未実装です！

resource "google_pubsub_topic" "public_api_main" {
  project = var.project_id
  name    = "gal-dev-hardcoded-topic"
}
