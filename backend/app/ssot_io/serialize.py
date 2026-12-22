"""The SSOT as JSON (the /calculate answer, snapshots, exports)."""

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi.encoders import jsonable_encoder

from ..ssot import SSOT


def serialize_value(val: Any) -> Any:
    """Recursively serialize values for JSON output."""
    if isinstance(val, Decimal):
        return float(val)
    elif isinstance(val, date):
        return val.isoformat()
    elif isinstance(val, tuple):
        return list(val)
    elif isinstance(val, dict):
        # Non-string keys (dates) as FastAPI's encoder writes them, so the result is plain JSON
        return {
            (k if isinstance(k, str) else jsonable_encoder(k)): serialize_value(v)
            for k, v in val.items()
        }
    elif isinstance(val, list):
        return [serialize_value(item) for item in val]
    elif hasattr(val, "__dataclass_fields__"):
        return serialize_dataclass(val)
    elif hasattr(val, "value"):  # Enum
        return val.value
    else:
        return val


def serialize_dataclass(obj: Any) -> dict[str, Any]:
    """Serialize a dataclass to a JSON-compatible dict."""
    if obj is None:
        return None
    result = {}
    for field_name in obj.__dataclass_fields__:
        val = getattr(obj, field_name)
        result[field_name] = serialize_value(val)
    return result


# Internal to the calculation: the shifts are built from them, and nothing reads them
# afterwards (results, exports, saved cases). About a quarter of a long case's results.
INTERNAL_SSOT_FIELDS = frozenset({"daily_records"})


def serialize_calculation_result(ssot: SSOT) -> dict[str, Any]:
    """The SSOT as /calculate answers it: everything except the internal fields."""
    return {
        name: serialize_value(getattr(ssot, name))
        for name in ssot.__dataclass_fields__
        if name not in INTERNAL_SSOT_FIELDS
    }
