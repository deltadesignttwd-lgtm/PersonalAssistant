import os
import re
import requests

BASE = "https://lewisham.gov.uk"
RESULT_PAGE_URL = f"{BASE}/myservices/recycling-and-rubbish/your-bins/collection/find-your-collection-day-result"
DATA_ITEM = "{23423835-d2a6-41b1-9637-29e5e8cc2df7}"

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

r1 = session.post(f"{BASE}/api/AddressFinder", params={"postcodeOrStreet": POSTCODE, "national": "False"}, timeout=20)
addresses = r1.json()
matches = [
    a for a in addresses
    if a.get("Title", "").strip().lower().startswith(HOUSE_NUMBER.lower() + ",")
    and STREET_NAME.lower() in a.get("Title", "").lower()
]
print("Address matches:", len(matches))

if len(matches) == 1:
    uprn = matches[0]["Uprn"]
    r2 = session.post(
        f"{BASE}/api/roundsinformation",
        params={"item": DATA_ITEM, "uprn": uprn},
        headers={"Referer": RESULT_PAGE_URL},
        timeout=20,
    )
    print("roundsinformation STATUS:", r2.status_code)
    print("roundsinformation LENGTH:", len(r2.text))
    print("roundsinformation BODY (redacted):")
    print(redact(r2.text))
