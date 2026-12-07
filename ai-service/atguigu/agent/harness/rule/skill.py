from enum import StrEnum
from dataclasses import dataclass


class SkillCode(StrEnum):
    """
    领域分组（五个领域，五个组）
    """

    PRODUCT_SERVICE = "product_service"
    ORDER_SERVICE = "order_service"
    REFUND_SERVICE = "refund_service"
    MEMBER_SERVICE = "member_service"
    POLICY_SERVICE = "policy_service"


@dataclass(slots=True, frozen=True)
class SkillDefinition:
    """定义技能包"""
    skill_code: SkillCode  # 技能属于哪个领域下
    description: str  # 技能包的描述
    tools: list[str]  # 技能包下的干活工具的名字
    guidance: list[str]  # 技能包的指导规则


class SkillCatalog:
    """
    职责：集中管理技能包
    """

    def __init__(self, skill_definitions: list[SkillDefinition]):
        self.skill_definitions = skill_definitions
        self.code_mapping = {skill.skill_code: skill for skill in skill_definitions}

    def get_skill_definitions(self) -> list[SkillDefinition]:
        return self.skill_definitions

    def get_skill_definition(self, skill_code: SkillCode) -> SkillDefinition:
        return self.code_mapping[skill_code]

    def get_skill_index(self) -> str:
        """
        职责：提供给LLM 推理当前任务属于哪个领域的必要信息
        """

        return "\n".join(f"{skill_definition.skill_code}: {skill_definition.description}" for skill_definition in
                         self.skill_definitions)


SKILL_CATALOG = SkillCatalog(
    skill_definitions=[
        SkillDefinition(
            skill_code=SkillCode.PRODUCT_SERVICE,
            description="酒店、景区门票、机票、火车票、接送机等旅行产品的搜索、详情、价格与库存",
            tools=["search_areas", "search_products", "search_hotels", "search_scenic_spots",
                   "get_product_detail", "search_transport"],
            guidance=[
                "用户用自然语言描述需求（如“有没有带泳池的酒店”“故宫门票多少钱”）时，先用 search_products 按关键词搜索产品。",
                "用户明确提到城市并需要按日期查价格与库存时：先 search_areas 拿到 areaId，再用 search_hotels 或 search_scenic_spots。",
                "查酒店必须同时给出 areaId、入住日期和离店日期；用户没有给日期时默认明天入住、后天离店，并在回复中说明采用的日期。",
                "查景区必须同时给出 areaId 和游玩日期；用户没有给日期时默认明天。",
                "用户询问两地之间的航班或火车班次时，先用 search_areas 分别拿到出发城市和到达城市的 areaId，再用 search_transport。",
                "已经拿到产品编号（酒店编号或景区编号）并查询详情、房型、票种、价格或库存时，使用 get_product_detail。",
            ]
        ),
        SkillDefinition(
            skill_code=SkillCode.ORDER_SERVICE,
            description="订单列表、订单详情、订单状态、金额与明细，以及取消订单页面跳转",
            guidance=[
                "用户未提供订单号时，先使用 list_orders 查询订单列表，再让用户选择或直接使用唯一订单。",
                "已知订单号或订单 ID 并查询状态、金额、明细时，使用 get_order。",
                "当用户要求取消订单时，必须先调用 get_order 确认订单，再生成 cancel_order 页面动作；仅查询订单信息时不生成页面动作。",
                "订单号形如 ORD0000000001；订单 ID 是纯数字，两者都可以作为 get_order 的入参。",
            ],
            tools=["list_orders", "get_order"]
        ),
        SkillDefinition(
            skill_code=SkillCode.REFUND_SERVICE,
            description="退款记录、退款进度查询，以及申请退款页面跳转",
            guidance=[
                "用户询问自己的退款申请进度时，使用 list_refund_requests 查询退款记录；已知订单号时按订单过滤。",
                "当用户要求申请退款时，必须先调用 get_order 确认订单与状态，再生成 apply_refund 页面动作；仅查询退款进度时不生成页面动作。",
                "退款申请属于写操作，只能引导用户前往页面办理，不得声称已代用户提交。",
            ],
            tools=["get_order", "list_refund_requests"]
        ),
        SkillDefinition(
            skill_code=SkillCode.MEMBER_SERVICE,
            description="会员等级、积分余额、成长值与积分记录",
            guidance=[
                "用户询问自己的会员等级、积分余额或成长值时，使用 get_member_account。",
                "只回答会员与积分的账户事实，不解释具体套餐价格，套餐与规则问题转 policy_service。",
            ],
            tools=["get_member_account"]
        ),
        SkillDefinition(
            skill_code=SkillCode.POLICY_SERVICE,
            description="平台退改规则、发票规则、入住与入园须知等通用政策说明",
            guidance=[
                "用户询问平台退改签政策、退款规则、发票或帮助说明时，使用 search_knowledge 查询知识库。",
                "知识库内容仅用于解释平台通用规则，不用于判断用户实际的订单状态或退款进度。",
            ],
            tools=["search_knowledge"]
        )
    ]
)
