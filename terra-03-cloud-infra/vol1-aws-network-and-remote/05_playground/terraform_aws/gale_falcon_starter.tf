# ⚠️ 第3コマ改修用スターター：本番障害時にイベント消失と過剰権限を招く3つの欠陥があります！
#   1. Dead Letter Queue (redrive_policy) が設定されていない
#   2. SQS の visibility_timeout_seconds (10秒) が Lambda timeout (30秒) より短く重複実行される
#   3. IAM Role Policy にワイルドカード Action = "*" / Resource = "*" が使われている

resource "aws_s3_bucket" "gale_raw" {
  bucket = "gal-${var.env}-s3-raw-events"
  tags   = local.core_tags
}

resource "aws_sqs_queue" "gale_remote_shared" {
  name                       = "gal-${var.env}-sqs-remote-shared"
  visibility_timeout_seconds = 10
  tags                       = local.core_tags
}

resource "aws_iam_role_policy" "overprivileged_bad_policy" {
  name = "bad-wildcard-policy"
  role = "dummy"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = "*"
      Resource = "*"
    }]
  })
}
