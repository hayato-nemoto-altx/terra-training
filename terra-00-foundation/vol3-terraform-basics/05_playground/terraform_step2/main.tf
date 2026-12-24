locals {
  host_id = "${var.sys_code}-${var.env}-${var.role}01"

  # TODO(第2コマ Step 2): Terra 必須5共通タグ (tenant, system, sys_code, env, managed_by) が揃うように補完してください
  common_tags = {
    tenant   = var.tenant
    sys_code = var.sys_code
    env      = var.env
  }
}

resource "local_file" "service_manifest" {
  filename = "${path.module}/tmp_out/${local.host_id}.json"

  content = jsonencode({
    host_id              = local.host_id
    instance_count       = var.instance_count
    cpu_critical_percent = var.cpu_critical_percent
    tags                 = local.common_tags
  })
}
