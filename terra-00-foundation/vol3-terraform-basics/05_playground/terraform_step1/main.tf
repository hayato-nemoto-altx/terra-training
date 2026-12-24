resource "local_file" "mesa_eap_manifest" {
  filename = "${path.module}/tmp_out/msa-dev-eap01.json"

  content = jsonencode({
    host_id     = "msa-dev-eap01"
    tenant      = "platform"
    system      = "mesa"
    sys_code    = "msa"
    env         = "dev"
    role        = "ingest_ap"
    listen_port = 8081
    managed_by  = "terraform"
  })
}
