from typing import Optional
from pydantic import BaseModel, field_validator


class Book(BaseModel):
    title: str
    product_url: str
    price_text: str
    price_gbp: float
    availability_text: str
    rating_text: str
    description: Optional[str] = None
    source_page: str
    fetched_at: str

    @field_validator("product_url", "source_page")
    @classmethod
    def url_must_be_https(cls, value):
        if not value.startswith("https://"):
            raise ValueError("url must start with https://")
        return value


def price_to_number(price_text):
    return float(price_text.replace("£", ""))


def make_record(raw):
    record = dict(raw)
    record["price_gbp"] = price_to_number(raw["price_text"])
    return Book(**record)
