import requests

URL = "https://lewisham.gov.uk/myservices/recycling-and-rubbish/your-bins/collection/find-your-collection-day-result"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

res = requests.get(URL, headers=HEADERS, timeout=20)
print("STATUS:", res.status_code)
print("LENGTH:", len(res.text))
print("FIRST 1500 CHARS:")
print(res.text[:1500])
print("---")

for marker in ["Food waste", "Recycling is collected", "Refuse is collected", "WEEKLY",
               "FORTNIGHTLY", "verification", "captcha", "cloudflare", "Just a moment",
               "collection date", "__NEXT_DATA__"]:
    count = res.text.count(marker)
    print(f"MARKER {marker!r}: {count} occurrences")
