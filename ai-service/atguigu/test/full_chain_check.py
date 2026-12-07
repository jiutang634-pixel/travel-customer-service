"""全链路验证：customer-service 轮次调度 -> ai-service -> 结果落库与推送。"""

import json
import time
import urllib.request
import uuid

CUSTOMER_BASE = "http://127.0.0.1:8000"


def call(method: str, url: str, body: dict | None = None, token: str | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw) if raw else {}


def main() -> None:
    account = call("POST", f"{CUSTOMER_BASE}/api/v1/auth/login", {"user_id": "1"})
    token = account["access_token"]
    print("登录:", account["nickname"])

    question = "帮我查一下我的订单"
    message_id = f"msg_{uuid.uuid4().hex}"
    status = call(
        "POST",
        f"{CUSTOMER_BASE}/api/v1/chat/messages",
        {"message_id": message_id, "type": "text", "content": {"text": question}},
        token,
    )
    print("发送消息:", question, "| 接口返回:", status or "204 No Content")

    history = None
    for attempt in range(1, 31):
        time.sleep(2)
        history = call("GET", f"{CUSTOMER_BASE}/api/v1/chat/history", token=token)
        messages = history.get("messages", [])
        ai_replies = [m for m in messages if m.get("role") != "USER"]
        print(f"  第 {attempt} 次轮询: 消息总数={len(messages)} AI回复数={len(ai_replies)}")
        if ai_replies:
            break

    print("=" * 72)
    print("会话 ID:", history.get("conversation_id"), "| 会话模式:", history.get("conversation_mode"))
    for message in history.get("messages", []):
        role = message.get("role")
        content = message.get("content") or {}
        if role == "USER":
            print(f"[用户] {content.get('text')}")
        else:
            print(f"[AI/{role}] reply_type={content.get('reply_type')}")
            print((content.get("text") or "")[:500])


if __name__ == "__main__":
    main()
