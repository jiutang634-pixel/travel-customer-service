
from redis.asyncio.client import Redis

from atguigu.common.settings import get_settings

# 定义Redis客户端（地址来自配置，不再硬编码）
redis_client = Redis.from_url(url=get_settings().redis_url, decode_responses=True)
