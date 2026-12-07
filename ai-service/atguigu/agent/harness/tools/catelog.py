from enum import StrEnum
from langchain.tools import BaseTool

from atguigu.agent.harness.tools.definitions import search_areas, search_hotels, search_scenic_spots, \
    get_product_detail, search_products, search_transport, list_orders, get_order, list_refund_requests, \
    get_member_account, load_skill, search_knowledge


class ToolCategory(StrEnum):
    """
    工具的类别
    """

    BUSINESS = "BUSINESS"  # 业务类型的工具
    KNOWLEDGE = "KNOWLEDGE"  # 知识检索类型的工具
    GUIDANCE = "GUIDANCE"  # 加载技能的工具


class ToolCatalog:
    """
    职责：管理工具
    """

    def __init__(self, tools: list[tuple[BaseTool, ToolCategory]]):
        self.tools = [tool for tool, _ in tools]  # 获取到所有的工具对象
        self.tool_category = {tool.name: category for tool, category in tools}  # 映射表存储工具名和工具的类别

    def get_agent_tools(self):
        """
        职责： 获取所有的工具对象，交给Agent使用
        """

        return self.tools

    def get_tool_category(self, tool_name: str) -> ToolCategory:
        """
        职责： 根据工具名获取工具的类别
        """
        return self.tool_category[tool_name]


# 实例化工具目录对象(PEP8)
TOOL_CATALOG = ToolCatalog(
    tools=[
        (search_areas, ToolCategory.BUSINESS),
        (search_hotels, ToolCategory.BUSINESS),
        (search_scenic_spots, ToolCategory.BUSINESS),
        (get_product_detail, ToolCategory.BUSINESS),
        (search_products, ToolCategory.BUSINESS),
        (search_transport, ToolCategory.BUSINESS),
        (list_orders, ToolCategory.BUSINESS),
        (get_order, ToolCategory.BUSINESS),
        (list_refund_requests, ToolCategory.BUSINESS),
        (get_member_account, ToolCategory.BUSINESS),
        (load_skill, ToolCategory.GUIDANCE),
        (search_knowledge, ToolCategory.KNOWLEDGE)
    ]

)
