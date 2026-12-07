"""Operations summary API（对应原电商服务的 /admin/summary）。"""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter

from ..database import fetch_one

router = APIRouter(prefix="/api/v1", tags=["ops"])


def _count(sql: str) -> int:
    row = fetch_one(sql)
    return int(row["total"]) if row else 0


@router.get("/admin/summary")
def admin_summary():
    return {
        "products": _count("SELECT COUNT(*) AS total FROM hotels") + _count(
            "SELECT COUNT(*) AS total FROM scenic_spots"
        ),
        "orders": _count("SELECT COUNT(*) AS total FROM orders"),
        "after_sales": _count("SELECT COUNT(*) AS total FROM refund_requests"),
        "generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
    }
