-- Caldera 2層データベース (event_db / core_db) オフライン検証用初期データセット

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
    severity TEXT NOT NULL,
    dedup_key TEXT NOT NULL,
    occurrence_count INTEGER NOT NULL DEFAULT 1,
    notify_state TEXT NOT NULL,
    ticket_ref TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- 第1層: event_db.raw_events
INSERT INTO event_db.raw_events VALUES
  (101, 'evt-20261224-001', 'datadog_webhook',  'terramart',      'bsn', 'prd', 'critical', '{"api_type":"datadog_webhook","tenant":"terramart","sys_code":"bsn","title":"Bison PGW timeout"}', 'PROCESSED',  0, '2026-12-24 02:20:10'),
  (102, 'evt-20261224-002', 'datadog_webhook',  'terramart',      'cht', 'prd', 'critical', '{"api_type":"datadog_webhook","tenant":"terramart","sys_code":"cht","title":"Cheetah DB deadlock"}', 'PROCESSED',  0, '2026-12-24 03:12:46'),
  (103, 'evt-20261224-003', 'zabbix_action',    'atlascargo',     'msa', 'prd', 'critical', '{"api_type":"zabbix_action","tenant":"atlascargo","sys_code":"msa","title":"Warehouse agent unreachable"}', 'PROCESSED',  0, '2026-12-24 03:30:00'),
  (104, 'evt-20261224-004', 'cloud_public_api', 'meridiantravel', 'cny', 'prd', 'critical', '{"api_type":"cloud_public_api","tenant":"meridiantravel","sys_code":"cny","title":"API GW 5xx burst"}', 'PROCESSED',  0, '2026-12-24 03:45:12'),
  (105, 'evt-20261224-005', 'datadog_webhook',  'terramart',      'bvr', 'stg', 'warning',  '{"api_type":"datadog_webhook","tenant":"terramart","sys_code":"bvr","env":"stg","title":"Maintenance window"}', 'SUPPRESSED', 0, '2026-12-24 04:00:00'),
  (106, 'evt-20261224-006', 'remote_mail',      'veritasmedia',   'flc', 'prd', 'critical', '{"api_type":"","tenant":"veritasmedia","error":"LEGACY_S3_MISSING_API_TYPE"}', 'ERROR',      3, '2026-12-24 04:05:11'),
  (107, 'evt-20261224-007', 'remote_mail',      'veritasmedia',   'flc', 'prd', 'warning',  '{"api_type":"","tenant":"veritasmedia","error":"MALFORMED_MIME_HEADER"}',      'ERROR',      3, '2026-12-24 04:06:49'),
  (108, 'evt-20261224-008', 'datadog_webhook',  'terrapay',       'bsn', 'prd', 'critical', '{"api_type":"datadog_webhook","tenant":"terrapay","sys_code":"bsn","title":"Auth latency high"}', 'NEW',        0, '2026-12-24 04:19:58'),
  (109, 'evt-20261224-009', 'zabbix_action',    'atlascargo',     'cld', 'prd', 'warning',  '{"api_type":"zabbix_action","tenant":"atlascargo","sys_code":"cld","title":"Disk usage 78%"}', 'PROCESSED',  0, '2026-12-24 04:20:30');

-- 第2層: core_db.incidents (PROCESSED になった 101, 102, 103, 104, 109 が昇格)
INSERT INTO core_db.incidents VALUES
  ('INC-20261224-001', 101, 'terramart',      'bsn', 'prd', 'critical', 'terramart:bsn:pgw_timeout:bsn-prd-api01',          2,  'SENT',    'ZENITH-901',  '2026-12-24 02:20:11', '2026-12-24 02:21:00'),
  ('INC-20261224-002', 102, 'terramart',      'cht', 'prd', 'critical', 'terramart:cht:db_deadlock:cht-prd-api02',          14, 'SENT',    'ZENITH-902',  '2026-12-24 03:12:47', '2026-12-24 03:25:10'),
  ('INC-20261224-003', 103, 'atlascargo',     'msa', 'prd', 'critical', 'atlascargo:msa:agent_ping_fail:atc-prd-app01',     27, 'FAILED',  NULL,          '2026-12-24 03:30:02', '2026-12-24 04:15:00'),
  ('INC-20261224-004', 104, 'meridiantravel', 'cny', 'prd', 'critical', 'meridiantravel:cny:apigw_5xx:cny-prd-apigw01',      6,  'FAILED',  NULL,          '2026-12-24 03:45:14', '2026-12-24 04:10:00'),
  ('INC-20261224-005', 109, 'atlascargo',     'cld', 'prd', 'warning',  'atlascargo:cld:disk_warn:cld-prd-db01',             1,  'PENDING', NULL,          '2026-12-24 04:20:31', '2026-12-24 04:20:31');
