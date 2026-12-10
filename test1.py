
import os
import requests
import re
from bs4 import BeautifulSoup
from datetime import datetime
from zoneinfo import ZoneInfo

# ===== Telegram 設定 =====
TOKEN = os.getenv("BOT_TOKEN") or "請輸入你的Token"
CHAT_ID = os.getenv("CHAT_ID") or "請輸入你的Chat ID"

# ===== 地區設定 =====
LOCATION = "新北市鶯歌區"
LATITUDE = 24.955
LONGITUDE = 121.350
RAIN_LIMIT = 60

now = datetime.now(ZoneInfo("Asia/Taipei"))
today = now.strftime("%Y-%m-%d")

DGPA_URL = "https://www.dgpa.gov.tw/typh/daily/nds.html"

# ===== 查詢天氣 =====
def get_weather():

    url = "https://api.open-meteo.com/v1/forecast"

    params = {
        "latitude": LATITUDE,
        "longitude": LONGITUDE,
        "daily": (
            "precipitation_probability_max,"
            "temperature_2m_max,"
            "temperature_2m_min"
        ),
        "timezone": "Asia/Taipei",
        "forecast_days": 1
    }

    response = requests.get(
        url, params=params, timeout=20
    )
    response.raise_for_status()

    data = response.json()["daily"]

    if data["time"][0] != today:
        raise ValueError("天氣資料日期不符")

    rain = data["precipitation_probability_max"][0]
    high = data["temperature_2m_max"][0]
    low = data["temperature_2m_min"][0]

    if rain is None or not 0 <= rain <= 100:
        raise ValueError("降雨資料異常")

    message = (
        "【今日天氣】\n"
        f"🌡️ 最高溫：{high}°C\n"
        f"🌡️ 最低溫：{low}°C\n"
        f"💧 最高降雨機率：{rain}%\n"
    )

    if rain > RAIN_LIMIT:
        message += "☔ 出門請記得攜帶雨傘！\n"
    else:
        message += "降雨機率未超過60%。\n"

    return message


# ===== 查詢停班停課 =====
def get_school_status():

    response = requests.get(
        DGPA_URL,
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=20
    )

    response.raise_for_status()
    response.encoding = "utf-8"

    soup = BeautifulSoup(
        response.text, "html.parser"
    )

    page_text = soup.get_text(" ", strip=True)

    roc_year = now.year - 1911

    pattern = (
        rf"{roc_year}\s*年\s*"
        rf"0?{now.month}\s*月\s*"
        rf"0?{now.day}\s*日"
    )

    if not re.search(pattern, page_text):
        raise ValueError("無法確認公告日期")

    messages = []

    for row in soup.find_all("tr"):

        cells = row.find_all("td")

        if len(cells) >= 2:

            city = cells[0].get_text(strip=True)

            if city == "新北市":

                status = " ".join(
                    cell.get_text(" ", strip=True)
                    for cell in cells[1:]
                )

                if status:
                    messages.append(status)

    if messages:
        return (
            "新北市官方公告：\n"
            + "\n".join(messages)
            + "\n請確認是否適用鶯歌區。"
        )

    if "無停班停課訊息" in page_text:
        return "目前官方網站無停班停課訊息。"

    return "未找到新北市公告，請至官網確認。"


# ===== Telegram 傳送 =====
def send_telegram(message):

    url = (
        f"https://api.telegram.org/"
        f"bot{TOKEN}/sendMessage"
    )

    response = requests.post(
        url,
        data={
            "chat_id": CHAT_ID,
            "text": message
        },
        timeout=20
    )

    result = response.json()

    if result.get("ok"):
        print("Telegram 傳送成功！")
    else:
        print("Telegram 傳送失敗：")
        print(result.get("description"))
        raise SystemExit(1)


# ===== 主程式 =====
def main():

    if TOKEN == "請輸入你的Token":
        raise SystemExit("尚未設定 BOT_TOKEN")

    if CHAT_ID == "請輸入你的Chat ID":
        raise SystemExit("尚未設定 CHAT_ID")

    failed = False

    message = (
        "🌤️ 每日天氣與停班停課通知\n"
        "━━━━━━━━━━━━━━\n"
        f"📅 日期：{today}\n"
        f"📍 地區：{LOCATION}\n"
        f"🕖 時間：{now.strftime('%H:%M')}\n\n"
    )

    try:
        message += get_weather()

    except Exception as e:
        print("天氣查詢失敗：", type(e).__name__)
        message += "⚠️ 無法取得天氣資料。\n"
        failed = True

    message += "\n【停班停課資訊】\n"

    try:
        message += get_school_status()

    except Exception as e:
        print("公告查詢失敗：", type(e).__name__)
        message += "⚠️ 無法確認公告，請查詢官網。"
        failed = True

    message += (
        "\n\n━━━━━━━━━━━━━━\n"
        "資料來源：Open-Meteo\n"
        "行政院人事行政總處\n"
        f"{DGPA_URL}\n\n"
        "祝您今日平安順心！"
    )

    print(message)
    send_telegram(message)

    if failed:
        raise SystemExit("部分資料查詢失敗")


if __name__ == "__main__":
    main()
