import json
from typing import Annotated, Any

from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime
from langchain_core.tools import tool
from langgraph.types import Command

from atguigu.agent.harness.rule.skill import SKILL_CATALOG
from atguigu.agent.harness.run.context import AgentRunContext
from atguigu.agent.harness.tools.executor import tool_executor
from atguigu.app.services.admin import search_kb
from atguigu.infrastructure.client import BusinessClient


# ============================ 业务工具 ============================

@tool
async def search_areas(
        keyword: Annotated[str, "城市或地区名称，例如 北京、上海、杭州"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    按名称查询行政区划，得到后续查询酒店、景区所需的 areaId。
    用户只说到城市名、还没有 areaId 时先调用本工具。
    返回城市与区县的 areaId、名称、全称和层级（level=2 是城市，酒店与景区按城市归属）。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {"keyword": keyword, "level": 2}

    return await tool_executor.execute_tool(
        runtime,
        "search_areas",
        tool_arguments,
        lambda: business_client.get_json("/areas", query_params={"keyword": keyword, "level": 2})
    )


@tool
async def search_hotels(
        area_id: Annotated[int, "城市地区 ID，来自 search_areas 返回的 areaId（level=2）"],
        check_in_date: Annotated[str, "入住日期，格式 YYYY-MM-DD"],
        check_out_date: Annotated[str, "离店日期，格式 YYYY-MM-DD，必须晚于入住日期"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    按城市和入住日期搜索在售酒店。
    用户询问某个城市有哪些酒店、价格、星级、评分时调用。
    返回酒店名称、类型、星级、地址、最低售价、可用房量与设施标签。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {
        "area_id": area_id,
        "check_in_date": check_in_date,
        "check_out_date": check_out_date,
    }

    return await tool_executor.execute_tool(
        runtime,
        "search_hotels",
        tool_arguments,
        lambda: business_client.get_json(
            "/hotels",
            query_params={
                "areaId": area_id,
                "checkInDate": check_in_date,
                "checkOutDate": check_out_date,
            }
        )
    )


@tool
async def search_scenic_spots(
        area_id: Annotated[int, "城市地区 ID，来自 search_areas 返回的 areaId（level=2）"],
        travel_date: Annotated[str, "游玩日期，格式 YYYY-MM-DD"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    按城市和游玩日期搜索景区门票产品。
    用户询问某个城市有什么景点、门票价格、等级（5A/4A）时调用。
    返回景区名称、类型、等级、地址、最低票价与余票数量。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {"area_id": area_id, "travel_date": travel_date}

    return await tool_executor.execute_tool(
        runtime,
        "search_scenic_spots",
        tool_arguments,
        lambda: business_client.get_json(
            "/scenic-spots",
            query_params={"areaId": area_id, "travelDate": travel_date}
        )
    )


@tool
async def get_product_detail(
        product_type: Annotated[str, "产品类型，取值 hotel 或 scenic"],
        product_id: Annotated[int, "产品编号，来自搜索结果里的 hotelId 或 scenicSpotId"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    查询单个旅行产品的详情。
    用户已经明确酒店编号或景区编号，并询问详情、房型、票种、价格或库存时调用。
    hotel 返回酒店详情与房型列表，scenic 返回景区详情与票种列表。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {"product_type": product_type, "product_id": product_id}

    def operate():
        if product_type == "hotel":
            return _hotel_detail(business_client, product_id)
        if product_type == "scenic":
            return _scenic_detail(business_client, product_id)
        raise ValueError(f"不支持的产品类型：{product_type}，只能是 hotel 或 scenic")

    return await tool_executor.execute_tool(runtime, "get_product_detail", tool_arguments, operate)


async def _hotel_detail(business_client: BusinessClient, product_id: int) -> dict[str, Any]:
    detail = await business_client.get_json(f"/hotels/{product_id}")
    if not detail.get("success"):
        return detail
    room_types = await business_client.get_json(f"/hotels/{product_id}/room-types")
    return {
        "success": True,
        "code": "ok",
        "message": "查询成功",
        "data": {
            "hotel": detail.get("data"),
            "roomTypes": (room_types.get("data") or {}).get("list") if room_types.get("success") else None,
        },
    }


async def _scenic_detail(business_client: BusinessClient, product_id: int) -> dict[str, Any]:
    detail = await business_client.get_json(f"/scenic-spots/{product_id}")
    if not detail.get("success"):
        return detail
    ticket_types = await business_client.get_json(f"/scenic-spots/{product_id}/ticket-types")
    return {
        "success": True,
        "code": "ok",
        "message": "查询成功",
        "data": {
            "scenicSpot": detail.get("data"),
            "ticketTypes": (ticket_types.get("data") or {}).get("list") if ticket_types.get("success") else None,
        },
    }


@tool
async def list_orders(runtime: ToolRuntime[AgentRunContext]) -> str:
    """
    查询当前用户的订单列表。
    用户询问自己的订单但没有明确订单号时调用。
    返回订单号、订单 ID、订单类型、状态、应付金额、已付金额与下单时间，只读取数据。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)

    return await tool_executor.execute_tool(
        runtime,
        "list_orders",
        {},
        lambda: business_client.get_json("/orders", query_params={"pageSize": 50})
    )


@tool
async def get_order(
        order_id: Annotated[str, "订单号（如 ORD0000000001）或订单 ID（纯数字）"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    查询当前用户的一条订单详情。
    用户已经给出订单号或订单 ID，询问状态、金额、购买内容、支付记录时调用。
    返回订单状态、金额明细、订单明细项与支付记录，只读取数据，不取消订单或办理退款。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {"order_id": str(order_id).strip()}

    return await tool_executor.execute_tool(
        runtime,
        "get_order",
        tool_arguments,
        lambda: _resolve_order_detail(business_client, tool_arguments["order_id"])
    )


async def _resolve_order_detail(business_client: BusinessClient, raw_order_id: str) -> dict[str, Any]:
    """把订单号或订单 ID 解析成业务接口需要的数字订单 ID，再查询详情"""

    if raw_order_id.isdigit():
        resolved = raw_order_id
    else:
        orders = await business_client.get_json("/orders", query_params={"pageSize": 100})
        if not orders.get("success"):
            return orders
        matched = next(
            (
                order for order in (orders.get("data") or {}).get("list", [])
                if str(order.get("orderNo", "")).upper() == raw_order_id.upper()
            ),
            None
        )
        if matched is None:
            return {
                "success": False,
                "code": "ORDER_NOT_FOUND",
                "message": f"当前用户名下没有找到订单 {raw_order_id}",
                "data": None,
            }
        resolved = str(matched["orderId"])

    return await business_client.get_json(f"/orders/{resolved}")


@tool
async def list_refund_requests(
        runtime: ToolRuntime[AgentRunContext],
        order_id: Annotated[str | None, "可选订单号或订单 ID；提供后只查询该订单的退款记录"] = None
) -> str:
    """
    查询当前用户的退款申请记录与处理结果。
    用户询问退款进度、退款是否到账，或订单是否已退款时调用。
    已经给出订单号时按订单查询，否则返回当前用户的全部退款记录。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {"order_id": order_id} if order_id else {}

    return await tool_executor.execute_tool(
        runtime,
        "list_refund_requests",
        tool_arguments,
        lambda: _refund_records(business_client, order_id)
    )


async def _refund_records(business_client: BusinessClient, order_id: str | None) -> dict[str, Any]:
    if not order_id:
        return await business_client.get_json("/refund-requests", query_params={"pageSize": 50})

    resolved = str(order_id).strip()
    if not resolved.isdigit():
        detail = await _resolve_order_detail(business_client, resolved)
        if not detail.get("success"):
            return detail
        resolved = str((detail.get("data") or {}).get("orderId"))

    return await business_client.get_json(f"/orders/{resolved}/refund-records")


@tool
async def get_member_account(runtime: ToolRuntime[AgentRunContext]) -> str:
    """
    查询当前用户的会员等级、积分余额、累计积分与成长值。
    用户询问自己的会员情况或积分时调用。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)

    return await tool_executor.execute_tool(
        runtime,
        "get_member_account",
        {},
        lambda: business_client.get_json("/me/member-account")
    )


@tool
async def search_products(
        keyword: Annotated[str, "用户想找的产品关键词，例如 泳池、温泉、故宫、亲子、外滩"],
        runtime: ToolRuntime[AgentRunContext],
        product_type: Annotated[str | None, "产品类型，可选 hotel 或 scenic；不确定时不传"] = None,
        area_id: Annotated[int | None, "可选的地区 ID，来自 search_areas"] = None,
) -> str:
    """
    按关键词模糊搜索旅行产品（酒店或景区）。
    用户用自然语言描述需求、但还没有明确目标时优先调用本工具，例如“有没有带泳池的酒店”。
    返回匹配的产品类型、产品 ID、名称、简介、所在地区与星级/等级。
    需要价格、房型或票种时，再用 get_product_detail 查询详情。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments: dict[str, Any] = {"keyword": keyword}
    query_params: dict[str, Any] = {"keyword": keyword, "pageSize": 20}
    if product_type:
        tool_arguments["product_type"] = product_type
        query_params["productType"] = product_type
    if area_id:
        tool_arguments["area_id"] = area_id
        query_params["areaId"] = area_id

    return await tool_executor.execute_tool(
        runtime,
        "search_products",
        tool_arguments,
        lambda: business_client.get_json("/products/search", query_params=query_params)
    )


@tool
async def search_transport(
        transport_type: Annotated[str, "交通方式，取值 flight（航班）或 train（火车）"],
        departure_area_id: Annotated[int, "出发城市地区 ID，来自 search_areas"],
        arrival_area_id: Annotated[int, "到达城市地区 ID，来自 search_areas"],
        departure_date: Annotated[str, "出发日期，格式 YYYY-MM-DD"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    查询两个城市之间某一天的航班或火车班次与票价。
    用户询问“北京到上海明天有什么航班/高铁”这类问题时调用。
    返回班次号、出发到达时间、舱位/坐席、票价与余票。
    """

    business_client = BusinessClient(user_id=runtime.context.user_id)
    tool_arguments = {
        "transport_type": transport_type,
        "departure_area_id": departure_area_id,
        "arrival_area_id": arrival_area_id,
        "departure_date": departure_date,
    }

    def operate():
        if transport_type not in ("flight", "train"):
            return {
                "success": False,
                "code": "INVALID_TRANSPORT_TYPE",
                "message": f"不支持的交通方式 {transport_type}，只能是 flight 或 train",
                "data": None,
            }
        path = "/flights/search" if transport_type == "flight" else "/trains/search"
        return business_client.get_json(
            path,
            query_params={
                "departureAreaId": departure_area_id,
                "arrivalAreaId": arrival_area_id,
                "departureDate": departure_date,
            }
        )

    return await tool_executor.execute_tool(runtime, "search_transport", tool_arguments, operate)


# ============================ 指引与知识工具 ============================

@tool
async def load_skill(
        skill_code: Annotated[str, "用户当前问题最相关的领域码"],
        runtime: ToolRuntime[AgentRunContext],
) -> Command:
    """
    加载与用户问题对应的客服领域技能。
    用户问题属于某个领域，或用户问题切换到另一个领域时调用。
    加载后返回该领域技能的处理指引。
    """
    skill_definition = SKILL_CATALOG.get_skill_definition(skill_code)
    skill_guidance = "\n".join(
        f"{index}. {guidance}" for index, guidance in enumerate(skill_definition.guidance, start=1))
    return Command(
        update={
            "skill_code": skill_code,
            "messages": [ToolMessage(
                content=f"已经加载领域技能{skill_code}下的领域码，且该领域下的领域技能规则是{skill_guidance}",
                tool_call_id=runtime.tool_call_id)]
        }
    )


@tool
async def search_knowledge(
        query: Annotated[str, "需要查询的平台规则、退改政策或服务说明"],
        runtime: ToolRuntime[AgentRunContext]
) -> str:
    """
    查询平台知识内容。
    用户询问退改规则、退款政策、发票、入住须知时调用。
    该工具不用于查询订单、酒店、景区价格或退款进度等实时业务数据。
    """
    return await tool_executor.execute_tool(
        runtime=runtime,
        tool_name="search_knowledge",
        tool_arguments={"query": query},
        operate=lambda: search_kb()
    )
