import os
import re
import requests

BASE = "https://lewisham.gov.uk"
COLLECTION_PAGE_URL = f"{BASE}/myservices/recycling-and-rubbish/your-bins/collection"

POSTCODE = os.environ["BIN_POSTCODE"]
ADDRESS_MATCH = os.environ["BIN_ADDRESS_MATCH"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}


def redact(text):
    """保險起見：把 postcode/address 的文字從任何要印出來的字串中清掉，就算
    GitHub 自己的 secret masking 沒抓到（例如大小寫不同、或是從 API 回應裡
    間接組出來的文字），也不會真的印到這個公開 repo 的 log 裡。"""
    out = text
    for secret in (POSTCODE, ADDRESS_MATCH):
        out = re.sub(re.escape(secret), "[REDACTED]", out, flags=re.IGNORECASE)
    return out


session = requests.Session()
session.headers.update(HEADERS)

res = session.get(COLLECTION_PAGE_URL, timeout=20)
print("Collection page STATUS:", res.status_code)

data_item_match = re.search(r'js-find-collection-result"\s+data-item="([^"]*)"', res.text)
if not data_item_match:
    data_item_match = re.search(r'data-item="([^"]*)"\s+class="[^"]*js-find-collection-result', res.text)
print("data-item found:", bool(data_item_match))

r1 = session.post(f"{BASE}/api/AddressFinder", params={"postcodeOrStreet": POSTCODE, "national": "False"}, timeout=20)
print("AddressFinder STATUS:", r1.status_code)
try:
    addresses = r1.json()
    print("Number of addresses returned:", len(addresses))
except Exception as e:
    print("Could not parse AddressFinder JSON:", e)
    addresses = []

matches = [a for a in addresses if ADDRESS_MATCH.lower() in a.get("Title", "").lower()]
print("Number of matches for configured address:", len(matches))

if len(matches) == 1 and data_item_match:
    uprn = matches[0]["Uprn"]
    item = data_item_match.group(1)
    print("Exactly one match found - proceeding to roundsinformation")
    r2 = session.post(f"{BASE}/api/roundsinformation", params={"item": item, "uprn": uprn}, timeout=20)
    print("roundsinformation STATUS:", r2.status_code)
    print("roundsinformation BODY (redacted):")
    print(redact(r2.text))
else:
    print("Skipping roundsinformation call - matches count was not exactly 1, or data-item missing.")
