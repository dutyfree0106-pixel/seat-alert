import datetime
import json
import urllib.request

BIZ_ID = "1359557"  # 대추밭백한의원
ITEM_ID = "6566444"
NTFY_TOPIC = "daechu-alert-7492"
BOOKING_URL = f"https://m.booking.naver.com/booking/13/bizes/{BIZ_ID}/items/{ITEM_ID}?lang=ko&theme=place"


def send_alert(found_slots):
  url = f"https://ntfy.sh/{NTFY_TOPIC}"
  msg = (
      f"대추밭백한의원 빈자리 발견!\n{', '.join(found_slots[:10])}\n\n바로 예약:"
      f" {BOOKING_URL}"
  )
  req = urllib.request.Request(
      url,
      data=msg.encode("utf-8"),
      headers={
          "Title": "Naver Seat Alert",
          "Priority": "high",
          "Tags": "rotating_light",
          "Click": BOOKING_URL,
      },
      method="POST",
  )
  urllib.request.urlopen(req, timeout=10)


def check_vacancy():
  today = datetime.date.today()
  end_day = today + datetime.timedelta(days=45)
  start_str = today.strftime("%Y-%m-%dT00:00:00")
  end_str = end_day.strftime("%Y-%m-%dT23:59:59")

  api_url = (
      f"https://m.booking.naver.com/api/v1/businesses/{BIZ_ID}/biz-items/{ITEM_ID}/hourly-schedules"
      f"?startDateTime={start_str}&endDateTime={end_str}"
  )
  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Linux; Android 13; SM-S908N) AppleWebKit/537.36"
      ),
      "Referer": BOOKING_URL,
  }

  req = urllib.request.Request(api_url, headers=headers)
  with urllib.request.urlopen(req, timeout=15) as res:
    data = json.loads(res.read().decode("utf-8"))

  found = []
  if isinstance(data, dict):
    for date_key, slots in data.items():
      if isinstance(slots, list):
        for s in slots:
          if s.get("isSaleDay", False) and (
              s.get("remainingCount", 0) > 0 or not s.get("isSoldOut", True)
          ):
            found.append(f"{date_key} {s.get('startTime', '')}")
  elif isinstance(data, list):
    for s in data:
      if (
          s.get("stock", 0) > 0
          or s.get("remainingCount", 0) > 0
          or (s.get("isBusinessDay") and s.get("bookingCount", 0) < s.get("stock", 0))
      ):
        found.append(str(s.get("date", s.get("startDateTime", ""))))

  if found:
    print("빈자리 발견:", found)
    send_alert(found)
  else:
    print("현재 예약 가능한 빈자리가 없습니다.")


if __name__ == "__main__":
  check_vacancy()
