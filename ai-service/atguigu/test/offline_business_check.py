"""离线验证：不经 LLM，直接验证业务客户端与工具的数据链路。

用途：在未配置 LLM_API_KEY 之前，确认"换域"工作在数据层面是对的。
"""

import asyncio
import json

from atguigu.infrastructure.client import BusinessClient


async def main() -> None:
    client = BusinessClient(user_id="1")

    areas = await client.get_json("/areas", query_params={"keyword": "北京", "level": 2})
    print("1) /areas:", json.dumps(areas, ensure_ascii=False)[:200])

    hotels = await client.get_json(
        "/hotels",
        query_params={"areaId": 2, "checkInDate": "2026-12-08", "checkOutDate": "2026-12-09"},
    )
    hotel_list = (hotels.get("data") or {}).get("list") or []
    print(f"2) /hotels: success={hotels['success']} 数量={len(hotel_list)} 首个={hotel_list[0]['hotelName'] if hotel_list else None}")

    orders = await client.get_json("/orders", query_params={"pageSize": 5})
    order_list = (orders.get("data") or {}).get("list") or []
    print(f"3) /orders: 数量={len(order_list)} 首个={order_list[0] if order_list else None}")

    order_id = order_list[0]["orderId"]
    detail = await client.get_json(f"/orders/{order_id}")
    print(f"4) /orders/{order_id}: statusCode={detail['data']['statusCode']}")

    member = await client.get_json("/me/member-account")
    print("5) /me/member-account:", json.dumps(member.get("data"), ensure_ascii=False))

    # 越权校验：用户 2 访问用户 1 的订单，业务服务应拒绝
    other = BusinessClient(user_id="2")
    forbidden = await other.get_json(f"/orders/{order_id}")
    print(f"6) 越权访问用户1的订单: success={forbidden['success']} code={forbidden['code']} message={forbidden['message']}")


if __name__ == "__main__":
    asyncio.run(main())
