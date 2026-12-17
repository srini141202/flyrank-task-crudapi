import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup
from parser import parse_book
from models import make_record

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


def book_cache_name(url):
    # every book page ends in index.html, so use the folder name instead
    return "cache/book-" + url.split("/")[-2] + ".html"


def file_time(cache_file):
    seconds = Path(cache_file).stat().st_mtime
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


page_url = START_URL
all_links = []
source_of = {}
pages_done = 0

while page_url is not None and pages_done < MAX_PAGES:
    html = get_page(page_url, cache_name(page_url))
    links = get_book_links(html, page_url)
    all_links.extend(links)
    for link in links:
        source_of[link] = page_url
    pages_done += 1

    soup = BeautifulSoup(html, "html.parser")
    next_tag = soup.select_one("li.next a")
    if next_tag is None:
        page_url = None
    else:
        page_url = urljoin(page_url, next_tag["href"])

unique_urls = set(all_links)
print("catalogue_pages=" + str(pages_done), "discovered=" + str(len(all_links)), "unique_urls=" + str(len(unique_urls)))

records = []
for book_url in sorted(unique_urls):
    cache_file = book_cache_name(book_url)
    book_html = get_page(book_url, cache_file)
    records.append(parse_book(book_html, book_url, source_of[book_url], file_time(cache_file)))

print(json.dumps(records[0], indent=2, ensure_ascii=False))
print("detail_pages=" + str(len(records)))

good = {}
errors = []

for raw in records:
    try:
        book = make_record(raw)
    except ValueError as error:
        errors.append({"product_url": raw["product_url"], "reason": str(error)})
    else:
        good[book.product_url] = book.model_dump()

Path("output").mkdir(exist_ok=True)
Path("output/books.json").write_text(json.dumps(list(good.values()), indent=2, ensure_ascii=False), encoding="utf-8")
Path("output/errors.json").write_text(json.dumps(errors, indent=2, ensure_ascii=False), encoding="utf-8")
print("valid=" + str(len(good)), "invalid=" + str(len(errors)))