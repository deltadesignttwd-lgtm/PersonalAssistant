import os
import re
import requests

BASE = "https://lewisham.gov.uk"

POSTCODE = os.environ["BIN_POSTCODE"]
ADDRESS_MATCH = os.environ["BIN_ADDRESS_MATCH"]
parts = ADDRESS_MATCH.split(maxsplit=1)
HOUSE_NUMBER, STREET_NAME = parts[0], parts[1]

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

PAGE_CANDIDATES = [
    "/myservices/recycling-and-rubbish/your-bins/collection",
    "/myservices/recycling-and-rubbish/your-bins",
    "/",
]
data_item = None
data_item_page = None
for path in PAGE_CANDIDATES:
    r = session.get(BASE + path, timeout=20)
    has_class = "js-find-collection-result" in r.text
    print(f"{path}: status={r.status_code} has_js-find-collection-result={has_class}")
    if has_class:
        m = re.search(r'class="[^"]*js-find-collection-result[^"]*"[^>]*data-item="([^"]*)"', r.text)
        if not m:
            m = re.search(r'data-item="([^"]*)"[^>]*class="[^"]*js-find-collection-result', r.text)
        if m:
            data_item = m.group(1)
            data_item_page = path
            print("  -> data-item found:", data_item)
            break

r1 = session.post(f"{BASE}/api/AddressFinder", params={"postcodeOrStreet": POSTCODE, "national": "False"}, timeout=20)
addresses = r1.json()
print("\nAddressFinder: total addresses:", len(addresses))

matches = [
    a for a in addresses
    if a.get("Title", "").strip().lower().startswith(HOUSE_NUMBER.lower() + ",")
    and STREET_NAME.lower() in a.get("Title", "").lower()
]
print("Matches with house-number+comma logic:", len(matches))
for a in matches:
    print("  matched title (redacted):", redact(a.get("Title", "")))

if len(matches) == 1 and data_item:
    uprn = matches[0]["Uprn"]
    print(f"\nCalling /api/roundsinformation on page {data_item_page} with item={data_item}")
    r2 = session.post(f"{BASE}/api/roundsinformation", params={"item": data_item, "uprn": uprn}, timeout=20)
    print("roundsinformation STATUS:", r2.status_code)
    print("roundsinformation BODY (redacted):")
    print(redact(r2.text))
else:
    print("\nNot calling roundsinformation - matches != 1 or no data-item found on any candidate page.")
