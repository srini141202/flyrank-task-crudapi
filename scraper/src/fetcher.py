import time
from pathlib import Path
import requests

USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/srini141202/flyrank-task-crudapi)"
TIMEOUT_SECONDS = 10
DELAY_SECONDS = 1.0  # the PDF's minimum is 0.5 s; 1 s is a safe margin

stats = {"fetched": 0, "cache_hits": 0, "failed_pages": []}


def get_page(url, cache_file):
    path = Path(cache_file)
    if path.exists():
        stats["cache_hits"] += 1
        print("CACHE HIT", url)
        return path.read_text(encoding="utf-8")

    for attempt in range(2):
        time.sleep(DELAY_SECONDS)
        try:
            response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS)
        except requests.exceptions.Timeout:
            reason = "timeout"
        else:
            if response.status_code == 200:
                response.encoding = "utf-8"  # the page declares UTF-8; requests would guess ISO-8859-1
                path.parent.mkdir(exist_ok=True)
                path.write_text(response.text, encoding="utf-8")
                stats["fetched"] += 1
                print("FETCH", url)
                return response.text
            reason = "status " + str(response.status_code)
            if response.status_code < 500:
                break
        if attempt == 0:
            print("RETRY", url, reason)

    stats["failed_pages"].append({"url": url, "reason": reason})
    print("FAILED", url, reason)
    return None
