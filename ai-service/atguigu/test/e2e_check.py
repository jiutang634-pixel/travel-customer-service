"""端到端验证：用户登录 -> AI Service Agent 推理 -> 工具调用 -> 结构化回复。

覆盖：产品咨询、订单列表/详情、知识库规则、退款记录、写操作（取消订单）。
"""

import json
import urllib.error
import urllib.request

CUSTOMER_BASE = "http://127.0.0.1:8000"
AI_BASE = "http://127.0.0.1:8002"
INTERNAL_TOKEN = "customer-internal-token"


def post(url: str, body: dict, headers: dict[str, str] | None = None) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        raw = response.read().decode("utf-8")
    return json.loads(raw) if raw else {}


def login(user_id: str) -> dict:
    return post(f"{CUSTOMER_BASE}/api/v1/auth/login", {"user_id": user_id})


def run_agent(token: str, text: str, conversation_id: str) -> dict:
    return post(
        f"{AI_BASE}/internal/v1/agent/runs",
        {
            "conversation_id": conversation_id,
            "message": [{"content": {"text": text}, "type": "text"}],
            "history": [],
        },
        {
            "Authorization": f"Bearer {token}",
            "X-Internal-Service-Token": INTERNAL_TOKEN,
        },
    )


def show(title: str, result: dict) -> None:
    print("=" * 72)
    print(title)
    print("-" * 72)
    print("reply_type:", result.get("reply_type"))
    print("text:", (result.get("text") or "")[:600])
    if result.get("choices"):
        print("choices:", json.dumps(result["choices"], ensure_ascii=False)[:300])
    if result.get("page_action"):
        print("page_action:", json.dumps(result["page_action"], ensure_ascii=False))
    if result.get("summary"):
        print("summary:", result["summary"])


CASES: list[tuple[str, str, str]] = [
    ("1", "有没有带泳池的酒店？", "关键词搜索产品"),
    ("1", "北京到上海明天有什么高铁？", "交通班次查询"),
    ("1", "北京明天有什么酒店推荐？", "产品咨询"),
    ("1", "我的订单 ORD0000000301 现在什么状态？", "订单详情"),
    ("1", "你们平台酒店可以免费取消吗？", "知识库-退改规则"),
    ("1", "我申请的退款现在什么进度？", "退款记录"),
    ("4", "帮我取消订单 ORD0000000004", "写操作-取消订单"),
]


def main() -> None:
    tokens: dict[str, str] = {}
    for user_id, question, label in CASES:
        if user_id not in tokens:
            account = login(user_id)
            tokens[user_id] = account["access_token"]
            print(f"\n[用户 {user_id}] 登录成功: {account['nickname']}")

        conversation_id = f"conv_case_{label}_{user_id}"
        try:
            result = run_agent(tokens[user_id], question, conversation_id)
            show(f"用例[{label}] 用户{user_id}: {question}", result)
        except urllib.error.HTTPError as exc:
            print(f"用例[{label}] 失败 HTTP {exc.code}: {exc.read().decode('utf-8', 'ignore')[:400]}")
        except Exception as exc:  # noqa: BLE001
            print(f"用例[{label}] 异常: {type(exc).__name__} {exc}")


if __name__ == "__main__":
    main()
