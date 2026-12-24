provider "datadog" {
  # セキュリティ鉄則: api_key / app_key はここに書かず、環境変数 DD_API_KEY / DD_APP_KEY から自動取得させる
  api_url = "https://api.${var.dd_site}/"

  default_tags {
    tags = {
      managed_by = "terraform"
      env        = var.env
    }
  }
}
