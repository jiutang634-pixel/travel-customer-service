"""Area lookup APIs."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query

from ..database import fetch_all
from ..utils import offset_limit

router = APIRouter(prefix="/api/v1", tags=["areas"])

LEVEL_DESC = "行政层级：1=省份，2=城市，3=区县。酒店和景点均按城市（level=2）维度归属。"


@router.get("/areas")
def list_areas(
    keyword: Annotated[
        str | None,
        Query(description="区域名称关键字，例如 北京、上海、杭州；会同时匹配名称与全称。"),
    ] = None,
    level: Annotated[int | None, Query(ge=1, le=3, description=LEVEL_DESC)] = None,
    page_no: Annotated[int, Query(alias="pageNo", ge=1, description="页码")] = 1,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=100, description="每页条数")] = 20,
):
    conditions = ["status_code = 'active'"]
    params: list[object] = []

    if keyword:
        conditions.append("(area_name LIKE %s OR area_full_name LIKE %s)")
        like = f"%{keyword.strip()}%"
        params.extend([like, like])
    if level:
        conditions.append("level = %s")
        params.append(level)

    where = " AND ".join(conditions)
    total_row = fetch_all(f"SELECT COUNT(*) AS total FROM areas WHERE {where}", tuple(params))
    total = int(total_row[0]["total"]) if total_row else 0

    offset, limit = offset_limit(page_no, page_size)
    rows = fetch_all(
        f"""
        SELECT id, area_code, area_name, area_full_name, parent_id, level
        FROM areas
        WHERE {where}
        ORDER BY level, id
        LIMIT %s OFFSET %s
        """,
        tuple([*params, limit, offset]),
    )

    return {
        "list": [
            {
                "areaId": row["id"],
                "areaCode": row["area_code"],
                "areaName": row["area_name"],
                "areaFullName": row["area_full_name"],
                "parentId": row["parent_id"],
                "level": row["level"],
            }
            for row in rows
        ],
        "pageNo": page_no,
        "pageSize": page_size,
        "total": total,
    }
