from typing import Any

from atguigu.agent.harness.rule.action import ACTION_CATALOG, ActionCode
from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.agent.llm.output import PageAction
from atguigu.app.models.models import AgentToolCall
from atguigu.common.utils import normalized_resource_id


def validate_action(
        page_action: PageAction | None,
        successful_bs_tool_calls: list[AgentToolCall]) -> dict[str, Any] | None:
    """
    职责：校验写操作
    """

    # 1. 读操作过滤掉
    if page_action is None:
        return None

    # 2. 写操作
    # 2.1 校验action_code行动码是否是页面白名单允许的
    action_code = page_action.action_code
    action_definition = ACTION_CATALOG.get_action_definition(action_code)
    if action_definition is None:
        raise ValidatedAgentOutputError(f"生成的行动码{action_code}，不在可用的页面动作允许范围之内")

    # 2.2 校验resource_id(订单号或订单ID)  # 我想取消订单 ORD0000000001  (resource_id="ORD0000000001")
    normalize_resource_id = normalized_resource_id(page_action.resource_id)
    order_info_data = _validate_get_order(normalize_resource_id, successful_bs_tool_calls)

    # 2.3 校验行动码对应的状态是否是允许的状态
    _validate_action_code_order_status(action_code, str(order_info_data["statusCode"]), normalize_resource_id)

    # 2.4 为对应的行动码生成操作按钮信息
    return action_definition.build_page(normalize_resource_id)


def _validate_get_order(normalize_resource_id: str,
                        successful_bs_tool_calls: list[AgentToolCall]
                        ) -> dict[str, Any]:
    """
    职责：确认工具调用记录中是否存在 get_order 工具成功确认过该订单。
    旅游订单同时有订单号（orderNo）与订单 ID（orderId），两者任一匹配即可。
    """

    for successful_bs_tool_call in successful_bs_tool_calls:

        if successful_bs_tool_call.tool_name != "get_order" or successful_bs_tool_call.success is not True:
            continue

        order_data = successful_bs_tool_call.result.get("data") or {}
        order_keys = {
            normalized_resource_id(str(order_data.get("orderNo"))),
            normalized_resource_id(str(order_data.get("orderId"))),
        }
        if normalize_resource_id in order_keys:
            return order_data

    raise ValidatedAgentOutputError(
        f"页面动作引用的订单未经 get_order 工具成功确认：{normalize_resource_id}"
    )


def _validate_action_code_order_status(action_code: ActionCode,
                                       order_status: str,
                                       normalize_resource_id: str
                                       ):
    # 1. 定义行动码和状态的映射表
    action_order_status_mapping = {
        ActionCode.CANCEL_ORDER: ("paid", "pending_payment"),
        ActionCode.APPLY_REFUND: ("paid", "in_progress", "finished"),
        ActionCode.VIEW_TRAVELERS: ("paid", "pending_payment", "in_progress", "finished", "cancelled"),
    }

    allowed = action_order_status_mapping.get(action_code)
    if allowed is None:
        return

    # 2. 页面行动对应的订单状态不被允许
    if order_status not in allowed:
        raise ValidatedAgentOutputError(
            f"订单 {normalize_resource_id} 当前状态为 {order_status}，不支持生成 {action_code} 页面跳转动作"
        )
