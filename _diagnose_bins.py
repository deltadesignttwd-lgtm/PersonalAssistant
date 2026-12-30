import re
import requests

URL = "https://lewisham.gov.uk/myservices/recycling-and-rubbish/your-bins/collection"
BASE = "https://lewisham.gov.uk"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

session = requests.Session()
session.headers.update(HEADERS)
res = session.get(URL, timeout=20)
text = res.text

print("===== ALL script src tags =====")
srcs = re.findall(r'<script[^>]*src="([^"]+)"', text)
for s in srcs:
    print(" ", s)

# Fetch any JS bundle that looks custom (not jquery/sitecore generic) and grep for
# address-finder related endpoint strings
candidates = [s for s in srcs if "jquery" not in s.lower() and "experienceforms" not in s.lower()]
print(f"\n===== Fetching {len(candidates)} candidate JS files for 'address-finder' clues =====")
for src in candidates:
    full = src if src.startswith("http") else BASE + src
    try:
        r = session.get(full, timeout=15)
        content = r.text
        print(f"\n--- {full} (status {r.status_code}, length {len(content)}) ---")
        if "address" in content.lower() or "uprn" in content.lower():
            for m in re.finditer(r'address[-_]?finder|uprn|addresslookup', content, re.IGNORECASE):
                idx = m.start()
                print("  MATCH CONTEXT:", content[max(0,idx-200):idx+300].replace("\n"," "))
    except Exception as e:
        print(f"  fetch failed: {e}")
