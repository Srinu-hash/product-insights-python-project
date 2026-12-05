from __future__ import annotations

import logging

from analyzer import AnalyzerVisualizer
from db_handler import DatabaseHandler
from processor import DataProcessor
from scraper import Scraper


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    scraper = Scraper()
    raw_rows = scraper.scrape(minimum_products=1000)
    scraper.save_csv(raw_rows, "raw_products.csv")
    print(f"Scraped {len(raw_rows)} products.")

    processor = DataProcessor("raw_products.csv")
    cleaned = processor.clean()
    processor.save("clean_products.csv")
    structures = processor.product_structures()
    print(f"Unique product dictionary entries: {len(structures['product_dictionary'])}")
    print(f"Category counts: {structures['category_counts']}")

    # List comprehension for combined conditions and top-rated products.
    qualifying = [
        row
        for row in cleaned.to_dict("records")
        if row["rating"] > 4 and row["discount"] > 10
    ]
    top_by_price = [
        row["product_name"]
        for row in cleaned.nlargest(10, "price").to_dict("records")
    ]
    print(f"Products with rating > 4 and discount > 10%: {len(qualifying)}")
    print(f"Top 10 by price: {top_by_price}")

    # A while loop to display high-performing products.
    high_performers = cleaned[cleaned["hot_pick"]].head(10).to_dict("records")
    index = 0
    while index < len(high_performers):
        product = high_performers[index]
        print(
            f"Hot pick: {product['product_name']} "
            f"(rating {product['rating']}, reviews {product['number_of_reviews']})"
        )
        index += 1

    analyzer = AnalyzerVisualizer(cleaned)
    analyzer.create_charts()
    analyzer.write_report("analysis_summary.txt")

    database = DatabaseHandler()
    database.create_database_and_table()
    inserted = database.insert_products(cleaned, limit=1000)
    query_results = database.run_queries()
    print(f"Inserted or already present in SQL Server: {inserted} records.")
    print(f"SQL category counts: {query_results['category_counts']}")


if __name__ == "__main__":
    main()