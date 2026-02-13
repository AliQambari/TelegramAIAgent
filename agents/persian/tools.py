"""Persian calendar tools."""

from services.persian.calendar_service import get_all_upcoming_holidays, get_next_holiday, get_persian_date

TOOL_FUNCTIONS = {
    "get_persian_date": get_persian_date,
    "get_next_holiday": get_next_holiday,
    "get_all_upcoming_holidays": get_all_upcoming_holidays,
}

__all__ = [
    "get_persian_date",
    "get_next_holiday",
    "get_all_upcoming_holidays",
    "TOOL_FUNCTIONS",
]
