import datetime
import urllib.error
import urllib.request

BIZ_ID = "1359557"  # 대추밭백한의원
ITEM_ID = "6566444"
NTFY_TOPIC = "daechu-alert-7492"


def get_booking_url():
  today = datetime.date.today().strftime("%Y-%m-%d")
  return (
      f"https://m.booking.naver.com/booking/13/bizes/{BIZ_ID}/items/{ITEM_ID}"
      f"?lang=ko&startDate={today}&theme=place"
  )


def send_alert(title, message, url, priority="high", tags="rotating_light"):
  req = urllib.request.Request(
      f"https://ntfy.sh/{NTFY_TOPIC}",
      data=message.encode("utf-8"),
      headers={
          "Title": title,
          "Priority": priority,
          "Tags": tags,
          "Click": url,
      },
      method="POST",
  )
  urllib.request.urlopen(req, timeout=10)


def check_vacancy():
  url = get_booking_url()
  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Linux; Android 13; SM-S908N) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36"
      ),
      "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
      "Accept-Language": "ko-KR,ko;q=0.9",
  }

  req = urllib.request.Request(url, headers=headers)
  try:
    with urllib.request.urlopen(req, timeout=15) as res:
      status = res.status
      final_url = res.geturl()
      html = res.read().decode("utf-8", errors="replace")
  except urllib.error.HTTPError as e:
    print(f"[닫힘/오류] HTTP {e.code} {e.reason}")
    return
  except Exception as e:
    print(f"[닫힘/오류] 요청 실패: {e}")
    return

  closed_markers = [
      "예약이 마감",
      "예약할 수 없는",
      "이용할 수 없는",
      "종료된 상품",
      "존재하지 않는",
      "점검 중",
  ]
  is_closed_text = any(m in html for m in closed_markers)
  looks_active = (
      status == 200
      and len(html) > 3000
      and ("booking" in final_url)
      and not is_closed_text
  )

  if looks_active:
    print(f"[열림 감지] status={status}, len={len(html)}, url={final_url}")
    send_alert(
        "Naver Seat Alert",
        f"대추밭백한의원 예약 페이지 활성 감지!\n바로 확인: {url}",
        url,
    )
  else:
    print(f"[닫힘] status={status}, len={len(html)}, final_url={final_url}")


if __name__ == "__main__":
  check_vacancy()
