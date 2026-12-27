import hashlib
import json
import os
import time
from datetime import datetime, timedelta, timezone
import requests
from playwright.sync_api import sync_playwright

STATE_FILE = "state.json"
KST = timezone(timedelta(hours=9))


def load_state() -> dict:
    if not os.path.exists(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_state(state: dict) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)


def build_url(base_url: str) -> str:
    today_kst = datetime.now(KST).strftime("%Y-%m-%d")
    sep = "&" if "?" in base_url else "?"
    return f"{base_url}{sep}startDate={today_kst}"


def inspect_booking_page(url: str) -> dict:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
            ),
            locale="ko-KR",
        )
        page = context.new_page()
        page.goto(url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(4000)

        body_text = page.inner_text("body")

        # 이 문구들이 보이면 '운영 안 함/오류/차단'으로 보고 알람을 막음
        blocked_keywords = [
            "운영하지 않는 예약 페이지",
            "서비스를 준비 중",
            "찾고 있는 주소가 바뀌거나 삭제",
            "주소를 잘못 입력",
            "점검",
            "차단",
            "로그인",
            "비정상",
            "captcha",
            "보안문자",
        ]
        is_blocked = any(k.lower() in body_text.lower() for k in blocked_keywords)

        # 선택 가능한 시간/회차 버튼만 수집
        available_slots = page.evaluate(
            """() => {
                const candidates = Array.from(document.querySelectorAll('button, [role="button"], a'));
                const hits = [];
                for (const el of candidates) {
                    const txt = (el.innerText || '').trim().replace(/\\s+/g, ' ');
                    const disabled = el.disabled || el.getAttribute('aria-disabled') === 'true' || el.className.includes('disabled');
                    const soldout = /마감|매진|불가|완료/.test(txt);
                    const timeLike = /\\d{1,2}:\\d{2}|회차|선택|예약하기/.test(txt);
                    if (!disabled && !soldout && timeLike && txt.length <= 30) {
                        hits.push(txt);
                    }
                }
                return [...new Set(hits)].slice(0, 20);
            }"""
        )

        browser.close()

    no_slot_phrases = ["예약 가능한 시간이 없", "마감되었습니다", "일정 없음"]
    has_no_slot_text = any(phrase in body_text for phrase in no_slot_phrases)

    has_bookable_slot = (not is_blocked) and (not has_no_slot_text) and (len(available_slots) > 0)
    signature = hashlib.sha256(
        json.dumps({"blocked": is_blocked, "slots": available_slots}, ensure_ascii=False).encode()
    ).hexdigest()[:16]

    return {
        "url": url,
        "is_blocked": is_blocked,
        "has_bookable_slot": has_bookable_slot,
        "available_slots": available_slots,
        "signature": signature,
    }


def send_webhook(webhook_url: str, message: str) -> None:
    if not webhook_url:
        print("[WARN] WEBHOOK_URL이 비어 있어 콘솔만 출력합니다.")
        print(message)
        return
    resp = requests.post(webhook_url, json={"content": message}, timeout=15)
    resp.raise_for_status()


def main() -> None:
    webhook_url = os.environ.get("WEBHOOK_URL", "").strip()
    base_url = os.environ.get(
        "TARGET_URL",
        "https://m.booking.naver.com/booking/13/bizes/1359557/items/6566444?lang=ko&theme=place",
    ).strip()
    cooldown_minutes = int(os.environ.get("COOLDOWN_MINUTES", "30"))

    url = build_url(base_url)
    result = inspect_booking_page(url)

    state = load_state()
    now = int(time.time())
    last_sig = state.get("last_signature")
    last_alert_ts = state.get("last_alert_ts", 0)
    cooldown_ok = (now - last_alert_ts) >= cooldown_minutes * 60

    print("CHECK:", json.dumps(result, ensure_ascii=False))

    if result["has_bookable_slot"] and (result["signature"] != last_sig or cooldown_ok):
        slots_preview = ", ".join(result["available_slots"][:8])
        msg = (
            f"🚨 [실제 슬롯 감지] 대추밭백한의원 예약 가능 후보: {slots_preview}\n"
            f"확인: {url}"
        )
        send_webhook(webhook_url, msg)
        state["last_alert_ts"] = now

    state["last_signature"] = result["signature"]
    state["last_checked_at"] = datetime.now(KST).isoformat()
    save_state(state)


if __name__ == "__main__":
    main()
