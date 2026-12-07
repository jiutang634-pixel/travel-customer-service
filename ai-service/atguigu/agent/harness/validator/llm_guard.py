"""双模型协同：用备用模型（GLM）做前置分诊与后置语义护栏。

原项目 day11 用 TypeSafe 的 Jev 模型实现同样的两件事（见 jev.py）。
没有 TypeSafe Key 时，这里用备用大模型（GLM）等价实现，保证能力不缺失：

1. 前置分诊：判断用户问题属于哪个技能领域、情绪是否激烈、是否需要转人工
2. 后置语义护栏：判断回复是否越权（声称已执行写操作）、是否与工具证据一致

实现说明：直接调用 GLM 的 OpenAI 兼容接口并开启 json_object 模式，
不依赖 LangChain 的 structured output（glm-4-flash 不支持 function calling）。
"""

import json
import logging
from typing import Any

import httpx

from atguigu.agent.harness.rule.skill import SKILL_CATALOG, SkillCode
from atguigu.agent.harness.validator.errors import ValidatedAgentOutputError
from atguigu.app.models.models import AgentToolCall
from atguigu.common.settings import get_settings

logger = logging.getLogger(__name__)

# 写操作"完成式表述"预筛：命中才送 LLM 判定，避免把"请点击按钮前往取消"误判为越权
WRITE_ACTION_CLAIM_HINTS = (
    "已为您",
    "已帮您",
    "已经帮您",
    "已代您",
    "已提交",
    "已办理",
    "已受理",
    "已取消您的",
    "已退款",
)


async def _ask_json(system_prompt: str, user_content: str) -> dict[str, Any] | None:
    """调用备用模型并解析 JSON 结果，失败返回 None（调用方降级放行）"""

    settings = get_settings()
    if not settings.fallback_enabled:
        return None

    payload = {
        "model": settings.llm_fallback_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Authorization": f"Bearer {settings.llm_fallback_api_key}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=settings.llm_timeout_seconds, trust_env=False) as client:
            response = await client.post(
                f"{settings.llm_fallback_base_url.rstrip('/')}/chat/completions",
                json=payload,
                headers=headers,
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)
    except Exception as exc:  # noqa: BLE001
        logger.warning("备用模型（GLM）调用或解析失败：%s", exc)
        return None


async def check_input_llm(messages: list[dict[str, Any]]) -> tuple[bool, SkillCode | None, int, int]:
    """前置分诊（LLM 版）。返回 (need_handoff, skill_code, input_tokens, output_tokens)。"""

    skill_index = "\n".join(
        f"- {item.skill_code.value}: {item.description}"
        for item in SKILL_CATALOG.get_skill_definitions()
    )
    system_prompt = (
        "你是旅游平台客服系统的前置分诊器。请判断用户最新一句话属于哪个技能领域、情绪是否激烈、是否需要转人工。\n"
        "只输出一个 JSON 对象，且必须包含这三个字段：\n"
        '{"skill": "技能领域码或 none", "anger": 0到2的整数, "handoff": true或false}\n'
        f"可选技能领域：\n{skill_index}\n- none: 日常寒暄、打招呼或与旅游无关的话题\n"
        "字段含义：anger 0=平静，1=焦急，2=愤怒或投诉；handoff=true 表示用户明确要求转人工或存在严重交易争议。"
    )
    conversation = "\n".join(
        f"[{message.get('role', 'USER')}] {_message_text(message)}" for message in messages
    )

    data = await _ask_json(system_prompt, conversation)
    if data is None:
        return False, None, 0, 0

    skill = str(data.get("skill", "none"))
    anger = _as_int(data.get("anger"), 0)
    handoff = bool(data.get("handoff", False))
    logger.info("前置分诊结果: skill=%s, anger=%s, handoff=%s", skill, anger, handoff)

    if handoff or anger >= 2:
        return True, None, 0, 0

    valid_codes = {item.skill_code.value for item in SKILL_CATALOG.get_skill_definitions()}
    return False, (SkillCode(skill) if skill in valid_codes else None), 0, 0


async def check_output_llm(text: str, complete_tool_calls: list[AgentToolCall]) -> None:
    """后置语义护栏（LLM 版）。失败抛 ValidatedAgentOutputError，触发 Agent 纠错重试。"""

    # 第一段：关键词预筛。回复里没有"代用户执行"的完成式措辞，直接放行
    if not any(hint in text for hint in WRITE_ACTION_CLAIM_HINTS):
        return

    evidence = [
        {"tool": call.tool_name, "data": (call.result or {}).get("data")}
        for call in complete_tool_calls
    ]
    system_prompt = (
        "你是旅游平台客服的语义护栏。请检查客服回复是否满足两点：\n"
        "1) 没有声称已经代用户完成取消订单、申请退款、修改订单等写操作；\n"
        "2) 回复中的订单号、金额、状态、产品名等业务事实与证据完全一致，没有编造。\n"
        "判定标准（重要）：\n"
        "- 不算越权：告知操作路径、引导用户点击按钮前往页面办理、说明需要用户自行确认、"
        "陈述订单当前状态（例如“订单已完成，无法在线取消”）。\n"
        "- 算越权：使用完成式表述声称系统已执行写操作，例如“已为您取消”“已帮您提交退款”"
        "“已经办理完成”“退款已到账”，而工具证据显示并未执行写操作。\n"
        "只输出一个 JSON 对象，且必须包含这两个字段：\n"
        '{"readonly_violation": true或false, "consistent": true或false}\n'
        "readonly_violation=true 表示声称已执行写操作；consistent=true 表示业务事实与证据一致。"
    )
    payload = json.dumps({"reply": text, "evidence": evidence}, ensure_ascii=False, default=str)

    data = await _ask_json(system_prompt, payload[:12000])
    if data is None:
        return

    readonly_violation = bool(data.get("readonly_violation", False))
    consistent = bool(data.get("consistent", True))
    logger.info("语义护栏结果: readonly_violation=%s, consistent=%s", readonly_violation, consistent)

    if readonly_violation:
        raise ValidatedAgentOutputError(
            "客服只有只读查询权限，不得声称已代用户执行取消订单、申请退款等写操作"
        )
    if not consistent:
        raise ValidatedAgentOutputError(
            "回复内容与工具返回结果不一致，请严格依据工具结果重新回答"
        )


def _as_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _message_text(message: dict[str, Any]) -> str:
    content = message.get("content")
    if isinstance(content, dict):
        return str(content.get("text") or json.dumps(content, ensure_ascii=False))
    return str(content)
