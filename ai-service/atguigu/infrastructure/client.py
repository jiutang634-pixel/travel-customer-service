from typing import Any

import httpx

from atguigu.common.settings import get_settings


class BusinessClient:
    """旅游业务数据服务客户端。

    职责：
    1. 以 X-User-Id 身份调用业务接口（旅游业务服务不使用 JWT）
    2. 作为防腐层，把业务服务的裸数据统一成 ToolResult 结构 {success, code, message, data}
    """

    def __init__(self, user_id: str):
        self.user_id = user_id
        self.settings = get_settings()

    async def get_json(
            self,
            resource_path: str,
            query_params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """发送只读请求并统一成 ToolResult 结构"""

        # 1. 构建请求接口地址
        request_url = f"{self.settings.business_base_url}{resource_path}"

        # 2. 构建请求头：旅游业务服务用 X-User-Id 识别当前用户
        request_headers = {"X-User-Id": str(self.user_id)}

        # 3. 发送请求
        async with httpx.AsyncClient(
                timeout=self.settings.business_timeout_seconds,
                trust_env=False
        ) as http_client:
            response = await http_client.get(
                request_url,
                headers=request_headers,
                params=query_params
            )

        # 4. 统一响应结构
        return self._adapt_response(response)

    @staticmethod
    def _adapt_response(response: httpx.Response) -> dict[str, Any]:
        """把业务服务的响应包装成 ToolResult 结构"""

        try:
            payload: Any = response.json()
        except ValueError:
            payload = None

        if response.status_code < 400:
            return {
                "success": True,
                "code": "ok",
                "message": "查询成功",
                "data": payload,
            }

        detail = payload.get("detail") if isinstance(payload, dict) else None
        return {
            "success": False,
            "code": f"BUSINESS_{response.status_code}",
            "message": detail or f"业务服务返回异常状态 {response.status_code}",
            "data": None,
        }
