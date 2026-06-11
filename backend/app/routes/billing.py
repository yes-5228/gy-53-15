from flask import Blueprint, request

from ..database import get_connection
from ..services.billing import get_billing_rules

billing_bp = Blueprint("billing", __name__)


@billing_bp.get("/rules", strict_slashes=False)
def get_rules():
    return get_billing_rules()


@billing_bp.put("/rules", strict_slashes=False)
def update_rules():
    data = request.get_json() or {}
    free_minutes = data.get("free_minutes")
    hourly_rate = data.get("hourly_rate")
    daily_cap = data.get("daily_cap")

    if free_minutes is None or hourly_rate is None or daily_cap is None:
        return {"message": "免费时长、单价和封顶价不能为空"}, 400

    try:
        free_minutes = int(free_minutes)
        hourly_rate = float(hourly_rate)
        daily_cap = float(daily_cap)
    except (TypeError, ValueError):
        return {"message": "计费规则参数格式不正确"}, 400

    if free_minutes < 0 or hourly_rate < 0 or daily_cap < 0:
        return {"message": "计费规则参数不能为负数"}, 400

    with get_connection() as conn:
        conn.execute(
            """
            INSERT INTO billing_rules (id, free_minutes, hourly_rate, daily_cap)
            VALUES (1, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                free_minutes = excluded.free_minutes,
                hourly_rate = excluded.hourly_rate,
                daily_cap = excluded.daily_cap
            """,
            (free_minutes, hourly_rate, daily_cap),
        )

    return get_billing_rules()
