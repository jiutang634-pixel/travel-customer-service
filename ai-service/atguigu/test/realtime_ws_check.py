"""验证实时推送链路：WebSocket 订阅 -> 用户发消息 -> AI 回复 -> Redis 通道 -> WebSocket 推送。

对应原项目：RealtimeWorker 发布事件到 Redis，/api/v1/realtime 订阅通道转发给前端。
"""

import asyncio
import json
import uuid

import httpx
import websockets

CUSTOMER = "http://127.0.0.1:8000"
WS_URL = "ws://127.0.0.1:8000/api/v1/realtime"


async def receive_until(ws, predicate, timeout: float = 60.0) -> dict:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    last = {}
    while loop.time() < deadline:
        remaining = deadline - loop.time()
        try:
            raw = await asyncio.wait_for(ws.recv(), timeout=min(remaining, 10))
        except asyncio.TimeoutError:
            continue
        last = json.loads(raw)
        if predicate(last):
            return last
    return last


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        login = (await client.post(f"{CUSTOMER}/api/v1/auth/login", json={"user_id": "1"})).json()
        token = login["access_token"]
        print("登录:", login["nickname"])

        async with websockets.connect(WS_URL) as ws:
            await ws.send(json.dumps({"token": token}))
            connected = await asyncio.wait_for(ws.recv(), timeout=10)
            print("WS 握手:", connected)

            await client.post(
                f"{CUSTOMER}/api/v1/chat/messages",
                json={"message_id": f"msg_{uuid.uuid4().hex}", "type": "text",
                      "content": {"text": "我的会员等级是什么？"}},
                headers={"Authorization": f"Bearer {token}"},
            )
            print("已发送消息，等待推送 ...")

            pushed = await receive_until(
                ws,
                lambda msg: msg.get("event_type") != "connected" and ("text" in json.dumps(msg)),
                timeout=90,
            )
            print("收到推送:", json.dumps(pushed, ensure_ascii=False)[:600])


if __name__ == "__main__":
    asyncio.run(main())
