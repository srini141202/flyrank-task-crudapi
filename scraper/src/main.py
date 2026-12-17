import time
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
DELAY_SECONDS = 1.0  # the PDF's minimum is 0.5 s; 1 s is a safe margin
MAX_PAGES = 3
USER_AGENT = "FlyRankInternship-A9/1.0 (+https://github.com/srini141202/flyrank-task-crudapi)"
TIMEOUT_SECONDS = 10


def get_page(url, cache_file):
    path = Path(cache_file)
    if path.exists():
        print("CACHE HIT", len(path.read_text(encoding="utf-8")), "characters")
        return path.read_text(encoding="utf-8")

    time.sleep(DELAY_SECONDS)
    response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT_SECONDS)
    if response.status_code != 200:
        print("FAILED, status", response.status_code)
        return None

    response.encoding = "utf-8"  # the page declares UTF-8; requests would guess ISO-8859-1
    path.parent.mkdir(exist_ok=True)
    path.write_text(response.text, encoding="utf-8")
    print("FETCH", len(response.text), "characters")
    return response.text


def get_book_links(html, page_url):
    soup = BeautifulSoup(html, "html.parser")
    links = []
    for tag in soup.select("article.product_pod h3 a"):
        href = tag["href"]
        links.append(urljoin(page_url, href))
    return links


def cache_name(url):
    return "cache/catalogue-" + url.split("/")[-1]


page_url = START_URL
all_links = []
pages_done = 0

while page_url is not None and pages_done < MAX_PAGES:
    html = get_page(page_url, cache_name(page_url))
    all_links.extend(get_book_links(html, page_url))
    pages_done += 1

    soup = BeautifulSoup(html, "html.parser")
    next_tag = soup.select_one("li.next a")
    if next_tag is None:
        page_url = None
    else:
        page_url = urljoin(page_url, next_tag["href"])

unique_urls = set(all_links)
print("catalogue_pages=" + str(pages_done), "discovered=" + str(len(all_links)), "unique_urls=" + str(len(unique_urls)))
