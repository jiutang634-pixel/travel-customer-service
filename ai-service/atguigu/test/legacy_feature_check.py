"""验证原项目的两条核心链路在换域后是否仍然可用：
1. 业务对象消息（type=object）与文本消息合并成一轮
2. 人工转接：AI 请求转人工 -> 工单生成 -> 客服接单/回复/关闭
"""

import json
import time
import urllib.error
import urllib.request
import uuid

import jwt

CUSTOMER = "http://127.0.0.1:8000"
JWT_SECRET = "ecommerce-secret"


def call(method: str, url: str, body: dict | None = None, token: str | None = None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            raw = response.read().decode("utf-8")
        return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        return {"__http_error__": exc.code, "__detail__": exc.read().decode("utf-8", "ignore")[:300]}


def send_text(token: str, text: str) -> None:
    call("POST", f"{CUSTOMER}/api/v1/chat/messages",
         {"message_id": f"msg_{uuid.uuid4().hex}", "type": "text", "content": {"text": text}}, token)


def send_object(token: str, obj: dict) -> None:
    call("POST", f"{CUSTOMER}/api/v1/chat/messages",
         {"message_id": f"msg_{uuid.uuid4().hex}", "type": "object", "content": obj}, token)


def wait_reply(token: str, expect_more: int, timeout: int = 90) -> dict:
    deadline = time.time() + timeout
    latest = {}
    while time.time() < deadline:
        time.sleep(2)
        history = call("GET", f"{CUSTOMER}/api/v1/chat/history", token=token)
        replies = [m for m in history.get("messages", []) if m.get("role") != "USER"]
        latest = history
        if len(replies) >= expect_more:
            return history
    return latest


def main() -> None:
    token = call("POST", f"{CUSTOMER}/api/v1/auth/login", {"user_id": "1"})["access_token"]
    staff_token = jwt.encode({"user_id": "staff_1", "role": "staff"}, JWT_SECRET, algorithm="HS256")

    print("=" * 72)
    print("测试 A：对象消息 + 文本 合并成一轮")
    send_text(token, "这个订单我什么时候入住？")
    time.sleep(0.2)
    send_object(token, {"object_type": "order", "orderId": 301, "orderNo": "ORD0000000301"})
    history = wait_reply(token, expect_more=1)
    for message in history.get("messages", [])[-3:]:
        content = message.get("content") or {}
        print(f"[{message.get('role')}] type={message.get('message_type') if message.get('message_type') else ''} "
              f"reply_type={content.get('reply_type')} text={(content.get('text') or '')[:300]}")

    print("=" * 72)
    print("测试 B：请求转人工")
    before = len([m for m in call("GET", f"{CUSTOMER}/api/v1/chat/history", token=token)["messages"] if m.get("role") != "USER"])
    send_text(token, "我要转人工客服，这个问题你解决不了")
    history = wait_reply(token, expect_more=before + 1)
    last = [m for m in history.get("messages", []) if m.get("role") != "USER"][-1]
    print("AI 回复 reply_type:", (last.get("content") or {}).get("reply_type"))
    print("AI 回复 text:", ((last.get("content") or {}).get("text") or "")[:200])
    print("会话模式:", history.get("conversation_mode"))

    print("=" * 72)
    print("测试 C：客服端工单处理")
    handoffs = call("GET", f"{CUSTOMER}/api/v1/handoffs", token=staff_token)
    print("工单列表:", json.dumps(handoffs, ensure_ascii=False, default=str)[:400])
    if isinstance(handoffs, list) and handoffs:
        handoff = handoffs[0]
        handoff_id = handoff.get("id") or handoff.get("handoff_id")
        print("接单:", call("POST", f"{CUSTOMER}/api/v1/handoffs/{handoff_id}/accept", token=staff_token))
        print("客服回复:", call("POST", f"{CUSTOMER}/api/v1/handoffs/{handoff_id}/messages",
                           {"text": "您好，我是人工客服，正在为您核实订单信息。"}, staff_token))
        time.sleep(2)
        user_side = call("GET", f"{CUSTOMER}/api/v1/chat/history", token=token)
        for message in user_side.get("messages", [])[-2:]:
            content = message.get("content") or {}
            print(f"  用户侧看到 [{message.get('role')}] {(content.get('text') or '')[:200]}")
        print("关闭工单:", call("POST", f"{CUSTOMER}/api/v1/handoffs/{handoff_id}/resolve", token=staff_token))
        after = call("GET", f"{CUSTOMER}/api/v1/chat/history", token=token)
        print("关闭后会话模式:", after.get("conversation_mode"))


if __name__ == "__main__":
    main()
