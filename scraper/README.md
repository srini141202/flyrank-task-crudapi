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

<!-- Added in Stage 6 -->
