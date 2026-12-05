from __future__ import annotations

import csv
import logging
import re
import time
from typing import Any
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


class Scraper:
    """Scrape books from selected Books to Scrape categories."""

    BASE_URL = "https://books.toscrape.com/"
    CATEGORIES_URL = urljoin(BASE_URL, "catalogue/category/books/")

    # Seven categories available on Books to Scrape.
    CATEGORIES = [
        "fiction_10",
        "mystery_3",
        "historical-fiction_4",
        "romance_8",
        "science-fiction_16",
        "travel_2",
        "food-and-drink_33",
    ]

    FIELDNAMES = [
        "product_id",
        "product_name",
        "category",
        "price",
        "discount",
        "rating",
        "number_of_reviews",
        "availability",
        "product_url",
    ]

    RATING_MAP = {
        "One": 1,
        "Two": 2,
        "Three": 3,
        "Four": 4,
        "Five": 5,
    }

    def __init__(self, delay_seconds: float = 0.25, timeout: int = 20):
        self.delay_seconds = delay_seconds
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": "StudentProductInsightsProject/1.0"}
        )

    def fetch(self, url: str) -> BeautifulSoup:
        """Download a page and parse its HTML."""
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return BeautifulSoup(response.text, "html.parser")

    @staticmethod
    def _slug_to_category(slug: str) -> str:
        """Turn 'science-fiction_16' into 'Science Fiction'."""
        name = re.sub(r"_\d+$", "", slug)
        return name.replace("-", " ").title()

    @staticmethod
    def _price_to_float(text: str) -> float | None:
        match = re.search(r"[\d.]+", text.replace(",", ""))
        return float(match.group()) if match else None

    @classmethod
    def _rating_from_class(cls, classes: list[str]) -> float | None:
        for word, rating in cls.RATING_MAP.items():
            if word in classes:
                return float(rating)
        return None

    @staticmethod
    def _product_id(product_url: str) -> str:
        """
        Extract the source ID from URLs like:
        .../book-title_1000/index.html
        """
        match = re.search(r"_(\d+)/index\.html$", product_url)
        if match:
            return match.group(1)

        # Use the full URL as a unique fallback.
        return product_url

    def _category_url(self, category_slug: str) -> str:
        return urljoin(
            self.CATEGORIES_URL,
            f"{category_slug}/index.html",
        )

    def parse_page(
        self,
        soup: BeautifulSoup,
        page_url: str,
        category_name: str,
    ) -> tuple[list[dict[str, Any]], str | None]:
        """Extract books and the next-page URL from one category listing."""
        products: list[dict[str, Any]] = []

        for card in soup.select("article.product_pod"):
            link = card.select_one("h3 a")
            if not link:
                continue

            product_url = urljoin(page_url, link.get("href", ""))
            title = link.get("title") or link.get_text(" ", strip=True)

            price_node = card.select_one(".price_color")
            stock_node = card.select_one(".availability")
            rating_node = card.select_one(".star-rating")

            products.append(
                {
                    "product_id": self._product_id(product_url),
                    "product_name": title.strip(),
                    "category": category_name,
                    "price": self._price_to_float(
                        price_node.get_text(strip=True) if price_node else ""
                    ),
                    # The listing pages don't provide discount or review count.
                    "discount": None,
                    "rating": (
                        self._rating_from_class(rating_node.get("class", []))
                        if rating_node
                        else None
                    ),
                    "number_of_reviews": None,
                    "availability": (
                        stock_node.get_text(" ", strip=True)
                        if stock_node
                        else "Unknown"
                    ),
                    "product_url": product_url,
                }
            )

        next_link = soup.select_one("li.next a")
        next_url = (
            urljoin(page_url, next_link.get("href", ""))
            if next_link
            else None
        )

        return products, next_url

    def scrape(self, minimum_products: int = 1000) -> list[dict[str, Any]]:
        """
        Visit the selected categories, collecting up to the requested number
        of unique books. A book listed in multiple categories is kept once.
        """
        products_by_id: dict[str, dict[str, Any]] = {}

        for category_slug in self.CATEGORIES:
            category_name = self._slug_to_category(category_slug)
            next_url: str | None = self._category_url(category_slug)
            visited_urls: set[str] = set()

            while next_url and len(products_by_id) < minimum_products:
                if next_url in visited_urls:
                    logging.warning("Pagination loop detected at %s", next_url)
                    break

                visited_urls.add(next_url)
                soup = self.fetch(next_url)
                page_products, next_url = self.parse_page(
                    soup,
                    next_url,
                    category_name,
                )

                for product in page_products:
                    product_id = product["product_id"]
                    # Keep the first category encountered for each unique book.
                    products_by_id.setdefault(product_id, product)

                if self.delay_seconds:
                    time.sleep(self.delay_seconds)

            if len(products_by_id) >= minimum_products:
                break

        results = list(products_by_id.values())[:minimum_products]
        logging.info(
            "Collected %d unique books across %d selected categories",
            len(results),
            len(self.CATEGORIES),
        )
        return results

    def save_csv(
        self,
        rows: list[dict[str, Any]],
        output_path: str = "raw_products.csv",
    ) -> None:
        """Save product records to CSV."""
        with open(output_path, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=self.FIELDNAMES)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    scraper = Scraper()
    products = scraper.scrape(minimum_products=1000)
    scraper.save_csv(products, "raw_products.csv")

    print(f"Saved {len(products)} unique products to raw_products.csv")
    print(f"Categories found: {sorted({row['category'] for row in products})}")
    print(f"Unique IDs: {len({row['product_id'] for row in products})}")