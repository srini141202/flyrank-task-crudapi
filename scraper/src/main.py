from pathlib import Path
import requests

PAGE_URL = "https://books.toscrape.com/catalogue/page-1.html"
CACHE_FILE = "cache/catalogue-page-1.html"
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/srini141202/flyrank-task-crudapi)"
TIMEOUT_SECONDS = 10


def get_page(url, cache_file):
    path = Path(cache_file)
    if path.exists():
        print("CACHE HIT", len(path.read_text(encoding="utf-8")), "characters")
        return path.read_text(encoding="utf-8")

    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS)
    if response.status_code != 200:
        print("FAILED, status", response.status_code)
        return None

    response.encoding = "utf-8"  # the page declares UTF-8; requests would guess ISO-8859-1
    path.parent.mkdir(exist_ok=True)
    path.write_text(response.text, encoding="utf-8")
    print("FETCH", len(response.text), "characters")
    return response.text


get_page(PAGE_URL, CACHE_FILE)
