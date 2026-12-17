from bs4 import BeautifulSoup


def text_or_none(soup, selector):
    tag = soup.select_one(selector)
    if tag is None:
        return None
    return tag.get_text(strip=True)


def parse_book(html, product_url, source_page, fetched_at):
    soup = BeautifulSoup(html, "html.parser")
    rating_tag = soup.select_one("article.product_page p.star-rating")
    return {
        "title": text_or_none(soup, "article.product_page h1"),
        "product_url": product_url,
        "price_text": text_or_none(soup, "article.product_page p.price_color"),
        "availability_text": text_or_none(soup, "article.product_page p.availability"),
        "rating_text": rating_tag["class"][1],
        "description": text_or_none(soup, "#product_description + p"),
        "source_page": source_page,
        "fetched_at": fetched_at,
    }
