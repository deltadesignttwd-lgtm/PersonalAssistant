import re
import requests

BASE = "https://lewisham.gov.uk"
ENTRY_CANDIDATES = [
    "/myservices/recycling-and-rubbish/your-bins/collection/find-your-collection-day",
    "/myservices/recycling-and-rubbish/your-bins/collection",
    "/myservices/recycling-and-rubbish/your-bins",
]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

session = requests.Session()
session.headers.update(HEADERS)

for path in ENTRY_CANDIDATES:
    url = BASE + path
    res = session.get(url, timeout=20)
    print(f"\n===== GET {url} =====")
    print("STATUS:", res.status_code, "LENGTH:", len(res.text))
    text = res.text

    forms = re.findall(r'<form[^>]*>.*?</form>', text, re.DOTALL)
    print(f"Found {len(forms)} form blocks")
    for f in forms:
        action = re.search(r'action="([^"]*)"', f)
        method = re.search(r'method="([^"]*)"', f)
        inputs = re.findall(r'<input[^>]*name="([^"]+)"[^>]*(?:value="([^"]*)")?[^>]*>', f)
        selects = re.findall(r'<select[^>]*name="([^"]+)"', f)
        if action and "search" not in (action.group(1) or "").lower():
            print(" form action:", action.group(1) if action else None, "method:", method.group(1) if method else None)
            print(" inputs:", inputs)
            print(" selects:", selects)

    # look for any postcode-related hints
    for marker in ["postcode", "find your collection day", "bin collection", "uprn", "property"]:
        count = text.lower().count(marker.lower())
        if count:
            print(f"  marker {marker!r}: {count}")
