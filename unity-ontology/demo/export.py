"""Export the published ontology as one Turtle file. Needs UC_TOKEN (admin). Run it with ./export.sh."""
import os
import re
import sys

import httpx

url = os.environ["UC_URI"] + "/api/2.1/unity-catalog/knowledge/export"
headers = {"Authorization": f"Bearer {os.environ['UC_TOKEN']}"}
lines, token = [], None
while True:
    response = httpx.get(url, headers=headers, params={"format": "TURTLE"} | ({"page_token": token} if token else {}), timeout=60)
    response.raise_for_status()
    *page, last = response.text.rstrip("\n").split("\n")  # Each page ends with a line that names the next one.
    lines += page
    match = re.search(r'uc:nextPageToken "([A-Za-z0-9_-]+)"', last)
    if not match:
        break
    token = match[1]
with open(sys.argv[1], "w") as out:
    out.write("\n".join([*lines, last]) + "\n")
print(f"exported {len(lines) + 1} lines to {sys.argv[1]}")
