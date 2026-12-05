from __future__ import annotations

import math
import statistics
from pathlib import Path
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import plotly.express as px


class AnalyzerVisualizer:
    CHART_DIR = Path("charts")

    def __init__(self, data: pd.DataFrame):
        self.data = data.copy()
        self.CHART_DIR.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def summary_statistics(values: list[float]) -> dict[str, float]:
        clean = [float(value) for value in values if pd.notna(value)]
        if not clean:
            return {"mean": 0.0, "stdev": 0.0}
        return {
            "mean": statistics.mean(clean),
            "stdev": statistics.stdev(clean) if len(clean) > 1 else 0.0,
        }

    def category_summary(self) -> pd.DataFrame:
        return (
            self.data.groupby("category", dropna=False)
            .agg(
                total_products=("product_id", "count"),
                average_price=("price", "mean"),
                median_rating=("rating", "median"),
                estimated_revenue=("total_estimated_revenue", "sum"),
            )
            .reset_index()
        )

    def top_products(self) -> pd.DataFrame:
        return self.data.sort_values(
            ["rating", "number_of_reviews", "price"],
            ascending=[False, False, False],
        ).head(10)

    def create_charts(self) -> None:
        category = self.category_summary()

        plt.figure(figsize=(10, 6))
        plt.bar(category["category"], category["average_price"], color="steelblue")
        plt.title("Average Product Price by Category")
        plt.xlabel("Category")
        plt.ylabel("Average Price")
        plt.xticks(rotation=30, ha="right")
        plt.tight_layout()
        plt.savefig(self.CHART_DIR / "average_price_by_category.png", dpi=150)
        plt.close()

        plt.figure(figsize=(8, 5))
        plt.hist(self.data["rating"].dropna(), bins=5, color="darkorange", edgecolor="black")
        plt.title("Distribution of Product Ratings")
        plt.xlabel("Rating")
        plt.ylabel("Number of Products")
        plt.tight_layout()
        plt.savefig(self.CHART_DIR / "rating_histogram.png", dpi=150)
        plt.close()

        figure = px.scatter(
            self.data,
            x="price",
            y="rating",
            color="category",
            hover_name="product_name",
            hover_data=["discount", "number_of_reviews"],
            title="Product Price vs Rating",
        )
        figure.write_html(self.CHART_DIR / "price_vs_rating.html")

    def write_report(self, output_path: str = "analysis_summary.txt") -> None:
        df = self.data
        category = self.category_summary()
        price_stats = self.summary_statistics(df["price"].tolist())
        rating_stats = self.summary_statistics(df["rating"].tolist())
        hot_picks = df[df["hot_pick"]]

        lines = [
            "PRODUCT INSIGHTS ANALYSIS SUMMARY",
            "=" * 36,
            f"Products analyzed: {len(df)}",
            f"Categories: {df['category'].nunique()}",
            f"Average price: {price_stats['mean']:.2f}",
            f"Price standard deviation: {price_stats['stdev']:.2f}",
            f"Average rating: {rating_stats['mean']:.2f}",
            f"Rating standard deviation: {rating_stats['stdev']:.2f}",
            f"Average estimated revenue proxy: {df['total_estimated_revenue'].mean():.2f}",
            f"Hot picks: {len(hot_picks)}",
            "",
            "Category summary:",
            category.to_string(index=False),
            "",
            "Top products:",
            self.top_products()[
                ["product_name", "category", "price", "rating", "number_of_reviews"]
            ].to_string(index=False),
        ]

        # math module use for rounding to a currency-like two decimals.
        lines.append(f"\nRounded total listed prices: {math.floor(df['price'].sum() * 100) / 100:.2f}")
        with open(output_path, "w", encoding="utf-8") as file:
            file.write("\n".join(lines))