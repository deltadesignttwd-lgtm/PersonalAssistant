import json
import os
import re
import time
import requests
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

TG_BOT_TOKEN = os.environ.get("TG_BOT_TOKEN")
TG_CHAT_ID = os.environ.get("TG_CHAT_ID")

# 這兩個是私人地址資訊（門牌/郵遞區號），放在 repository secret 而不是寫死在
# 程式碼裡——這個 repo 是 public 的，寫死在原始碼會直接公開曝光。
BIN_POSTCODE = os.environ.get("BIN_POSTCODE", "")
BIN_ADDRESS_MATCH = os.environ.get("BIN_ADDRESS_MATCH", "")

LOCAL_TZ = ZoneInfo("Europe/London")

# Lewisham 經緯度 (51.4615, -0.0102)
LAT = 51.4615
LON = -0.0102

# Hang Seng Bank 的 TT 匯率頁面本身沒有把數字寫進靜態 HTML；頁面的
# clientlib-rates/ttTable.js 揭露了背後實際呼叫的公開 JSON API，直接呼叫即可，
# 不需要瀏覽器渲染。
HANGSENG_TT_RATES_PAGE_URL = "https://www.hangseng.com/en-hk/rates/foreign-currency-tt-exchange-rates/"
HANGSENG_TT_RATES_API_URL = "https://rbwm-api.hsbc.com.hk/pws-hk-hase-rates-papi-prod-proxy/v1/fxtt-exchange-rates"

# 只有在 Bank Buy 匯率達到這個門檻時，才在每日晨報中顯示這個區塊
GBP_HKD_BUY_RATE_THRESHOLD = 10.5

# Citymapper 路線資訊 (平日通勤: Home → Bank [DLR] → Old Street [Northern line]
# → Frank Reynolds Architects, Shepherdess Walk)。解碼確認為完整路線。
# 原本還有另一條經 Canary Wharf [DLR] → Liverpool Street [Elizabeth line] 的路線，
# 使用者已決定改用這條經 Bank/Old Street 的路線作為唯一常用路線，故移除前者。
CITYMAPPER_OFFICE_URL = "https://citymapper.com/trip/signature?signature=eJyNlNtu4jAQhl8l8u2S4kMSHO52VVZdLaKr0oqLqorceIAswWYds22FePfaCaQEtIc7PDP%2B558PT3YoFwYNA0JTznsBklsjbKGVCzFOIhcBJd1hh4SUBqrK%2FUbTJWyWYKQ7BjNRrnrBWCupVS94%2BI7clVxrI%2BvKmFzFTpkNeiG%2BwinFnPsCJdbg01%2BNUKvgDt6ULmUVfDb5srCQ2wrtXdVPkxVKwqurHLhjCQuv%2BbhDsqisULmXIITGXdspo951fmgfJREndXdCB753oTJ3%2B1CMcD%2FFPrrWsnb04sbx56q9Hw%2FS%2BjqOSOQzVmfwWlifHsNLUS3FOhsxzGLuTe9OrZCE45Yg%2BuJm9QJLEPJFvLlQxPBJa%2BtgVE7YhYzeWsiKmuEjuh7foSfvyQrT6VsbtXqT5XqrbN3wGDne%2FVEKO9dmnbVevZqrahPeVnad3aOnxv4HW9wF28xy5BIT5kB7MJyn9BIs6fO%2Fgz0TOGdHoxN0t6WcWgNgu%2Fxowv6H30Qb656r6kI8%2Fh0dgOyP%2FGpMk0xOOvBaY3VqdskwYWfPM8G8g9Fvx2E5SOK150av2xf2oT9il4xpn%2FwLMk0axIOUob2ff2OKHLINNPYY8ZQNLA6K21VY1qt8pFioRWbg1xYq65j4koQM8ucc0%2FA5wjKMaCLCFCQJY8ZBcgBM8BydgN51Pwd%2Bn8hhoxjn8ennYDoiLIhvHurtt0UTpJgmIeYhTe4pHbJ4SMgnTIYY9ye3s2%2FTGy%2FwG0zVTBDv3wGqG18e"

# Citymapper 路線資訊 (平日下班: Frank Reynolds Architects, Shepherdess Walk → walk to
# Old Street → Old Street [Northern line] → Bank → Bank [DLR] → Lewisham → home)。
# 解碼確認為 CITYMAPPER_OFFICE_URL 的反方向，使用同樣兩條 TfL line（Northern/DLR）。
CITYMAPPER_HOME_FROM_OFFICE_URL = "https://citymapper.com/trip/signature?signature=eJyNlF1v2yAUhv%2BKxe3ihg9%2F4Nx1aqZNi9Kp2dSLqkLMkMSLAxkmS6so%2F32AnQ%2B3Wrs7n3PgfQ%2BPOexByQ0YRQgjSgcREFvDbaWVS%2BEixS4jlXDBHpRaG9G4T5CiqyRLMpoPYngFEc4pAW6h4mvpyxO5q5olX4ODS%2F4yrFJCPrkCcWEtF17iYQ9E1ViuSr8jI6TvnMFgXHZmKc6CE82LYFQp5vZ2awEcIgp9eq1F8N%2FxeuXj5ry%2FoCQoFBhlvmQ1k0%2BV9fXbWsyskdKyMfEd73sIEngiAD5yFXSXkosdf%2FbQKLzwtYarxom6lNFbK1kVcD2AqTZ2KY0Cj74ry03fOPRq9YaVeqtsByokjgLfam7n2qzZudkpEzO%2F8VTy3bXZx%2FYUZ76wTzc0fYaLCMEtXlrg13jR8D26fYGXCFF%2ByfB0N3ocCfwvjjeTuz7C4x%2Fp0UPpP%2FEFRjdMjHvkjj2xoP8SXvImPT8HRTcG7RTMjV6fLtdJekwgSelruniYvU3XGVB0nDNw8MffmKqUbCPb%2FgjyDRm56BS3q7jWSrig41epBTPy91Y21hEJsjQrUyKKeE4xjxOZ05iTMolLkeOfPCeCYAwuOO8BF8LIJgz%2FbCk37jILF0b3rttBNAl2g%2BjHV7%2Bp90yEycu70XP34%2FKZ%2BOR%2B8yq6k89K16KJrk25rKwsbRPeDVu1qzDEWYxgDMl3REYJHiXoA0QjCIfT2%2Fsvs89e8Y80TXv69PAXRWdfxg%3D%3D"

def _parse_iso(ts):
    return datetime.fromisoformat(ts.replace('Z', '+00:00'))


def _get_weather_forecast_open_meteo(max_attempts=3):
    """透過 Open-Meteo API 取得 Lewisham 天氣預報（主要來源），暫時性錯誤（如 503/
    逾時）會重試。重試後仍失敗則直接 raise，交給 get_weather_forecast() 改用備援
    來源，而不是在這裡就回傳 N/A。"""
    url = f"https://api.open-meteo.com/v1/forecast?latitude={LAT}&longitude={LON}&current=temperature_2m&hourly=temperature_2m,precipitation_probability&forecast_days=1&timezone=Europe%2FLondon"
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.get(url, timeout=10)
            res.raise_for_status()
            data = res.json()

            curr_temp = round(data['current']['temperature_2m'])
            hourly_temps = data['hourly']['temperature_2m']
            hourly_rain = data['hourly']['precipitation_probability']

            min_temp = round(min(hourly_temps))
            max_temp = round(max(hourly_temps))
            max_rain_prob = max(hourly_rain)

            if max_rain_prob >= 50:
                rain_summary = f"⚠️ 今天降雨機率高（最高 {max_rain_prob}%）！記得帶傘 🌧️"
            elif max_rain_prob >= 20:
                rain_summary = f"🌦️ 可能有局部短暫雨（最高 {max_rain_prob}% 機率）。"
            else:
                rain_summary = "☀️ 今天預計無明顯降雨。"

            return f"{curr_temp}°C", f"{min_temp}°C ~ {max_temp}°C", rain_summary
        except requests.exceptions.RequestException as e:
            # 網路/HTTP 錯誤（例如 503 或逾時）視為暫時性，重試
            last_error = e
            print(f"Weather API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {e}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
        except Exception as e:
            # 非網路性錯誤（例如回應格式異常）不重試，直接視為失敗
            last_error = e
            break

    raise last_error


# MET Norway（挪威氣象局）的 Locationforecast API 作為 Open-Meteo 的備援來源：全球
# 範圍（含 Lewisham）、免費、不需要 API key，但依官方使用條款必須帶上能辨識來源應用
# 的 User-Agent（不是驗證/擋爬蟲用途，純粹是他們的規範）。這組資料沒有像 Open-Meteo
# 一樣的「降雨機率」百分比欄位（實測 probability_of_precipitation 經常缺漏），因此
# 改用 next_1_hours.details.precipitation_amount（未來 24h 內任一小時的最大降雨量，
# 單位 mm）搭配固定門檻來判斷，標註「備援資料來源」避免跟主要來源的措辭混淆。
METNO_FORECAST_API_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
_METNO_HEADERS = {
    "User-Agent": "PersonalAssistant (github.com/deltadesignttwd-lgtm/PersonalAssistant)",
}


def _get_weather_forecast_metno(max_attempts=3):
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.get(
                METNO_FORECAST_API_URL, params={"lat": LAT, "lon": LON},
                headers=_METNO_HEADERS, timeout=10,
            )
            res.raise_for_status()
            data = res.json()
            break
        except requests.exceptions.RequestException as e:
            last_error = e
            print(f"MET Norway weather API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {e}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
    else:
        raise last_error

    timeseries = data.get("properties", {}).get("timeseries", [])
    if not timeseries:
        raise RuntimeError("MET Norway 回應中沒有 timeseries 資料")

    now = datetime.now(timezone.utc)
    window_end = now + timedelta(hours=24)

    curr_temp = None
    temps = []
    max_precip_mm = 0.0
    for entry in timeseries:
        entry_time = _parse_iso(entry["time"])
        if entry_time > window_end:
            continue
        details = entry.get("data", {}).get("instant", {}).get("details", {})
        if "air_temperature" in details:
            temps.append(details["air_temperature"])
            if curr_temp is None:
                curr_temp = details["air_temperature"]
        next_hour_details = entry.get("data", {}).get("next_1_hours", {}).get("details", {})
        if "precipitation_amount" in next_hour_details:
            max_precip_mm = max(max_precip_mm, next_hour_details["precipitation_amount"])

    if curr_temp is None or not temps:
        raise RuntimeError("MET Norway 回應中找不到溫度資料")

    if max_precip_mm >= 1.0:
        rain_summary = f"⚠️ 今天可能有降雨（備援資料來源，預估單小時最大降雨量 {max_precip_mm:.1f}mm）！記得帶傘 🌧️"
    elif max_precip_mm > 0:
        rain_summary = f"🌦️ 可能有局部短暫雨（備援資料來源，預估單小時最大降雨量 {max_precip_mm:.1f}mm）。"
    else:
        rain_summary = "☀️ 今天預計無明顯降雨（備援資料來源）。"

    return f"{round(curr_temp)}°C", f"{round(min(temps))}°C ~ {round(max(temps))}°C", rain_summary


def get_weather_forecast():
    """取得 Lewisham 天氣預報：主要來源 Open-Meteo，重試 3 次後仍失敗則改用
    MET Norway 作為備援（兩者都免費、不需要 API key）。2026-11-15 跟 2026-11-17
    都遇到 Open-Meteo 連續 3 次、每次 10 秒逾時仍失敗的情況 —— 不是單次偶發的
    網路問題，而是那段時間 Open-Meteo 本身真的連不上/太慢，單靠加重試次數並不會
    解決，所以改成有獨立備援來源。兩個來源都失敗才回傳 N/A/擷取失敗。"""
    try:
        return _get_weather_forecast_open_meteo()
    except Exception as e:
        print(f"Open-Meteo 天氣查詢最終失敗，改用備援來源 MET Norway: {e}")

    try:
        return _get_weather_forecast_metno()
    except Exception as e:
        print(f"MET Norway 備援天氣查詢也失敗: {e}")
        return "N/A", "N/A", "擷取失敗"


def get_gbp_hkd_tt_rate():
    """取得 Hang Seng Bank 官方 GBP/HKD TT（電匯）匯率，失敗時回傳 None"""
    try:
        res = requests.get(HANGSENG_TT_RATES_API_URL, timeout=15)
        res.raise_for_status()
        data = res.json()
        rates = data.get("fxttExchangeRates", [])
        gbp = next((r for r in rates if r.get("ccyDisplayCode") == "GBP"), None)
        if gbp is None:
            raise RuntimeError("API 回應中找不到 GBP 匯率")

        last_update_raw = data.get("lastUpdateTime")
        last_update = _parse_iso(last_update_raw).strftime("%Y-%m-%d %H:%M HKT") if last_update_raw else "N/A"

        return {
            "buy": gbp.get("ttBuyRate"),
            "sell": gbp.get("ttSellRate"),
            "last_update": last_update,
        }
    except Exception as e:
        print(f"Hang Seng GBP/HKD 匯率擷取失敗: {e}")
        return None


def _get_tfl_line_disruptions(line_ids, max_attempts=3):
    """查詢指定 TfL line id 的即時狀態，回傳「非正常服務」狀態的結構化清單（可能為空）。
    每筆為 {"line": 路線名稱, "severity": statusSeverityDescription, "reason": reason 文字}。
    severity 直接用 TfL API 本身的結構化欄位（例如 "Severe Delays"/"Minor Delays"/
    "Part Suspended"），不用字串比對去猜測嚴重程度。
    實測在 2026-11-05 17:30 的下班檢查遇到 TfL API 10 秒逾時（Read timed out），導致
    整個下班路線檢查被判定為失敗並發出錯誤訊息。加上跟 get_hither_green_to_strand_route()
    一樣的重試機制，讓單次逾時不會直接讓檢查失敗。"""
    ids = ",".join(line_ids)
    tfl_url = f"https://api.tfl.gov.uk/Line/{ids}/Status"
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.get(tfl_url, timeout=10)
            res.raise_for_status()
            lines = res.json()
            break
        except requests.exceptions.RequestException as e:
            last_error = e
            print(f"TfL line status API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {e}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
    else:
        raise last_error

    disruptions = []
    for line in lines:
        for status in line.get('lineStatuses', []):
            status_desc = status.get('statusSeverityDescription', '')
            if status_desc.strip().lower() not in ('good service', 'normal service'):
                reason = status.get('reason', 'Minor delays reported.')
                disruptions.append({
                    "line": line.get('name'),
                    "severity": status_desc,
                    "reason": reason,
                })
    return disruptions


# 原本想監控官方的 tfl.gov.uk/status-updates/strikes 頁面，但該頁面被 Cloudflare
# Turnstile 互動式驗證完全擋死——plain requests 直接拿到 403，連真的 headless 瀏覽器
# 都卡在「Verification required」驗證頁面逾時，無法繞過（跟其他頁面遇到的「純 JS
# 運算挑戰」不同，這是真的需要人互動的驗證）。改成直接查 api.tfl.gov.uk（這個
# subdomain 沒有被同一套 WAF 擋），用 /Line/Mode/{modes}/Status（而不是像
# _get_tfl_line_disruptions() 那樣查特定 line id，因為罷工可能影響任何一條線，不只
# office 通勤用到的那幾條），篩選出 reason/disruption 文字裡提到 "strike"/
# "industrial action" 的項目。
# 已知限制（目前無法驗證，誠實記錄）：寫這段程式的當下沒有真的在排的罷工，所以沒辦法
# 實測 TfL 到底會提前幾天把罷工資訊放進這個 API——有可能跟 Road Disruption API
# 一樣只在「已經開始」才會出現，而不是真的提前一天就能看到。只能等下次真的有罷工公告
# 時，看實際跑出來的結果才能確定。
TFL_STRIKE_CHECK_MODES = "tube,dlr,overground,elizabeth-line,tram"
_STRIKE_KEYWORDS = ("strike", "industrial action")


def _get_strike_disruptions(modes=TFL_STRIKE_CHECK_MODES, max_attempts=3):
    """查詢 TfL Line Status API（依 mode，涵蓋 tube/DLR/Overground/Elizabeth line/
    Tram 全部路線），回傳 reason/disruption 文字中提到罷工關鍵字的項目（可能為空）。
    每筆為 {"line", "reason", "validity_periods"}，validity_periods 是 TfL 原始的
    disruption.validityPeriods（可能為空清單——不保證每次都有結構化日期）。"""
    url = f"https://api.tfl.gov.uk/Line/Mode/{modes}/Status?detail=true"
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.get(url, timeout=15)
            res.raise_for_status()
            lines = res.json()
            break
        except requests.exceptions.RequestException as e:
            last_error = e
            print(f"TfL strike check API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {e}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
    else:
        raise last_error

    strikes = []
    for line in lines:
        for status in line.get("lineStatuses", []):
            reason = status.get("reason") or ""
            disruption = status.get("disruption") or {}
            description = disruption.get("description") or ""
            additional_info = disruption.get("additionalInfo") or ""
            combined = f"{reason} {description} {additional_info}".lower()
            if _text_mentions_any(combined, _STRIKE_KEYWORDS):
                strikes.append({
                    "line": line.get("name"),
                    "reason": reason or description or additional_info,
                    "validity_periods": disruption.get("validityPeriods") or [],
                })
    return strikes


def _strike_covers_date(validity_periods, target_date):
    for period in validity_periods:
        from_str = period.get("fromDate")
        to_str = period.get("toDate")
        if not from_str or not to_str:
            continue
        try:
            from_date = _parse_iso(from_str).astimezone(LOCAL_TZ).date()
            to_date = _parse_iso(to_str).astimezone(LOCAL_TZ).date()
        except ValueError:
            continue
        if from_date <= target_date <= to_date:
            return True
    return False


def check_tube_strikes(now_local):
    """檢查明天是否有地鐵/DLR/Overground/Elizabeth line/Tram 的罷工。沒有時回傳
    None（跟其他檢查一樣「沒事就不提」）。查詢失敗時也回傳 None 而不是錯誤訊息——
    這是額外的安全提醒，查不到就等下一次排程再試，不值得為了這個額外發一則「查詢
    失敗」的訊息。"""
    result = _check_tube_strikes_impl(now_local)
    print(f"Strike Check 判斷結果: {result}")
    return result


def _check_tube_strikes_impl(now_local):
    tomorrow = now_local.date() + timedelta(days=1)
    try:
        strikes = _get_strike_disruptions()
    except Exception as e:
        print(f"罷工檢查失敗: {e}")
        return None

    relevant = []
    for s in strikes:
        periods = s["validity_periods"]
        # 沒有結構化日期時保守地視為相關（寧可多提醒一次，也不要漏掉真正的罷工——
        # 這跟其他檢查「查不到就不提」的預設不同，因為這是安全性較高的提醒）。
        if not periods or _strike_covers_date(periods, tomorrow):
            relevant.append(s)

    if not relevant:
        return None
    return "\n\n".join(f"{s['line']}: {s['reason']}" for s in relevant)


# nationalrail.co.uk 的 journey planner 頁面背後呼叫的
# jpservices.nationalrail.co.uk/journey-planner 原本是個一般公開、不需登入的 JSON API，
# 後來被 Cloudflare 的互動式 JS challenge（"Attention Required!" 頁面）擋下——純
# requests.post() 不管帶什麼 header 都無法通過這種驗證（需要真的執行瀏覽器 JS）。
# 改用的第一個替代方案 Realtime Trains 舊版 Pull API（api.rtt.io，HTTP Basic Auth）
# 也走不通：2026-12 底該 API 直接整個關閉了（每個請求都回傳 418 "I'm a Teapot"，
# RTT 官方拿這個玩笑狀態碼當作「這個 API 已停用」的訊號）。RTT 已經整個遷移到新一代
# API（data.rtt.io），用 Bearer token 認證（Authorization: Bearer <token>），
# token 要在 api-portal.rtt.io 申請帳號後取得（跟網站登入帳密是兩回事）。查詢的端點
# 是 /gb-nr/location（GB National Rail 專用），用 code 帶出發站、filterTo 帶目的站，
# timeFrom/timeWindow 限定查詢時間範圍。
RTT_API_SEARCH_URL = "https://data.rtt.io/gb-nr/location"
RTT_API_TOKEN = os.environ.get("RTT_API_TOKEN", "")
NATIONALRAIL_JOURNEY_PLANNER_URL = (
    "https://www.nationalrail.co.uk/journey-planner/?type=single&origin=LEW&destination=CHX"
)

MORNING_TRAIN_ORIGIN_CRS = "LEW"
MORNING_TRAIN_DESTINATION_CRS = "CHX"
MORNING_TRAIN_DEPARTURE_HOUR = 8
MORNING_TRAIN_DEPARTURE_MINUTE = 10

# DLR 有多條分支（Bank/Tower Gateway<->Lewisham、Bank<->Woolwich Arsenal、
# Stratford<->Beckton 等），Elizabeth line 則橫跨 Reading/Heathrow 到 Shenfield/Abbey
# Wood，Northern line 更是全倫敦分支最多的地鐵線（Morden/Edgware/High Barnet/Battersea
# 等多條分支、中央又分 Bank/Charing Cross 兩條路線）。三者都可能出現與本路線完全無關的
# 通知（原理同 Southeastern 的 Bromley South 案例）。
#
# 2026-10-08 的真實案例：Northern line 當天回報 "Severe delays due to an earlier
# signal failure at Stockwell."。Stockwell 在下面的排除清單裡（它在 Morden/Battersea
# 分支上），舊邏輯只因文字提到 "Stockwell" 就把整筆通知忽略掉——但 TfL 的文字完全沒有
# 寫出「範圍限定語句」（例如 "between X and Y" 或 "GOOD SERVICE on the rest of the
# line"，同一天 Elizabeth line 的通知就有這種限定語句可以對照），代表這其實是全線性質
# 的 Severe Delays，確實影響了本路線使用的 Bank 分支，導致 17:30 的下班提醒該發送卻
# 完全沒發送。Stockwell 只是事故（訊號故障）發生的地點，不代表中斷範圍僅限於該處。
#
# 新邏輯（_is_office_route_disruption_relevant()）：只有在文字「明確」寫出範圍限定
# 語句時，才進一步比對下面的排除清單去判斷是否真的不相關；完全沒有限定語句時，不管
# 有沒有提到清單上的地點名稱，一律視為可能相關（寧可多發一次通知，也不要重演這次漏發
# 的狀況）。這個規則對 dlr/elizabeth/northern 三條線、以及任何非 Good Service 的嚴重
# 程度（Minor Delays 一樣適用，不只 Severe Delays）都一致套用。
_IRRELEVANT_OFFICE_ROUTE_KEYWORDS = (
    # DLR 的其他分支，不在 Lewisham -> Canary Wharf 這段
    "woolwich arsenal", "beckton", "stratford international", "london city airport",
    "king george v", "pontoon dock", "cyprus", "gallions reach", "custom house",
    "prince regent", "royal albert", "west silvertown", "star lane", "abbey road",
    # Elizabeth line 西/東端遠離 Canary Wharf<->Liverpool Street 核心段的地點
    "reading", "heathrow", "maidenhead", "slough", "west drayton", "hayes & harlington",
    "southall", "ealing broadway", "shenfield", "romford", "ilford", "chadwell heath",
    "gidea park", "harold wood", "brentwood", "seven kings", "goodmayes", "manor park",
    # Northern line 的其他分支/路線，不在 Lewisham -> Bank -> Old Street（經 DLR + Bank
    # 分支）這段：High Barnet 分支、Edgware 分支、Mill Hill East 支線、Morden 南段、
    # Battersea 延伸、以及本路線不使用的 Charing Cross 中央路段
    "high barnet", "totteridge", "woodside park", "west finchley", "finchley central",
    "east finchley", "highgate", "archway", "tufnell park", "kentish town",
    "edgware", "burnt oak", "colindale", "hendon central", "brent cross", "golders green",
    "hampstead", "belsize park", "chalk farm", "mill hill east",
    "morden", "south wimbledon", "colliers wood", "tooting broadway", "tooting bec",
    "balham", "clapham south", "clapham common", "clapham north", "stockwell", "oval",
    "kennington", "battersea power station", "nine elms",
    "waterloo", "embankment", "leicester square", "tottenham court road",
    "warren street", "goodge street",
)


def _text_mentions_any(text, keywords):
    """用 \\b 單字邊界比對而不是純子字串比對，避免像 "bank" 吃到 "embankment"
    裡面那樣的誤判。text 必須已經是小寫，keywords 也必須已經是小寫。"""
    return any(re.search(rf"\b{re.escape(kw)}\b", text) for kw in keywords)


def _mentions_irrelevant_office_location(reason_text):
    return _text_mentions_any(reason_text.lower(), _IRRELEVANT_OFFICE_ROUTE_KEYWORDS)


# 本路線實際會經過的車站/地點（DLR Bank<->Lewisham 分支 + Northern line 經 Bank/
# Moorgate 往 Old Street 這段）。只要中斷通知明確提到其中之一，就一定與本路線相關——
# 即使同一句話裡也出現了 _IRRELEVANT_OFFICE_ROUTE_KEYWORDS 裡的地名（例如
# "severe delays between Kennington and Bank" 同時提到 Kennington 和 Bank：
# Kennington 在排除清單裡，但這句話明確劃定的受影響區段包含 Bank，確實影響本路線，
# 不能只因為提到 Kennington 就被排除）。
_RELEVANT_OFFICE_ROUTE_KEYWORDS = (
    "bank", "old street", "moorgate", "lewisham",
    "shadwell", "limehouse", "westferry", "west india quay", "canary wharf",
    "heron quays", "south quay", "crossharbour", "mudchute", "island gardens",
    "cutty sark", "greenwich", "deptford bridge", "elverson road",
)


def _mentions_relevant_office_location(reason_text):
    return _text_mentions_any(reason_text.lower(), _RELEVANT_OFFICE_ROUTE_KEYWORDS)


# TfL 在把中斷範圍明確限定在某個區段時，文字裡一定會有這類限定語句，例如
# "between Camden Town and Morden" 或 "GOOD SERVICE on the rest of the line"。
# 單純提到一個地點名稱不代表中斷範圍僅限於該處——它可能只是事故起因的地點
# （2026-10-08 的 Stockwell 案例），而不是中斷範圍的邊界。
_LINE_SCOPE_QUALIFIER_RE = re.compile(
    r"\bbetween\b.+?\band\b|good service\b.*\bthe rest of the line\b",
    re.IGNORECASE,
)


def _is_office_route_disruption_relevant(reason_text):
    """判斷一筆 dlr/elizabeth/northern 的中斷通知是否與本路線（Bank 分支）相關。
    1. 只要明確提到本路線實際會經過的車站（_RELEVANT_OFFICE_ROUTE_KEYWORDS），
       一律視為相關，不管句子裡還提到了什麼其他地名。
    2. 否則，只有在文字明確寫出範圍限定語句（_LINE_SCOPE_QUALIFIER_RE）時，才
       信任 _IRRELEVANT_OFFICE_ROUTE_KEYWORDS 去判斷「不相關」。
    3. 完全沒有限定語句時，不管有沒有提到排除清單上的地點名稱，一律視為相關
       （寧可多發一次通知，也不要漏掉真的有影響的中斷）。"""
    if _mentions_relevant_office_location(reason_text):
        return True
    if not _LINE_SCOPE_QUALIFIER_RE.search(reason_text):
        return True
    return not _mentions_irrelevant_office_location(reason_text)


def _format_office_route_disruptions(disruptions):
    return "; ".join(f"{d['line']}: {d['severity']} - {d['reason']}" for d in disruptions)


def check_office_route_disruption():
    """檢查平日通勤路線（Lewisham → Bank [DLR] → Old Street [Northern line]）的即時路況。
    路線正常時回傳 None，代表晨報中完全不顯示這個區塊（使用者只想在真的有中斷時才看到）。
    相關性判斷見 _is_office_route_disruption_relevant()。"""
    try:
        # 路線由使用者提供的 Citymapper 連結解碼確認：home -> Bank (DLR) -> Old Street
        # (Northern line, 經 Moorgate)。查詢的 TfL line id 維持不變（dlr/elizabeth/northern）。
        disruptions = _get_tfl_line_disruptions(['dlr', 'elizabeth', 'northern'])

        relevant = []
        for d in disruptions:
            if not _is_office_route_disruption_relevant(d["reason"]):
                print(f"忽略與本路線無關的通知: {d['line']}: {d['reason']}")
                continue
            relevant.append(d)

        if not relevant:
            return None
        details = _format_office_route_disruptions(relevant)
        return f"the route to office is disrupted 🔴 because {details}"
    except Exception as e:
        print(f"辦公室路線檢查失敗: {e}")
        return (
            "the route to office check failed. You can check manually here: "
            f"[Route]({CITYMAPPER_OFFICE_URL})"
        )


RTT_API_TOKEN_URL = "https://data.rtt.io/api/get_access_token"


def _get_rtt_access_token():
    """RTT_API_TOKEN（從 api-portal.rtt.io 拿到的）其實是一個長效的 refresh token，
    不能直接拿去查 /gb-nr/location（實測會得到 401 "Invalid or expired token"）——
    要先用它當 Bearer 換一個短效（實測約 20 分鐘）的 access token，查詢時用換到的
    這個 token 才行。"""
    res = requests.get(
        RTT_API_TOKEN_URL, headers={"Authorization": f"Bearer {RTT_API_TOKEN}"}, timeout=15,
    )
    res.raise_for_status()
    return res.json()["token"]


def _query_rtt_journeys(origin_crs, destination_crs, departure_local, max_attempts=3):
    """呼叫 Realtime Trains 新一代 API 的 /gb-nr/location：查詢從 origin_crs 出發、
    之後會停靠 destination_crs 的班次清單。timeFrom/timeWindow 把查詢範圍縮小到目標
    時間前後各 15 分鐘（而不是抓一整天的時刻表），實測一樣會回傳這個範圍內的所有班次
    （不是只有剛好那一班），所以呼叫端仍要自己從清單裡用 _find_matching_journey() 找出
    目標班次。"""
    # 2026-12-30 bug: timeFrom/timeTo 跟回應裡的 scheduleAdvertised/realtimeForecast 一樣，
    # 都是不帶時區資訊的英國本地時間（跟公開時刻表的慣例一樣），不是 UTC——一開始誤以為
    # 沒寫時區就是 UTC，先轉成 UTC 才送出去，12 月剛好英國是 GMT（UTC+0）所以數字沒差，
    # 掩蓋了這個錯誤，但換成英國夏令時間（BST，UTC+1）就會整個抓錯時間範圍。改成直接用
    # departure_local 的本地時鐘數字，不做任何時區轉換。
    window_start = departure_local - timedelta(minutes=15)
    params = {
        "code": origin_crs,
        "filterTo": destination_crs,
        "timeFrom": window_start.strftime("%Y-%m-%dT%H:%M:%S"),
        "timeWindow": 30,
    }
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            access_token = _get_rtt_access_token()
            headers = {"Authorization": f"Bearer {access_token}"}
            res = requests.get(RTT_API_SEARCH_URL, params=params, headers=headers, timeout=15)
            if res.status_code == 204:  # 204 = 這個時間範圍內沒有任何班次
                return []
            res.raise_for_status()
            return res.json().get("services") or []
        except requests.exceptions.RequestException as e:
            last_error = e
            print(f"Realtime Trains API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {e}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
    raise last_error


def _parse_rtt_local_datetime(ts):
    """RTT 回傳的時間字串（scheduleAdvertised/realtimeForecast）沒有時區資訊，例如
    "2026-12-31T08:10:00"——但這其實就是英國本地時間（跟公開時刻表的慣例一樣），不是
    UTC，不能套用 _parse_iso() 那種「沒寫時區就當作 UTC」的假設。"""
    return datetime.fromisoformat(ts)


def _find_matching_journey(journeys, departure_local):
    """從回傳的班次清單中找出 temporalData.departure.scheduleAdvertised（GBTT 公開
    時刻表表定出發時間）剛好等於目標時間的那一班。"""
    target_local = departure_local.replace(tzinfo=None, second=0, microsecond=0)
    for journey in journeys:
        scheduled = journey.get("temporalData", {}).get("departure", {}).get("scheduleAdvertised")
        if not scheduled:
            continue
        try:
            scheduled_dt = _parse_rtt_local_datetime(scheduled)
        except ValueError:
            continue
        if scheduled_dt == target_local:
            return journey
    return None


def check_morning_train_status(now_local):
    """檢查週一到週五 08:10 這一班特定列車（Lewisham → Charing Cross, Southeastern）的
    即時狀態——跟 check_office_route_disruption() 查整條 TfL line 狀態不同，這裡直接查
    這一班車實際的即時資料（delay、取消）。列車正常時回傳 None，跟其他平日通勤檢查
    一樣「沒事就不提」。"""
    result = _check_morning_train_status_impl(now_local)
    print(f"Morning Train Check 判斷結果: {result}")
    return result


def _check_morning_train_status_impl(now_local):
    departure_local = now_local.replace(
        hour=MORNING_TRAIN_DEPARTURE_HOUR, minute=MORNING_TRAIN_DEPARTURE_MINUTE,
        second=0, microsecond=0,
    )
    if not RTT_API_TOKEN:
        return (
            "RTT_API_TOKEN secret not set up yet. Check manually: "
            f"[National Rail]({NATIONALRAIL_JOURNEY_PLANNER_URL})"
        )
    try:
        journeys = _query_rtt_journeys(
            MORNING_TRAIN_ORIGIN_CRS, MORNING_TRAIN_DESTINATION_CRS, departure_local
        )
    except Exception as e:
        print(f"Morning Train 查詢失敗: {e}")
        # RTT_API_TOKEN（refresh token）只有效 14 天，過期後查詢會一路 401 到底——
        # 用狀態碼特別標出來，而不是跟其他原因混在同一句「couldn't check」裡，不然
        # 之後再發生同樣的事又要重新查一次 log 才找得到原因。
        status = getattr(getattr(e, "response", None), "status_code", None)
        if status == 401:
            return (
                "couldn't check this train - RTT_API_TOKEN may have expired (refresh "
                "tokens are only valid ~14 days). Generate a new one at api-portal.rtt.io "
                "and update the secret. Check manually: "
                f"[National Rail]({NATIONALRAIL_JOURNEY_PLANNER_URL})"
            )
        return (
            "couldn't check this train. Check manually: "
            f"[National Rail]({NATIONALRAIL_JOURNEY_PLANNER_URL})"
        )

    journey = _find_matching_journey(journeys, departure_local)
    if journey is None:
        return (
            "couldn't find this train in today's results. Check manually: "
            f"[National Rail]({NATIONALRAIL_JOURNEY_PLANNER_URL})"
        )

    departure = journey.get("temporalData", {}).get("departure", {})
    is_cancelled = bool(departure.get("isCancelled"))

    # realtimeAdvertisedLateness 只有在列車已經實際出發後才會有值（規格文件明確寫
    # 這點），但這個檢查是在 07:00 跑、查 08:10 的車，車根本還沒開——所以延誤分鐘數
    # 自己用「目前預估出發時間 - 表定出發時間」算，而不是依賴那個欄位。
    delay = 0
    if not is_cancelled:
        scheduled = departure.get("scheduleAdvertised")
        forecast = departure.get("realtimeForecast")
        if scheduled and forecast:
            try:
                delay = round(
                    (_parse_rtt_local_datetime(forecast) - _parse_rtt_local_datetime(scheduled)).total_seconds() / 60
                )
            except ValueError:
                delay = 0

    is_disrupted = is_cancelled or delay > 0
    if not is_disrupted:
        return None

    reasons = journey.get("reasons") or []
    if is_cancelled:
        status_bits = ["status: CANCELLED"]
        reason = next(
            (r.get("longText") or r.get("shortText") for r in reasons if r.get("type") == "CANCEL"),
            None,
        )
        if reason:
            status_bits.append(reason)
    else:
        status_bits = [f"delay: {delay} min"]
        forecast = departure.get("realtimeForecast")
        if forecast:
            try:
                status_bits.append(f"now expected {_parse_rtt_local_datetime(forecast).strftime('%H:%M')}")
            except ValueError:
                pass

    return "🔴 " + ", ".join(status_bits)


def check_home_from_office_route_disruption():
    """檢查平日下班路線（Old Street [Northern line] → Bank → Lewisham [DLR]）的即時
    路況。與 check_office_route_disruption() 方向相反，但用的是同樣兩條 TfL line
    （dlr/northern，elizabeth 一樣不會用到），所以沿用同一套相關性判斷
    （_is_office_route_disruption_relevant()）。
    路線正常時回傳 None，代表 17:30 的下班提醒完全不發送（使用者只想在真的有
    中斷時才收到通知）"""
    result = _check_home_from_office_route_disruption_impl()
    print(f"Home Route Check 判斷結果: {result}")
    return result


def _check_home_from_office_route_disruption_impl():
    try:
        disruptions = _get_tfl_line_disruptions(['dlr', 'elizabeth', 'northern'])

        relevant = []
        for d in disruptions:
            if not _is_office_route_disruption_relevant(d["reason"]):
                print(f"忽略與本路線無關的通知: {d['line']}: {d['reason']}")
                continue
            relevant.append(d)

        if not relevant:
            return None
        details = _format_office_route_disruptions(relevant)
        return f"the route home is disrupted 🔴 because {details}"
    except Exception as e:
        print(f"下班路線檢查失敗: {e}")
        return (
            "the route home check failed. You can check manually here: "
            f"[Route]({CITYMAPPER_HOME_FROM_OFFICE_URL})"
        )


# Lewisham 議會的 find-your-collection-day 頁面本身是靠 session 狀態運作的多步驟
# 表單（postcode -> 選地址 -> 設定 Uprn -> 送出），直接 GET 這個 URL（沒有事先走過
# 搜尋流程）只會看到通用頁面骨架，沒有實際收運資訊。試過直接用 requests 模擬整個
# 表單送出（多步驟、CSRF token、multipart/form-data）但 WAF 一律回 400 Bad Request，
# 放棄這條路。
#
# 真正可用的是頁面背後呼叫的兩個獨立、不需要 session/CSRF 的 API：
# 1. POST /api/AddressFinder?postcodeOrStreet=<postcode>&national=False
#    回傳這個郵遞區號/街名底下所有地址，格式是 [{"Uprn": "...", "Title":
#    "12, Example Road, AB1 2CD, London"}, ...]（注意門牌號碼後面有逗號，不是
#    空格——"12 Example Road" 這種沒有逗號的字串直接比對不到任何結果）。
# 2. POST /api/roundsinformation?item=<data-item>&uprn=<uprn>
#    回傳一個 JSON 字串，內容是純粹的收運資訊 HTML 片段（不含地址，只有收運頻率/
#    星期/下次收運日期），同一個 "find-your-collection-day-result" 頁面上有個
#    <div class="js-find-collection-result" data-item={23423835-...}> 才找得到
#    這個 item GUID（注意是裸的 {GUID} 格式，沒有用雙引號包起來，一般的
#    attr="value" regex 抓不到）。這個 GUID 是頁面結構本身的固定值，不是個資，
#    可以直接寫死。
#
# BIN_POSTCODE/BIN_ADDRESS_MATCH 是使用者的郵遞區號跟門牌/街名，屬於個資，放在
# repository secret（這個 repo 是 public 的）。任何這個函式印出來的 debug 訊息都
# 刻意不包含這兩個值本身或是 AddressFinder 回傳的實際地址清單——只印數量/布林值，
# 避免哪天不小心把完整地址洩漏到這個公開 repo 的 Actions log 裡。roundsinformation
# 回傳的收運時刻表文字本身不含地址，可以安心印出來。
LEWISHAM_ADDRESS_FINDER_API_URL = "https://lewisham.gov.uk/api/AddressFinder"
LEWISHAM_ROUNDS_INFO_API_URL = "https://lewisham.gov.uk/api/roundsinformation"
LEWISHAM_BIN_RESULT_PAGE_URL = (
    "https://lewisham.gov.uk/myservices/recycling-and-rubbish/your-bins/collection/find-your-collection-day-result"
)
LEWISHAM_BIN_DATA_ITEM = "{23423835-d2a6-41b1-9637-29e5e8cc2df7}"

# 沒有自訂 User-Agent 的話，requests 預設送出的 "python-requests/x.x" 會被擋
# （AddressFinder 回 403），診斷階段用一般瀏覽器的 UA 才過得去。
_LEWISHAM_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}


def _safe_bin_error_summary(e):
    """絕對不要把原始例外訊息（str(e)）印出來——requests 對連線錯誤/HTTP 錯誤
    的訊息常常包含完整請求 URL（含 postcode 這個 query 參數），而 URL encoding
    可能是空格、"+"、"%20" 等各種變形，光靠字串比對清除很容易漏掉某種變形（這個
    漏洞曾經真的讓 postcode 外洩到這個公開 repo 的 Actions log 裡）。這裡只印出
    例外的類型跟（如果有的話）HTTP 狀態碼，完全不接觸請求內容。"""
    status = getattr(getattr(e, "response", None), "status_code", None)
    if status is not None:
        return f"{type(e).__name__} (HTTP {status})"
    return type(e).__name__


def _get_lewisham_uprn(max_attempts=3):
    house_number, street_name = BIN_ADDRESS_MATCH.split(maxsplit=1)
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.post(
                LEWISHAM_ADDRESS_FINDER_API_URL,
                params={"postcodeOrStreet": BIN_POSTCODE, "national": "False"},
                headers=_LEWISHAM_HEADERS,
                timeout=15,
            )
            res.raise_for_status()
            addresses = res.json()
            break
        except requests.exceptions.RequestException as e:
            last_error = e
            print(f"Lewisham AddressFinder API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {_safe_bin_error_summary(e)}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
    else:
        raise last_error

    matches = [
        a for a in addresses
        if a.get("Title", "").strip().lower().startswith(house_number.lower() + ",")
        and street_name.lower() in a.get("Title", "").lower()
    ]
    print(f"Lewisham 地址比對結果: {len(matches)} 筆符合（總共 {len(addresses)} 筆）")
    if len(matches) != 1:
        raise RuntimeError(f"預期剛好 1 筆符合的地址，實際找到 {len(matches)} 筆")
    return matches[0]["Uprn"]


def _get_lewisham_bin_schedule_html(uprn, max_attempts=3):
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.post(
                LEWISHAM_ROUNDS_INFO_API_URL,
                params={"item": LEWISHAM_BIN_DATA_ITEM, "uprn": uprn},
                headers={**_LEWISHAM_HEADERS, "Referer": LEWISHAM_BIN_RESULT_PAGE_URL},
                timeout=15,
            )
            res.raise_for_status()
            return res.json()  # API 回傳的是一個 JSON 字串，內容是 HTML 片段
        except requests.exceptions.RequestException as e:
            last_error = e
            print(f"Lewisham roundsinformation API 錯誤（第 {attempt}/{max_attempts} 次嘗試）: {_safe_bin_error_summary(e)}")
            if attempt < max_attempts:
                time.sleep(3 * attempt)
    raise last_error


def _format_lewisham_bin_schedule(html):
    """把 roundsinformation 回傳的 HTML 片段轉成乾淨的多行文字（不含地址），
    格式跟官網顯示的一樣，例如 "Food waste is collected WEEKLY on Thursday."。
    捨棄開頭的 <h2> 標題（Telegram 訊息自己會有標題）跟結尾那段制式的
    「如果以上資訊有誤請回報」文字，只留下三種垃圾類型的收集資訊。"""
    html = html.split("</h2>")[-1]
    html = html.split("<p>")[0]
    text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\.\s*", ".\n", text).strip()
    return text


def check_bin_collection():
    """檢查 Lewisham 議會官網的垃圾/回收收運時間表。因為官網的
    find-your-collection-day-result 頁面本身是靠 session 狀態運作（走過
    postcode 搜尋 -> 選地址的流程才會顯示結果），改成直接呼叫頁面背後真正在用的
    兩個 API（AddressFinder 查 Uprn、roundsinformation 查收運資訊），完全不需要
    瀏覽器或 session。如果 BIN_POSTCODE/BIN_ADDRESS_MATCH 沒設定（還沒加這兩個
    secret）或查詢失敗，回傳一個「請手動檢查」的訊息，而不是整個晨報失敗。"""
    result = _check_bin_collection_impl()
    print(f"Bin Collection Check 判斷結果: {result if result else '(查詢失敗，見上方錯誤訊息)'}")
    return result


def _check_bin_collection_impl():
    if not BIN_POSTCODE or not BIN_ADDRESS_MATCH:
        return (
            "BIN_POSTCODE/BIN_ADDRESS_MATCH secrets 尚未設定。Check manually: "
            f"[Lewisham bin collection]({LEWISHAM_BIN_RESULT_PAGE_URL})"
        )
    try:
        uprn = _get_lewisham_uprn()
        html = _get_lewisham_bin_schedule_html(uprn)
        return _format_lewisham_bin_schedule(html)
    except Exception as e:
        print(f"Lewisham 垃圾收運查詢失敗: {_safe_bin_error_summary(e)}")
        return (
            "couldn't check this week's bin collection schedule. Check manually: "
            f"[Lewisham bin collection]({LEWISHAM_BIN_RESULT_PAGE_URL})"
        )


def send_telegram(msg, max_attempts=3):
    if not TG_BOT_TOKEN or not TG_CHAT_ID:
        raise RuntimeError("TG_BOT_TOKEN / TG_CHAT_ID 未設定，請確認 repository secrets。")
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TG_CHAT_ID,
        "text": msg,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }

    for attempt in range(1, max_attempts + 1):
        try:
            res = requests.post(url, json=payload, timeout=20)
            if not res.ok:
                print(f"Telegram 傳送失敗: {res.status_code} {res.text}")
            res.raise_for_status()
            return
        except requests.exceptions.RequestException as e:
            print(f"Telegram 傳送錯誤（第 {attempt}/{max_attempts} 次嘗試）: {e}")
            if attempt == max_attempts:
                raise
            time.sleep(3 * attempt)


# 讓使用者可以主動在 Telegram 發 /briefing 跟機器人要一份晨報，而不是只能被動等
# 07:00 的排程。GitHub Actions 的 runner 每次執行都是全新環境，不會記得「上次看到
# 哪個 update_id」，所以用這個檔案把 offset 存回 repo（只有在真的收到新訊息時才會
# 變動/commit，平常每次輪詢沒有新訊息的情況下完全不會產生任何 git 動作）。
TELEGRAM_OFFSET_FILE = "telegram_offset.json"

# 使用者可以發送的指令文字（大小寫、前後空白不計）。
_BRIEFING_COMMANDS = {"/briefing", "briefing"}


def _load_telegram_offset():
    try:
        with open(TELEGRAM_OFFSET_FILE) as f:
            return json.load(f).get("last_update_id", 0)
    except (FileNotFoundError, json.JSONDecodeError):
        return 0


def _save_telegram_offset(update_id):
    with open(TELEGRAM_OFFSET_FILE, "w") as f:
        json.dump({"last_update_id": update_id}, f)
        f.write("\n")


def _get_telegram_updates(offset):
    """呼叫 Telegram getUpdates，offset 設為「上次看過的 update_id + 1」。Telegram
    看到這個 offset 就會把更早的 update 都標記為已確認，之後不會再回傳同一筆，
    不需要我們自己額外呼叫任何「確認已讀」的 API。timeout=0 代表短輪詢（立刻回應
    目前已有的更新，不等待新訊息進來），適合 GitHub Actions 這種跑一次就結束的
    環境，不適合用長輪詢（會讓 job 卡著等）。"""
    url = f"https://api.telegram.org/bot{TG_BOT_TOKEN}/getUpdates"
    res = requests.get(url, params={"offset": offset, "timeout": 0}, timeout=15)
    res.raise_for_status()
    data = res.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram getUpdates 回應異常: {data}")
    return data.get("result", [])


def poll_telegram_commands(now_local):
    """輪詢 Telegram，檢查使用者是否主動發送 /briefing 指令；若有，立即觸發跟
    07:00 排程內容一樣的完整晨報回覆，依照「今天」實際星期幾顯示對應區塊。只處理
    來自 TG_CHAT_ID 本人的訊息，其他來源（例如別人誤發訊息給這個 bot）一律忽略，
    不會觸發任何動作也不會被當成「已處理」而推進 offset 之外的行為影響。"""
    last_offset = _load_telegram_offset()
    updates = _get_telegram_updates(last_offset + 1 if last_offset else 0)

    if not updates:
        print("沒有新的 Telegram 訊息")
        return

    highest_update_id = last_offset
    triggered = False
    for update in updates:
        highest_update_id = max(highest_update_id, update.get("update_id", highest_update_id))
        message = update.get("message") or {}
        chat_id = str((message.get("chat") or {}).get("id", ""))
        text = (message.get("text") or "").strip().lower()

        if chat_id != str(TG_CHAT_ID):
            print(f"忽略來自非本人 chat_id 的訊息: {chat_id}")
            continue

        if text in _BRIEFING_COMMANDS:
            print(f"收到 on-demand 晨報指令: {text!r}")
            send_full_briefing(now_local, False)
            triggered = True
        else:
            print(f"收到不認識的訊息，忽略: {text!r}")

    _save_telegram_offset(highest_update_id)
    print(f"已處理到 update_id={highest_update_id}" + ("（已觸發指令回應）" if triggered else ""))


def send_full_briefing(now_local, force_office_check):
    today = now_local.strftime("%Y-%m-%d (%a)")
    is_weekday = now_local.weekday() < 5  # 0-4 = Mon-Fri

    curr_temp, temp_range, rain_msg = get_weather_forecast()
    gbp_hkd_rate = get_gbp_hkd_tt_rate()

    briefing = (
        f"☀️ *晨間晨報 ({today})*\n\n"
        f"🌤️ *Lewisham 天氣預報*\n"
        f"• 當前氣溫: `{curr_temp}`\n"
        f"• 今日氣溫區間: `{temp_range}`\n"
        f"• 降雨提醒: {rain_msg}\n"
    )

    if gbp_hkd_rate is not None:
        try:
            meets_buy_threshold = float(gbp_hkd_rate['buy']) >= GBP_HKD_BUY_RATE_THRESHOLD
        except (TypeError, ValueError):
            meets_buy_threshold = False

        if meets_buy_threshold:
            briefing += (
                f"\n💷 *GBP/HKD TT Rate (Hang Seng)*\n"
                f"• Bank Buy: `{gbp_hkd_rate['buy']}`\n"
                f"• Bank Sell: `{gbp_hkd_rate['sell']}`\n"
                f"🕐 Last updated: {gbp_hkd_rate['last_update']}\n"
            )
    else:
        briefing += (
            f"\n💷 *GBP/HKD TT Rate (Hang Seng)*\n"
            f"Couldn't fetch the rate this time. Check manually: [Hang Seng TT Rates]({HANGSENG_TT_RATES_PAGE_URL})\n"
        )

    if is_weekday or force_office_check:
        office_status = check_office_route_disruption()
        if office_status is not None:
            briefing += (
                f"\n🚇 *Office Route Check*\n"
                f"{office_status}\n"
                f"🔗 [Route: Home → Old Street]({CITYMAPPER_OFFICE_URL})\n"
            )

        train_status = check_morning_train_status(now_local)
        if train_status is not None:
            departure_label = f"{MORNING_TRAIN_DEPARTURE_HOUR:02d}:{MORNING_TRAIN_DEPARTURE_MINUTE:02d}"
            briefing += (
                f"\n🚆 *{departure_label} Lewisham → Charing Cross*\n"
                f"{train_status}\n"
                f"🔗 [National Rail]({NATIONALRAIL_JOURNEY_PLANNER_URL})\n"
            )

    # 罷工提醒跟平日/週末無關，每天都檢查——罷工也可能發生在週末。
    strike_status = check_tube_strikes(now_local)
    if strike_status is not None:
        briefing += (
            f"\n🚨 *Strike Alert (tomorrow)*\n"
            f"{strike_status}\n"
        )

    # 垃圾/回收收運時間表只在星期三檢查一次就好（食物廚餘跟回收是每週、一般垃圾
    # 雙週，星期四收運，星期三提醒剛好來得及隔天放出垃圾桶）。
    if now_local.weekday() == 2:  # 2 = Wednesday
        bin_status = check_bin_collection()
        if bin_status is not None:
            briefing += (
                f"\n🗑️ *Bin Collection*\n"
                f"{bin_status}\n"
            )

    briefing += "\n祝你有美好的一天！💪"
    send_telegram(briefing)


def send_evening_update(now_local):
    """平日 17:30 下班路線提醒。核心是 Office → Home 的路況，路線正常時完全不產生
    內容（使用者只想在真的有中斷時才收到通知）。額外獨立檢查明天是否有罷工——跟路況
    檢查不同，這個不需要「有問題才提」，只要明天真的有罷工就會發送，即使下班路線本身
    正常。兩者都沒有內容時完全不發送任何訊息。"""
    home_route_status = check_home_from_office_route_disruption()
    strike_status = check_tube_strikes(now_local)

    msg_parts = []
    if home_route_status is not None:
        msg_parts.append(
            f"🏠 *Office → Home Route Check*\n"
            f"{home_route_status}\n\n"
            f"🔗 [Open Citymapper Route]({CITYMAPPER_HOME_FROM_OFFICE_URL})"
        )
    if strike_status is not None:
        msg_parts.append(
            f"🚨 *Strike Alert (tomorrow)*\n"
            f"{strike_status}"
        )

    if not msg_parts:
        return
    send_telegram("\n\n".join(msg_parts))


RTT_API_PORTAL_URL = "https://api-portal.rtt.io"


def send_rtt_token_reminder():
    """RTT_API_TOKEN（Realtime Trains 的 refresh token，08:10 列車檢查在用的）大約
    14 天就會過期，而且沒有自動更新的辦法，只能定期提醒自己去 api-portal.rtt.io
    重新產生一個新的、更新 repository secret。跟其他檢查不一樣，這個不是「有問題
    才發」——它是固定排程（每 14 天由外部排程器觸發一次），每次觸發都會發送。"""
    send_telegram(
        f"🔑 *RTT API Token Reminder*\n"
        f"Time to regenerate the Realtime Trains API token used by the 08:10 train "
        f"check - refresh tokens expire after about 14 days and there's no "
        f"auto-renewal.\n\n"
        f"1. Go to [api-portal.rtt.io]({RTT_API_PORTAL_URL}) and generate a new token\n"
        f"2. Update the `RTT_API_TOKEN` repository secret with it"
    )


def main():
    # 手動測試用：可透過 SIMULATED_NOW（ISO 格式，例如 2026-09-29T07:00:00）
    # 模擬「現在」是哪一天/幾點，藉此測試平日/週末專屬區塊在正確條件下的內容，
    # 不受實際執行當天是星期幾影響。留空則使用真實現在時間。
    simulated_now = os.environ.get("SIMULATED_NOW", "").strip()
    if simulated_now:
        now_local = datetime.fromisoformat(simulated_now).replace(tzinfo=LOCAL_TZ)
    else:
        now_local = datetime.now(LOCAL_TZ)
    mode = os.environ.get("MODE", "full").strip().lower()
    force_office_check = os.environ.get("FORCE_OFFICE_CHECK", "").lower() == "true"

    if mode == "evening":
        send_evening_update(now_local)
    elif mode == "poll_commands":
        poll_telegram_commands(now_local)
    elif mode == "rtt_token_reminder":
        send_rtt_token_reminder()
    else:
        send_full_briefing(now_local, force_office_check)


if __name__ == "__main__":
    main()
