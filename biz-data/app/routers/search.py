"""Unified product search APIs（对应原电商服务的 /products?query= 关键词搜索能力）。"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Query

from ..database import fetch_all

router = APIRouter(prefix="/api/v1", tags=["search"])

PRODUCT_TYPE_DESC = "产品类型：hotel=酒店，scenic=景区；不传则两类都查。"

# 用户常用中文设施说法 -> 数据库里的设施代码，用于让"泳池"也能命中 facility_payload
FACILITY_ALIAS: dict[str, str] = {
    "游泳池": "pool",
    "泳池": "pool",
    "游泳": "pool",
    "停车": "parking",
    "网络": "wifi",
    "无线": "wifi",
    "上网": "wifi",
    "早餐": "breakfast",
    "早点": "breakfast",
    "健身": "gym",
    "酒吧": "bar",
    "庭院": "courtyard",
    "茶室": "tea_room",
}


def _facility_code(keyword: str | None) -> str | None:
    if not keyword:
        return None
    for alias, code in FACILITY_ALIAS.items():
        if alias in keyword:
            return code
    return None


@router.get("/products/search")
def search_products(
    keyword: Annotated[
        str | None,
        Query(description="关键词，模糊匹配名称、地址与简介，例如 泳池、故宫、温泉"),
    ] = None,
    product_type: Annotated[
        str | None, Query(alias="productType", description=PRODUCT_TYPE_DESC)
    ] = None,
    area_id: Annotated[
        int | None, Query(alias="areaId", description="可选的地区 ID 过滤（城市或区县）")
    ] = None,
    page_size: Annotated[
        int, Query(alias="pageSize", ge=1, le=50, description="返回条数上限")
    ] = 20,
):
    if product_type is not None and product_type not in {"hotel", "scenic"}:
        raise ValueError("productType 只能是 hotel 或 scenic")

    conditions: list[str] = []
    params: list[Any] = []

    like = f"%{keyword.strip()}%" if keyword and keyword.strip() else None
    facility_code = _facility_code(keyword)

    if product_type in (None, "hotel"):
        parts = ["h.status_code = 'active'"]
        if like:
            parts.append(
                "(h.hotel_name LIKE %s OR h.address LIKE %s OR COALESCE(h.summary, '') LIKE %s "
                "OR h.facility_payload LIKE %s)"
            )
            params.extend([like, like, like, f"%{facility_code}%" if facility_code else like])
        if area_id:
            parts.append("h.area_id = %s")
            params.append(area_id)
        conditions.append(
            "SELECT 'hotel' AS product_type, h.id AS product_id, h.hotel_name AS name, "
            "h.summary, h.area_id, h.star_rating_code AS tag, a.area_full_name AS area_full_name "
            "FROM hotels h LEFT JOIN areas a ON a.id = h.area_id "
            f"WHERE {' AND '.join(parts)}"
        )

    if product_type in (None, "scenic"):
        parts = ["s.status_code = 'active'"]
        if like:
            parts.append("(s.scenic_name LIKE %s OR s.address LIKE %s OR COALESCE(s.summary, '') LIKE %s)")
            params.extend([like, like, like])
        if area_id:
            parts.append("s.area_id = %s")
            params.append(area_id)
        conditions.append(
            "SELECT 'scenic' AS product_type, s.id AS product_id, s.scenic_name AS name, "
            "s.summary, s.area_id, s.rating_code AS tag, a.area_full_name AS area_full_name "
            "FROM scenic_spots s LEFT JOIN areas a ON a.id = s.area_id "
            f"WHERE {' AND '.join(parts)}"
        )

    sql = " UNION ALL ".join(conditions) + " ORDER BY product_type, product_id LIMIT %s"
    rows = fetch_all(sql, tuple([*params, page_size]))

    return {
        "list": [
            {
                "productType": row["product_type"],
                "productId": row["product_id"],
                "name": row["name"],
                "summary": row["summary"],
                "areaId": row["area_id"],
                "areaFullName": row["area_full_name"],
                "tag": row["tag"],
            }
            for row in rows
        ],
        "total": len(rows),
        "keyword": keyword,
    }
