import hashlib
import json
import os
import time
from datetime import datetime, timedelta, timezone
import requests
from playwright.sync_api import sync_playwright

STATE_FILE = "state.json"
KST = timezone(timedelta(hours=9))

TARGET_NAME = "대추밭백한의원"
DEFAULT_URL = (
    "https://m.booking.naver.com/booking/13/bizes/1359557/items/6566444"
    "?lang=ko&theme=place"
)

# 이 문구가 보이면 '미운영/오류/차단'으로 간주하고 절대 알람을 보내지 않음
BLOCKED_KEYWORDS = [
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
    "my플레이스 홈",
    "고객 센터",
]

# 마감/빈자리 없음 문구
NO_SLOT_PHRASES = [
    "예약 가능한 시간이 없",
    "마감되었습니다",
    "일정 없음",
    "잔여석 없음",
]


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
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604
