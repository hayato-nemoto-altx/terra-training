#!/usr/bin/env python3
"""⚠️ 第3コマ改修用スターター：User-Agent 検問・X-Terra-Signature HMAC検証・api_type='cloud_public_api' 正規化が未実装です！"""
import json
import os


def handle_public_api_request(
    method: str,
    path: str,
    headers: dict[str, str],
    raw_body: bytes,
    pubsub_publisher,
) -> tuple[int, dict]:
    # ❌ 署名も User-Agent も一切チェックせずそのまま Pub/Sub に流してしまっている！
    payload = json.loads(raw_body.decode("utf-8") or "{}")
    topic_name = os.environ.get("PUBSUB_TOPIC_NAME", "gal-dev-pubsub-publicapi")
    msg_id = pubsub_publisher.publish(topic_name, json.dumps(payload).encode("utf-8"))
    return 202, {"accepted": True, "message_id": msg_id}
