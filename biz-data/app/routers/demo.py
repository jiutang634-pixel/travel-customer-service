"""Demo accounts API（供前端选择体验账号，对应原电商服务的 /demo/users）。"""

from __future__ import annotations

from fastapi import APIRouter

from ..database import fetch_all

router = APIRouter(prefix="/api/v1", tags=["demo"])

MEMBERSHIP_LABEL = {
    "normal": "普通会员",
    "silver": "白银会员",
    "gold": "黄金会员",
    "platinum": "铂金会员",
}


@router.get("/demo/users")
def demo_users(limit: int = 8):
    rows = fetch_all(
        """
        SELECT u.id, u.nickname, m.member_level_code
        FROM users u
        LEFT JOIN member_accounts m ON m.user_id = u.id
        ORDER BY u.id
        LIMIT %s
        """,
        (limit,),
    )
    return [
        {
            "id": str(row["id"]),
            "name": row["nickname"],
            "membership": MEMBERSHIP_LABEL.get(str(row["member_level_code"] or ""), "普通会员"),
        }
        for row in rows
    ]
