# The Polite Scraper

A small scraping pipeline for Books to Scrape (FlyRank Backend Track, W5; PDF assignment label A9).

## Target classification

- **Site:** Books to Scrape. (address: https://books.toscrape.com/)
- **Why this site:** On toscrape.com the owner describes Books to Scrape as a safe place for beginners learning web scraping and for developers validating their scraping technologies.
- **How much:** only the first 3 catalogue pages, which link to 60 book pages.
- **Data collected:** for each book I collect the title, product_url, price_text, and availability_text and the other keys such as rating_text, description, source_page, fetched_at.
- **robots.txt result:** I requested https://books.toscrape.com/robots.txt once on 17 December 2026. The server answered 404 not found, which means the file is missing. This does not mean Books to Scrape has given permission, because a missing file is not permission, so my permission comes from the toscrape.com home page.
- **Why this is appropriate:** It is appropriate because the site's owner invites scraping, it is a practice sandbox, and I collect three catalogue pages only.

I will not reuse this code on another site without checking its rules and terms first.

## Run

```bash
git clone https://github.com/srini141202/flyrank-task-crudapi.git
cd flyrank-task-crudapi/scraper
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python src/main.py
```

Run it from the `scraper/` folder: the `cache/` and `output/` folders are created there.

A first run on an empty cache makes about 63 requests (3 catalogue pages and 60 book pages) with a 1 second wait before each one, so it takes roughly 2 minutes. A rerun reads everything from `cache/` and makes no requests.

Files written by a run:

| File | Contents |
|---|---|
| `output/books.json` | the 60 valid, unique book records |
| `output/errors.json` | records that failed validation, each with a reason (an empty list when all are valid) |
| `output/run-report.json` | counts, failures and duration for the run |
| `cache/` | the downloaded HTML pages (not committed) |

`output/errors.json` is where I chose to put the error records; the assignment names the file but not its folder.

The repository contains `output/books.json` as a sample from a real run. Running the scraper overwrites it.

## Language and install

Python lane: Requests (HTTP), Beautiful Soup (HTML parsing), Pydantic (schema validation) and the built-in `json` module. Versions are pinned in `requirements.txt`. It was written and tested with Python 3.13; I have not tested other Python versions.

## Record schema

Every record in `books.json` has these fields (defined in `src/models.py`):

| Field | Type | Notes |
|---|---|---|
| `title` | text | required |
| `product_url` | text | required, absolute, must start with `https://`; the record's identity |
| `price_text` | text | required, the price exactly as shown, for example `£51.77` |
| `price_gbp` | number | required, `price_text` converted to a number, for example `51.77` |
| `availability_text` | text | required, for example `In stock (22 available)` |
| `rating_text` | text | required, for example `Three` |
| `description` | text or null | optional; `null` when the page has none |
| `source_page` | text | required, the catalogue page where the link was found; must start with `https://` |
| `fetched_at` | text | required, UTC time the page was downloaded; for a cached page, the time the cache file was written |

A record that fails the schema goes to `errors.json` with the reason and never reaches `books.json`. Running twice gives the same 60 records, because records are keyed by `product_url` and the output files are rewritten on every run.

## Politeness rules

- **User-agent:** every request says who I am: `FlyRankInternship-A9/1.0 (+https://github.com/srini141202/flyrank-task-crudapi)`.
- **Delay:** at least 1 second before every real request (the assignment's minimum is 0.5 seconds). Pages read from the cache are not delayed, because they never leave my computer.
- **Timeout:** each request gives up after 10 seconds.
- **Status check:** only a `200` is accepted as a page. Anything else is a failed page.
- **Cache:** every downloaded page is saved to `cache/` and read from there afterwards, so reruns send no requests.
- **Retries:** a timeout or a `5xx` answer is retried once. A `404` or `403` is never retried.
- **Scope:** only the first 3 catalogue pages and the 60 books they link to.

## Sample run report

A real run on an empty cache (2026-12-18), as written to `output/run-report.json`:

```json
{
  "start_time": "2026-12-18T00:09:22Z",
  "duration_seconds": 100.5,
  "pages_fetched": 63,
  "cache_hits": 0,
  "valid_records": 60,
  "invalid_records": 0,
  "failed_pages": 0,
  "failures": []
}
```

A run with one made-up book address added to the list on purpose finished, kept all 60 good records, and reported `failed_pages: 1` with the reason `status 404`.

## Why no browser

The data is already in the HTML that the server sends, so a browser would only add cost.

## Limitation

If fetching one of the three catalogue pages fails with an unexpected error such as a connection error (for example, no internet and an empty cache), the run stops without writing a report. A failed book page is handled and reported, and a catalogue page that answers with an error status or times out is recorded and stops the crawl, but a connection error on a catalogue page is not caught. There is also no backoff or `Retry-After` handling, only one plain retry. Finally, `fetched_at` for a cached page is read from the cache file's modification time, so copying or restoring the `cache/` folder changes it to the time of the copy.

## Ethics note

If a site has an official API, I use that instead of scraping its pages. I never bypass a login, a paywall or a block. I only collect what I need.
