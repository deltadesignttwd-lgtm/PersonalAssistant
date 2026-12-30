import os
import re
import requests

BASE = "https://lewisham.gov.uk"
COLLECTION_PAGE_URL = f"{BASE}/myservices/recycling-and-rubbish/your-bins/collection"

POSTCODE = os.environ["BIN_POSTCODE"]
ADDRESS_MATCH = os.environ["BIN_ADDRESS_MATCH"]
HOUSE_NUMBER, STREET_NAME = ADDRESS_MATCH.split(maxsplit=1)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}


def redact(text):
    out = re.sub(r"\d", "#", text)
    for secret in (POSTCODE, ADDRESS_MATCH):
        out = re.sub(re.escape(re.sub(r"\d", "#", secret)), "[REDACTED]", out, flags=re.IGNORECASE)
    return out


session = requests.Session()
session.headers.update(HEADERS)

res = session.get(COLLECTION_PAGE_URL, timeout=20)
text = res.text

forms = re.findall(r'<form[^>]*>.*?</form>', text, re.DOTALL)
target_form = next((f for f in forms if "Uprn" in f or "data-sc-field-name=\"Uprn\"" in f), None)

action_match = re.search(r'<form[^>]*\baction="([^"]*)"', target_form)
action = action_match.group(1).replace("&amp;", "&") if action_match else None
print("Form action:", action)

hidden_inputs = re.findall(r'<input[^>]*type="hidden"[^>]*>', target_form)
payload = {}
for inp in hidden_inputs:
    name_m = re.search(r'name="([^"]*)"', inp)
    value_m = re.search(r'value="([^"]*)"', inp)
    if name_m:
        payload[name_m.group(1)] = value_m.group(1) if value_m else ""

uprn_field_name = re.search(r'name="(fxb\.[^"]*\.Fields\[[^\]]*\]\.Value)"', target_form).group(1)
submit_button = re.search(r'<input value="([^"]*)" type="submit"[^>]*name="([^"]*)"', target_form)
submit_value, submit_name = submit_button.group(1), submit_button.group(2)

print("Hidden field count:", len(payload))
print("Uprn field name found:", bool(uprn_field_name))
print("Submit button name/value found:", bool(submit_button))

r1 = session.post(f"{BASE}/api/AddressFinder", params={"postcodeOrStreet": POSTCODE, "national": "False"}, timeout=20)
addresses = r1.json()
matches = [
    a for a in addresses
    if a.get("Title", "").strip().lower().startswith(HOUSE_NUMBER.lower() + ",")
    and STREET_NAME.lower() in a.get("Title", "").lower()
]
print("Address matches:", len(matches))

if len(matches) != 1:
    print("Aborting - need exactly 1 match")
else:
    uprn = matches[0]["Uprn"]
    payload[uprn_field_name] = uprn
    payload[submit_name] = submit_value

    ajax_headers = {
        "X-Requested-With": "XMLHttpRequest",
        "Referer": COLLECTION_PAGE_URL,
    }
    # 表單宣告 enctype="multipart/form-data"，用 requests 的 data= 預設會送成
    # application/x-www-form-urlencoded，伺服器端嚴格要求 multipart 導致 400。
    # 用 files= 這個技巧（value 用 (None, value) 包起來）強制 requests 送出
    # multipart/form-data，不需要真的有檔案。
    multipart_payload = {k: (None, v) for k, v in payload.items()}
    r2 = session.post(f"{BASE}{action}", files=multipart_payload, headers=ajax_headers, timeout=20)
    print("\nForm submit STATUS:", r2.status_code)
    print("Form submit response length:", len(r2.text))
    print("Form submit response (redacted):")
    print(redact(r2.text)[:6000])
