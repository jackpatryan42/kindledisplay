import os
from datetime import datetime, timedelta, timezone
import zoneinfo
import requests
import recurring_ical_events
from icalendar import Calendar
from PIL import Image, ImageDraw, ImageFont

# --- CONFIGURATION ---
ICS_URL = os.environ["GCAL_ICS_URL"]
LAT = float(os.environ.get("LAT", "37.7652"))       # Default: Alameda, CA
LON = float(os.environ.get("LON", "-122.2416"))
TIMEZONE = os.environ.get("TZ", "America/Los_Angeles")
OUTPUT_FILE = "dashboard.png"

# Landscape canvas (800x600), rotated to 600x800 at the end
W, H = 800, 600
tz = zoneinfo.ZoneInfo(TIMEZONE)
now = datetime.now(tz)

def get_weather():
    host = "api." + "open-meteo.com"
    path = "/v1/forecast"
    url = (
        f"https://{host}{path}?latitude={LAT}&longitude={LON}"
        "&current=temperature_2m,weather_code"
        "&daily=temperature_2m_max,temperature_2m_min"
        "&temperature_unit=fahrenheit&timezone=auto&forecast_days=1"
    )

    data = requests.get(url, timeout=15).json()
    curr = round(data["current"]["temperature_2m"])
    hi = round(data["daily"]["temperature_2m_max"][0])
    lo = round(data["daily"]["temperature_2m_min"][0])
    code = data["current"]["weather_code"]
    conditions = {
        0: "Clear", 1: "Mainly Clear", 2: "Partly Cloudy", 3: "Overcast",
        45: "Fog", 48: "Fog", 51: "Drizzle", 61: "Rain", 63: "Rain",
        71: "Snow", 80: "Showers", 95: "Thunderstorm"
    }
    desc = conditions.get(code, "Cloudy")
    return f"{curr}°F  {desc}", f"H: {hi}°  L: {lo}°"

def get_events():
    raw_ics = requests.get(ICS_URL, timeout=20).text
    cal = Calendar.from_ical(raw_ics)
    start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start + timedelta(days=5)
    events = recurring_ical_events.of(cal).between(start, end)
    parsed = []
    for e in events:
        dtstart = e.get("DTSTART").dt
        summary = str(e.get("SUMMARY", "Busy"))
        if isinstance(dtstart, datetime):
            dt_local = dtstart.astimezone(tz)
            all_day = False
        else:
            dt_local = datetime.combine(dtstart, datetime.min.time(), tzinfo=tz)
            all_day = True
        parsed.append((dt_local, all_day, summary))
    parsed.sort(key=lambda x: x[0])
    return parsed[:9]

def load_font(size, bold=False):
    path = (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    )
    return ImageFont.truetype(path, size)

def render():
    img = Image.new("L", (W, H), 255)  # 8-bit grayscale, white background
    draw = ImageDraw.Draw(img)

    f_huge = load_font(56, bold=True)
    f_title = load_font(28, bold=True)
    f_med = load_font(22, bold=True)
    f_body = load_font(20, bold=False)
    f_small = load_font(16, bold=False)

    # Left Column: Date & Weather (x: 0 -> 270)
    draw.rectangle([0, 0, 270, H], fill=240)
    draw.line([270, 0, 270, H], fill=0, width=3)

    draw.text((24, 28), now.strftime("%A").upper(), font=f_med, fill=80)
    draw.text((24, 58), now.strftime("%b %d"), font=f_huge, fill=0)

    curr_str, hilo_str = get_weather()
    draw.line([24, 150, 246, 150], fill=160, width=2)
    draw.text((24, 170), "WEATHER", font=f_small, fill=90)
    draw.text((24, 198), curr_str, font=f_title, fill=0)
    draw.text((24, 238), hilo_str, font=f_body, fill=50)

    draw.text((24, H - 36), f"Updated {now.strftime('%I:%M %p')}", font=f_small, fill=100)

    # Right Column: Upcoming Events (x: 295 -> 780)
    draw.text((295, 28), "UPCOMING SCHEDULE", font=f_med, fill=0)
    draw.line([295, 62, 775, 62], fill=0, width=2)

    events = get_events()
    y = 80
    if not events:
        draw.text((295, y), "No upcoming events.", font=f_body, fill=80)
    else:
        for dt_local, all_day, summary in events:
            if y > H - 50:
                break
            day_label = "Today" if dt_local.date() == now.date() else dt_local.strftime("%a %m/%d")
            time_label = "All day" if all_day else dt_local.strftime("%I:%M %p").lstrip("0")
            header = f"{day_label} • {time_label}"
            draw.text((295, y), header, font=f_small, fill=80)
            draw.text((295, y + 20), summary[:38], font=f_body, fill=0)
            draw.line([295, y + 48, 775, y + 48], fill=210, width=1)
            y += 56

    # Rotate 90 degrees so 800x600 fits native 600x800 Kindle Basic framebuffer
    final_img = img.rotate(90, expand=True)
    final_img.save(OUTPUT_FILE)

if __name__ == "__main__":
    render()
