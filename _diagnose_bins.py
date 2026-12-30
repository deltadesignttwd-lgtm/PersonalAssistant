import os
import re
import requests

BASE = "https://lewisham.gov.uk"
COLLECTION_PAGE_URL = f"{BASE}/myservices/recycling-and-rubbish/your-bins/collection"

POSTCODE = os.environ["BIN_POSTCODE"]
ADDRESS_MATCH = os.environ["BIN_ADDRESS_MATCH"]
# 街名部分（去掉門牌號碼）用來做比對，但不把完整門牌號碼印出來
STREET_ONLY = " ".join(ADDRESS_MATCH.split()[1:]) if ADDRESS_MATCH.split()[0].isdigit() else ADDRESS_MATCH

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
}


def safe_preview(text):
    """把數字全部換成 #（藏住確切門牌號碼），並把完整 postcode/address 字串也
    清掉，只留下格式結構可以看。"""
    out = re.sub(r"\d", "#", text)
    for secret in (POSTCODE, ADDRESS_MATCH):
        out = re.sub(re.escape(re.sub(r"\d", "#", secret)), "[REDACTED]", out, flags=re.IGNORECASE)
    return out


session = requests.Session()
session.headers.update(HEADERS)

res = session.get(COLLECTION_PAGE_URL, timeout=20)
print("Collection page STATUS:", res.status_code)

idx = res.text.find("js-find-collection-result")
print("\nRaw context around js-find-collection-result (static page content, not personal):")
print(res.text[max(0, idx-200):idx+200])

r1 = session.post(f"{BASE}/api/AddressFinder", params={"postcodeOrStreet": POSTCODE, "national": "False"}, timeout=20)
print("\nAddressFinder STATUS:", r1.status_code)
addresses = r1.json()
print("Number of addresses returned:", len(addresses))

titles = [a.get("Title", "") for a in addresses]
street_only_matches = [t for t in titles if STREET_ONLY.lower() in t.lower()]
print(f"Titles containing street name only ({len(street_only_matches)} of {len(titles)}):")
for t in street_only_matches[:8]:
    print("  -", safe_preview(t))

exact_matches = [t for t in titles if ADDRESS_MATCH.lower() in t.lower()]
print("\nExact full-string matches:", len(exact_matches))

print("\nFirst 5 titles overall (digits masked):")
for t in titles[:5]:
    print("  -", safe_preview(t))
