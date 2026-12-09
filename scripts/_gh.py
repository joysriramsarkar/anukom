import json
import urllib.request


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "anukom"})
    return json.load(urllib.request.urlopen(req, timeout=30))


print("== openlanguagedata/flores contents ==")
for x in get("https://api.github.com/repos/openlanguagedata/flores/contents"):
    print(x["name"], x["type"], x.get("download_url"))

print("\n== facebookresearch/flores contents ==")
for x in get("https://api.github.com/repos/facebookresearch/flores/contents"):
    print(x["name"], x["type"], x.get("download_url"))
