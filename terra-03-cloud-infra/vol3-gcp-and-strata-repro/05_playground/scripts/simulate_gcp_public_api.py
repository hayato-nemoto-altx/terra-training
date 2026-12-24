#!/usr/bin/env python3
"""GCP Public API パイプライン (API Gateway -> Cloud Functions Gen2 -> Cloud Pub/Sub + Dead Letter Topic) ローカル実動エミュレータ"""
import argparse
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path
import re


class MockPubSubBroker:
    def __init__(self, main_topic: str, dlq_topic: str, max_attempts: int = 5):
        self.main_topic = main_topic
        self.dlq_topic = dlq_topic
        self.max_attempts = max_attempts
        self.topics: dict[str, list[dict]] = {main_topic: [], dlq_topic: []}
        self._seq = 0

    def publish(self, topic_name: str, data_bytes: bytes, **attributes) -> str:
        if topic_name not in self.topics:
            raise ValueError(f"Unknown Pub/Sub topic: {topic_name} (expected {self.main_topic})")
        self._seq += 1
        msg_id = f"ps-msg-{self._seq:05d}"
        self.topics[topic_name].append({
            "message_id": msg_id,
            "data": json.loads(data_bytes.decode("utf-8")),
            "attributes": attributes,
        })
        return msg_id

    def simulate_worker_delivery(self, poison_predicate) -> tuple[int, int]:
        """下流の Strata GKE ワーカーによる Pull 消費と、最大試行回数超過時の Dead Letter Topic 転送をエミュレート"""
        acked = 0
        dlq_routed = 0
        for msg in list(self.topics[self.main_topic]):
            attempts = 0
            while attempts < self.max_attempts:
                attempts += 1
                if not poison_predicate(msg["data"]):
                    acked += 1
                    break
            else:
                self.topics[self.dlq_topic].append({**msg, "delivery_attempts": attempts})
                dlq_routed += 1
        return acked, dlq_routed


def load_function_module(py_path: Path):
    spec = importlib.util.spec_from_file_location("student_gcp_public_api_fn", str(py_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def run_public_api_simulation(fn_path: Path, target_env: str = "dev", env_tf_dir: Path | None = None) -> list[str]:
    if not fn_path.exists():
        return [f"Cloud Functions ファイルが見つかりません: {fn_path}"]

    if env_tf_dir:
        main_tf_p = env_tf_dir / "main.tf"
        if not main_tf_p.exists():
            return [f"{main_tf_p} が見つかりません。"]
        tf_txt = main_tf_p.read_text(encoding="utf-8")
        if 'module "strata_public_api"' not in tf_txt:
            return [f"[{main_tf_p}] `module \"strata_public_api\"` の呼び出しが見つかりません。"]
        em = re.search(r'\benv\s*=\s*"(dev|stg|prd)"', tf_txt)
        if em:
            target_env = em.group(1)

    fn_mod = load_function_module(fn_path)
    secret = "sim-strata-public-api-hmac-2026"
    main_topic = f"gal-{target_env}-pubsub-publicapi"
    dlq_topic = f"gal-{target_env}-pubsub-publicapi-dlq"
    broker = MockPubSubBroker(main_topic, dlq_topic, max_attempts=5)

    old_env = dict(os.environ)
    os.environ["PUBLIC_API_HMAC_SECRET"] = secret
    os.environ["PUBSUB_TOPIC_NAME"] = main_topic
    os.environ["STRATA_ENV"] = target_env

    issues = []
    try:
        valid_body = json.dumps({
            "event_id": f"gcp-mon-{target_env}-001",
            "tenant": "meridiantravel",
            "system": "strata",
            "sys_code": "str",
            "env": target_env,
            "severity": "critical",
            "title": "[CRITICAL] Cloud Load Balancer 5xx ratio exceeded threshold",
        }).encode("utf-8")
        valid_sig = hmac.new(secret.encode("utf-8"), valid_body, hashlib.sha256).hexdigest()

        # Scenario 1: Valid signed Cloud Monitoring request -> 202 + Pub/Sub message with attributes
        c1, _ = fn_mod.handle_public_api_request(
            "POST", "/v1/alerts",
            {"User-Agent": "Google-Alerts/1.0", "X-Terra-Signature": valid_sig},
            valid_body, broker,
        )
        if c1 != 202 or len(broker.topics[main_topic]) != 1:
            issues.append(f"[シナリオ1: 正常受付] 正規リクエストが受理されませんでした (HTTP {c1}, queued={len(broker.topics[main_topic])})。")
        else:
            msg0 = broker.topics[main_topic][0]
            if msg0["data"].get("api_type") != "cloud_public_api":
                issues.append(f"[シナリオ1: 正規化] ペイロードの `api_type` が `'cloud_public_api'` になっていません: {msg0['data'].get('api_type')!r}")
            attrs = msg0["attributes"]
            for req_a in ("api_type", "tenant", "sys_code", "env"):
                if not attrs.get(req_a):
                    issues.append(f"[シナリオ1: Pub/Sub属性] publish 時のメッセージ属性 `{req_a}` が付与されていません。")

        # Scenario 2: Disallowed User-Agent -> 403
        c2, _ = fn_mod.handle_public_api_request(
            "POST", "/v1/alerts",
            {"User-Agent": "Mozilla/5.0", "X-Terra-Signature": valid_sig},
            valid_body, broker,
        )
        if c2 != 403:
            issues.append(f"[シナリオ2: UA検問] 非許可 User-Agent (`Mozilla/5.0`) が HTTP 403 で遮断されませんでした (HTTP {c2})。")

        # Scenario 3: Tampered HMAC signature -> 401
        c3, _ = fn_mod.handle_public_api_request(
            "POST", "/v1/alerts",
            {"User-Agent": "Google-Alerts/1.0", "X-Terra-Signature": "00" * 32},
            valid_body, broker,
        )
        if c3 != 401:
            issues.append(f"[シナリオ3: 署名検問] 不正な `X-Terra-Signature` が HTTP 401 で遮断されませんでした (HTTP {c3})。")

        # Scenario 4: Downstream worker DLQ routing after 5 failed delivery attempts
        poison_body = json.dumps({
            "event_id": "gcp-poison-999",
            "tenant": "meridiantravel",
            "sys_code": "str",
            "title": "[SIMULATE_WORKER_POISON_FAIL]",
        }).encode("utf-8")
        poison_sig = hmac.new(secret.encode("utf-8"), poison_body, hashlib.sha256).hexdigest()
        fn_mod.handle_public_api_request(
            "POST", "/v1/alerts",
            {"User-Agent": "AmazonSNS/1.0", "X-Terra-Signature": poison_sig},
            poison_body, broker,
        )
        acked, dlq_cnt = broker.simulate_worker_delivery(lambda d: "POISON" in d.get("title", ""))
        if acked != 1 or dlq_cnt != 1:
            issues.append(f"[シナリオ4: DLQ隔離] 下流処理結果が期待値 (acked=1, dlq=1) と一致しません (acked={acked}, dlq={dlq_cnt})。")
    finally:
        os.environ.clear()
        os.environ.update(old_env)

    if not issues:
        print(f"=== GCP Public API (APIGW ➔ Functions ➔ Pub/Sub + DLQ) 実動検証 (env={target_env}) ===")
        print(f"  ✅ シナリオ1（正常系）：署名通過 ➔ `{main_topic}` へ api_type='cloud_public_api' & 属性付き Publish OK")
        print("  ✅ シナリオ2（UA検問）：非許可 User-Agent の 403 遮断 OK")
        print("  ✅ シナリオ3（署名検問）：改ざんペイロードの 401 遮断 OK")
        print(f"  ✅ シナリオ4（DLQ保護）：5回配信失敗メッセージの `{dlq_topic}` 自動隔離 OK")
        print("\n✅ PASS!")

    return issues


def main():
    parser = argparse.ArgumentParser(description="Simulate GCP Public API Gateway -> Cloud Functions -> Pub/Sub")
    parser.add_argument("--function-file", required=True, help="functions_work/public_api_receiver.py")
    parser.add_argument("--target-env", choices=["dev", "stg", "prd"], default="dev")
    parser.add_argument("--env-tf-dir", help="gcp_work/envs/strata_dev 等のディレクトリ（指定時はモジュール呼び出しも連動検証）")
    args = parser.parse_args()

    issues = run_public_api_simulation(
        Path(args.function_file),
        target_env=args.target_env,
        env_tf_dir=Path(args.env_tf_dir) if args.env_tf_dir else None,
    )
    if issues:
        print("❌ GCP サーバーレスシミュレーション不合格:")
        for iss in issues:
            print(f"  ・{iss}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
