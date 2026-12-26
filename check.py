import datetime
import json
import urllib.error
import urllib.request

BIZ_ID = "1359557"  # 대추밭백한의원
ITEM_ID = "6566444"
NTFY_TOPIC = "daechu-alert-7492"
BOOKING_URL = f"https://m.booking.naver.com/booking/13/bizes/{BIZ_ID}/items/{ITEM_ID}?lang=ko&theme=place"


def send_alert(title, message, priority="default", tags="bell"):
  url = f"https://ntfy.sh/{NTFY_TOPIC}"
  req = urllib.request.Request(
      url,
      data=message.encode("utf-8"),
      headers={
          "Title": title,
          "Priority": priority,
          "Tags": tags,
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
          "Mozilla/5.0 (Linux; Android 13; SM-S908N) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
      ),
      "Accept": "application/json, text/plain, */*",
      "Accept-Language": "ko-KR,ko;q=0.9",
      "Referer": BOOKING_URL,
  }

  req = urllib.request.Request(api_url, headers=headers)
  try:
    with urllib.request.urlopen(req, timeout=15) as res:
      raw_text = res.read().decode("utf-8", errors="replace").strip()
      if not raw_text:
        print("응답이 비어 있습니다. (네이버 API 차단 또는 엔드포인트 변경 가능)")
        return
      data = json.loads(raw_text)
  except urllib.error.HTTPError as e:
    print(f"HTTP 오류: {e.code} {e.reason}")
    return
  except json.JSONDecodeError:
    print("JSON 파싱 실패. 응답 앞부분:", raw_text[:200])
    return
  except Exception as e:
    print(f"요청 오류: {e}")
    return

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
    msg = (
        f"대추밭백한의원 빈자리 발견!\n{', '.join(found[:10])}\n\n바로 예약:"
        f" {BOOKING_URL}"
    )
    send_alert("Naver Seat Alert", msg, priority="high", tags="rotating_light")
  else:
    print("현재 예약 가능한 빈자리가 없습니다.")


if __name__ == "__main__":
  check_vacancy()
