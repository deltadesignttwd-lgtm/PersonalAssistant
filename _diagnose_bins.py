import re
import requests

URL = "https://lewisham.gov.uk/myservices/recycling-and-rubbish/your-bins/collection"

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
print("STATUS:", res.status_code)
print("COOKIES:", session.cookies.get_dict())

# Print the full first form block (the formbuilder one) verbatim
forms = re.findall(r'<form[^>]*>.*?</form>', text, re.DOTALL)
target_form = None
for f in forms:
    if "Uprn" in f:
        target_form = f
        break

if target_form:
    print("\n===== FULL FORM HTML (length %d) =====" % len(target_form))
    print(target_form)
else:
    print("No form containing 'Uprn' found")

# Look for any JS config / API endpoints referencing address lookup, postcode, uprn
print("\n===== Script tags mentioning address/postcode/uprn/api =====")
scripts = re.findall(r'<script[^>]*>(.*?)</script>', text, re.DOTALL)
for s in scripts:
    if re.search(r'address|postcode|uprn|lookup', s, re.IGNORECASE) and len(s) < 5000:
        print("---SCRIPT---")
        print(s[:2000])

print("\n===== External script src referencing form/address/lookup =====")
srcs = re.findall(r'<script[^>]*src="([^"]+)"', text)
for s in srcs:
    if re.search(r'form|address|lookup|postcode', s, re.IGNORECASE):
        print(" ", s)

print("\n===== data- attributes near 'Uprn' or 'postcode' =====")
for m in re.finditer(r'postcode|Uprn', text, re.IGNORECASE):
    idx = m.start()
    print(" CONTEXT:", text[max(0, idx-300):idx+300].replace("\n", " "))
    print("  ---")
