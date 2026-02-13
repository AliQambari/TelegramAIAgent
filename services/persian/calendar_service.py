from datetime import datetime, timedelta
import jdatetime

# Iranian holidays (Jalali calendar)
IRANIAN_HOLIDAYS = {
    "1404/01/01": "عید نوروز",
    "1404/01/02": "عید نوروز",
    "1404/01/03": "عید نوروز",
    "1404/01/04": "عید نوروز",
    "1404/01/12": "روز جمهوری اسلامی",
    "1404/01/13": "سیزده به در",
    "1404/02/02": "ولادت امام علی",
    "1404/03/14": "رحلت امام خمینی",
    "1404/03/15": "قیام ۱۵ خرداد",
    "1404/10/01": "عید فطر",
    "1404/10/02": "تعطیل عید فطر",
    "1404/12/07": "عید قربان",
    "1404/12/15": "عید غدیر خم",
}

async def get_persian_date():
    """Get current Persian (Jalali) date"""
    try:
        now = jdatetime.datetime.now()
        persian_date = now.strftime("%Y/%m/%d")
        weekday = now.strftime("%A")
        return f"امروز: {persian_date} - {weekday}"
    except Exception as e:
        return f"Error: {str(e)}"

async def get_next_holiday():
    """Get next Iranian holiday"""
    try:
        today = jdatetime.date.today()
        upcoming = []
        
        for date_str, holiday_name in IRANIAN_HOLIDAYS.items():
            year, month, day = map(int, date_str.split('/'))
            holiday_date = jdatetime.date(year, month, day)
            
            if holiday_date >= today:
                days_until = (holiday_date - today).days
                upcoming.append((holiday_date, holiday_name, days_until))
        
        if not upcoming:
            return "No upcoming holidays found"
        
        upcoming.sort(key=lambda x: x[2])
        next_holiday = upcoming[0]
        
        persian_date = next_holiday[0].strftime("%Y/%m/%d")
        weekday = next_holiday[0].strftime("%A")
        
        return f"{next_holiday[1]}\n{persian_date} ({weekday})\n{next_holiday[2]} روز دیگر"
    except Exception as e:
        return f"Error: {str(e)}"

async def get_all_upcoming_holidays(limit=5):
    """Get list of upcoming holidays"""
    try:
        today = jdatetime.date.today()
        upcoming = []
        
        for date_str, holiday_name in IRANIAN_HOLIDAYS.items():
            year, month, day = map(int, date_str.split('/'))
            holiday_date = jdatetime.date(year, month, day)
            
            if holiday_date >= today:
                days_until = (holiday_date - today).days
                upcoming.append((holiday_date, holiday_name, days_until))
        
        if not upcoming:
            return "No upcoming holidays"
        
        upcoming.sort(key=lambda x: x[2])
        result = "تعطیلات پیش رو:\n"
        
        for holiday_date, holiday_name, days_until in upcoming[:limit]:
            persian_date = holiday_date.strftime("%Y/%m/%d")
            result += f"\n{holiday_name} - {persian_date} ({days_until} روز)\n"
        
        return result
    except Exception as e:
        return f"Error: {str(e)}"
