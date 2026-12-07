"""登录鉴权路由：用旅游业务数据服务的真实用户签发客服令牌"""

from typing import Any, Literal

import httpx
from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from atguigu.app.services.auth import encode_access_token
from atguigu.common.settings import get_settings

router = APIRouter(prefix="/api/v1/auth", tags=["登录鉴权"])


class LoginRequest(BaseModel):
    user_id: str = Field(description="业务数据服务中的用户 ID（用户端），或客服/管理员账号 ID")
    role: Literal["user", "staff", "admin"] = Field(default="user", description="登录角色")


class LoginResponse(BaseModel):
    access_token: str
    user_id: str
    role: str
    nickname: str | None = None


async def _fetch_business_user(user_id: str) -> dict[str, Any]:
    """调用旅游业务服务 /me 校验用户真实存在"""
    url = f"{get_settings().business_service_url}/me"
    try:
        async with httpx.AsyncClient(timeout=8.0, trust_env=False) as client:
            response = await client.get(url, headers={"X-User-Id": user_id})
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"业务数据服务不可用：{exc}",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="用户不存在或状态不可用"
        )
    return response.json()


@router.post("/login", description="登录并获取客服令牌；用户端会校验业务用户是否真实存在")
async def login(payload: LoginRequest) -> LoginResponse:
    nickname: str | None = None

    # 1. 用户端：必须对应业务库中真实存在的用户
    if payload.role == "user":
        user = await _fetch_business_user(payload.user_id)
        nickname = user.get("nickname")
    # 2. 客服/管理端：演示环境直接签发对应角色（生产环境应接内部账号体系）
    else:
        nickname = "客服" if payload.role == "staff" else "管理员"

    access_token = encode_access_token(payload.user_id, role=payload.role)
    return LoginResponse(
        access_token=access_token,
        user_id=payload.user_id,
        role=payload.role,
        nickname=nickname,
    )
