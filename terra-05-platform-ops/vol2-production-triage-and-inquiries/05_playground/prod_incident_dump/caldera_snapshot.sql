-- Caldera 商用2層DB スナップショット (2026-12-24 04:00:00Z 採取)

CREATE TABLE event_db.raw_events (
    raw_id INTEGER PRIMARY KEY,
    event_id TEXT NOT NULL,
    api_type TEXT NOT NULL,
    tenant TEXT NOT NULL,
    sys_code TEXT NOT NULL,
    env TEXT NOT NULL,
    severity TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    ingest_state TEXT NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    received_at TEXT NOT NULL
);

CREATE TABLE core_db.incidents (
    incident_id TEXT PRIMARY KEY,
    source_raw_id INTEGER NOT NULL,
    tenant TEXT NOT NULL,
    sys_code TEXT NOT NULL,
    env TEXT NOT NULL,
    host TEXT NOT NULL,
    severity TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    incident_status TEXT NOT NULL,
    auto_call INTEGER NOT NULL DEFAULT 0,
    notify_state TEXT NOT NULL,
    ticket_ref TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- event_db.raw_events
INSERT INTO event_db.raw_events VALUES
  (200, 'dd-tmr-20261224-0045', 'datadog_webhook',  'terramart',      'cht', 'prd', 'critical', '{"event_id":"dd-tmr-20261224-0045","api_type":"datadog_webhook","tenant":"terramart","sys_code":"cht","env":"prd","host":"cht-prd-api01","severity":"critical","title":"Order API latency high"}', 'PROCESSED',  0, '2026-12-24 00:45:10'),
  (201, 'zbx-atc-20261224-0112', 'zabbix_action',   'atlascargo',     'flc', 'prd', 'critical', '{"event_id":"zbx-atc-20261224-0112","api_type":"zabbix_action","tenant":"atlascargo","sys_code":"flc","env":"prd","host":"flc-prd-wrk01","severity":"critical","title":"Falcon relay worker memory > 95%"}', 'PROCESSED',  0, '2026-12-24 01:12:04'),
  (202, 'dd-tpy-20261224-0215', 'datadog_webhook',  'terrapay',       'bsn', 'stg', 'critical', '{"event_id":"dd-tpy-20261224-0215","api_type":"datadog_webhook","tenant":"terrapay","system":"bison","sys_code":"bsn","env":"stg","host":"bsn-stg-api01","severity":"critical","title":"Bison Auth DB latency spike"}', 'PROCESSED',  0, '2026-12-24 02:15:04'),
  (203, 'zbx-atc-20261224-0120', 'zabbix_action',   'atlascargo',     'msa', 'prd', 'warning',  '{"event_id":"zbx-atc-20261224-0120","api_type":"zabbix_action","tenant":"atlascargo","sys_code":"msa","env":"prd","host":"atc-prd-app01","severity":"warning","title":"Warehouse sync queue > 500"}', 'PROCESSED',  0, '2026-12-24 01:20:39'),
  (204, 'pubapi-mrd-0330',       'cloud_public_api','meridiantravel', 'cny', 'prd', 'critical', '{"event_id":"pubapi-mrd-0330","api_type":"cloud_public_api","tenant":"meridiantravel","sys_code":"cny","env":"prd","host":"cny-prd-apigw01","severity":"critical","title":"Connectivity fire-drill test"}', 'SUPPRESSED', 0, '2026-12-24 03:30:10'),
  (205, 'pubapi-mrd-0050',       'cloud_public_api','meridiantravel', 'cny', 'prd', 'warning',  '{"event_id":"pubapi-mrd-0050","api_type":"cloud_public_api","tenant":"meridiantravel","sys_code":"cny","env":"prd","host":"cny-prd-apigw02","severity":"warning","title":"Backend 4xx rate slightly elevated"}', 'PROCESSED',  0, '2026-12-24 00:50:15'),
  (206, 'mail-atc-20261224-0133','remote_mail',     'atlascargo',     'cld', 'prd', 'critical', '{"event_id":"mail-atc-20261224-0133","api_type":"remote_mail","tenant":"atlascargo","sys_code":"cld","env":"prd","host":"atc-prd-db01","severity":"critical","title":"Cold-storage DB connection pool exhausted"}', 'PROCESSED',  0, '2026-12-24 01:33:14'),
  (207, 'dd-tst-20261224-0138',  'datadog_webhook', 'terrastay',      'cht', 'prd', 'warning',  '{"event_id":"dd-tst-20261224-0138","api_type":"datadog_webhook","tenant":"terrastay","sys_code":"cht","env":"prd","host":"tst-prd-api01","severity":"warning","title":"Booking search slow query"}', 'PROCESSED',  0, '2026-12-24 01:38:00'),
  (208, 'dd-tpy-20261224-0140',  'datadog_webhook', 'terrapay',       'bsn', 'prd', 'warning',  '{"event_id":"dd-tpy-20261224-0140","api_type":"datadog_webhook","tenant":"terrapay","sys_code":"bsn","env":"prd","host":"bsn-prd-api01","severity":"warning","title":"Settlement retry ratio > 2%"}', 'PROCESSED',  0, '2026-12-24 01:40:20'),
  (209, 'zbx-atc-20261224-0144', 'zabbix_action',   'atlascargo',     'flc', 'prd', 'warning',  '{"event_id":"zbx-atc-20261224-0144","api_type":"zabbix_action","tenant":"atlascargo","sys_code":"flc","env":"prd","host":"flc-prd-wrk02","severity":"warning","title":"Disk /var/log usage 81%"}', 'PROCESSED',  0, '2026-12-24 01:44:49');

-- core_db.incidents
INSERT INTO core_db.incidents VALUES
  ('INC-20261224-0101', 200, 'terramart',      'cht', 'prd', 'cht-prd-api01',   'critical', 'tmr:cht:latency:cht-prd-api01',     2, 'RESOLVED', 1, 'SENT',   'ZENITH-1101', '2026-12-24 00:45:11', '2026-12-24 00:58:00'),
  ('INC-20261224-0102', 205, 'meridiantravel', 'cny', 'prd', 'cny-prd-apigw02', 'warning',  'mrd:cny:4xx:cny-prd-apigw02',       1, 'RESOLVED', 0, 'SENT',   'MRD_OPS-842', '2026-12-24 00:50:16', '2026-12-24 01:05:00'),
  ('INC-20261224-0103', 201, 'atlascargo',     'flc', 'prd', 'flc-prd-wrk01',   'critical', 'atc:flc:mem95:flc-prd-wrk01',       8, 'RESOLVED', 1, 'FAILED', NULL,          '2026-12-24 01:12:05', '2026-12-24 01:29:00'),
  ('INC-20261224-0105', 203, 'atlascargo',     'msa', 'prd', 'atc-prd-app01',   'warning',  'atc:msa:syncq:atc-prd-app01',       4, 'RESOLVED', 0, 'FAILED', NULL,          '2026-12-24 01:20:40', '2026-12-24 01:35:00'),
  ('INC-20261224-0106', 202, 'terrapay',       'bsn', 'stg', 'bsn-stg-api01',   'critical', 'tpy:bsn:auth_lat:bsn-stg-api01',    1, 'RESOLVED', 0, 'SENT',   'SLACK-STG',   '2026-12-24 02:15:05', '2026-12-24 02:25:00'),
  ('INC-20261224-0107', 207, 'terrastay',      'cht', 'prd', 'tst-prd-api01',   'warning',  'tst:cht:slowq:tst-prd-api01',       1, 'RESOLVED', 0, 'SENT',   'TST_SRE-119', '2026-12-24 01:38:01', '2026-12-24 01:50:00'),
  ('INC-20261224-0108', 206, 'atlascargo',     'cld', 'prd', 'atc-prd-db01',    'critical', 'atc:cld:dbpool:atc-prd-db01',       6, 'OPEN',     1, 'FAILED', NULL,          '2026-12-24 01:33:15', '2026-12-24 01:55:00'),
  ('INC-20261224-0109', 208, 'terrapay',       'bsn', 'prd', 'bsn-prd-api01',   'warning',  'tpy:bsn:retry2:bsn-prd-api01',      1, 'RESOLVED', 0, 'SENT',   'ZENITH-1109', '2026-12-24 01:40:21', '2026-12-24 01:52:00'),
  ('INC-20261224-0111', 209, 'atlascargo',     'flc', 'prd', 'flc-prd-wrk02',   'warning',  'atc:flc:disk81:flc-prd-wrk02',      1, 'OPEN',     0, 'FAILED', NULL,          '2026-12-24 01:44:50', '2026-12-24 01:44:50');
