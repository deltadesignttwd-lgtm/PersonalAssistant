import re
import requests

URL = "https://lewisham.gov.uk/myservices/recycling-and-rubbish/your-bins/collection/find-your-collection-day-result"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

res = requests.get(URL, headers=HEADERS, timeout=20, allow_redirects=True)
print("STATUS:", res.status_code)
print("FINAL URL:", res.url)
print("HISTORY:", [(r.status_code, r.url) for r in res.history])
print("LENGTH:", len(res.text))

text = res.text
soup_text = re.sub(r"<[^>]+>", " ", text)
soup_text = re.sub(r"\s+", " ", soup_text)

for marker in ["collection date", "Food waste", "bin", "postcode", "address", "UPRN"]:
    idxs = [m.start() for m in re.finditer(re.escape(marker), soup_text, re.IGNORECASE)]
    print(f"\n=== {marker!r}: {len(idxs)} occurrences ===")
    for idx in idxs[:3]:
        print(" CONTEXT:", soup_text[max(0, idx-150):idx+150])

# Also check if there's a form and what params it needs
forms = re.findall(r'<form[^>]*>.*?</form>', text, re.DOTALL)
print(f"\n\nFound {len(forms)} <form> blocks")
for f in forms[:2]:
    inputs = re.findall(r'<input[^>]*name="([^"]+)"[^>]*>', f)
    print("form action:", re.search(r'action="([^"]*)"', f))
    print("input names:", inputs)
