from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def safe_float(value: Any) -> float:
    """Convert a value to float; return NaN for missing or invalid values."""
    try:
        if pd.isna(value):
            return math.nan
        if isinstance(value, str):
            value = value.replace("$", "").replace("£", "").replace(",", "").strip()
            value = value.replace("%", "")
        return float(value)
    except (TypeError, ValueError):
        return math.nan


def discounted_price(price: float, discount_percent: float) -> float:
    if pd.isna(price):
        return math.nan
    discount = 0.0 if pd.isna(discount_percent) else discount_percent
    return max(0.0, price * (1 - discount / 100))


class DataProcessor:
    CURRENCY_RATE_USD_TO_EUR = 0.92

    def __init__(self, raw_path: str = "raw_products.csv"):
        self.raw_path = raw_path
        self.data: pd.DataFrame | None = None

    def load(self) -> pd.DataFrame:
        self.data = pd.read_csv(self.raw_path, dtype={"product_id": "string"})
        return self.data

    def clean(self) -> pd.DataFrame:
        if self.data is None:
            self.load()

        assert self.data is not None
        df = self.data.copy()

        required = [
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
        for column in required:
            if column not in df:
                df[column] = pd.NA

        df["product_id"] = df["product_id"].astype("string").str.strip()
        df["product_name"] = (
            df["product_name"]
            .fillna("")
            .astype(str)
            .str.strip()
            .str.replace(r"\s+", " ", regex=True)
        )
        # List comprehension demonstrates cleaned name generation.
        cleaned_names = [name.title() for name in df["product_name"].tolist()]
        df["product_name"] = cleaned_names

        df["category"] = (
            df["category"].fillna("Uncategorized").astype(str).str.strip().str.title()
        )
        df["availability"] = (
            df["availability"].fillna("Unknown").astype(str).str.strip()
        )

        for column in ["price", "discount", "rating", "number_of_reviews"]:
            df[column] = df[column].map(safe_float)

        df = df.drop_duplicates(subset=["product_id"], keep="first")
        df = df[df["product_id"].notna() & (df["product_id"].str.len() > 0)]
        df = df[df["product_name"].str.len() > 0]
        df["discount"] = df["discount"].fillna(0.0)
        df["number_of_reviews"] = df["number_of_reviews"].fillna(0).astype(int)
        df["price"] = df["price"].fillna(df["price"].median())
        if df["price"].isna().all():
            df["price"] = 0.0
        df["rating"] = df["rating"].fillna(df["rating"].median())
        if df["rating"].isna().all():
            df["rating"] = 0.0

        df["final_price"] = np.maximum(
            0, df["price"].to_numpy(dtype=float) * (1 - df["discount"].to_numpy(dtype=float) / 100)
        )
        df["total_estimated_revenue"] = (
            df["final_price"] * df["number_of_reviews"]
        )
        df["average_score"] = df["rating"].apply(
            lambda value: round(float(value), 2) if pd.notna(value) else 0.0
        )
        df["price_eur"] = df["price"].to_numpy(dtype=float) * self.CURRENCY_RATE_USD_TO_EUR
        df["price_band"] = df["price"].apply(self._price_band)
        df["rating_level"] = df["rating"].apply(self._rating_level)

        average_reviews = df["number_of_reviews"].mean()
        df["hot_pick"] = (
            df["rating_level"].isin(["Good", "Excellent"])
            & (df["number_of_reviews"] > average_reviews)
        )

        self.data = df.reset_index(drop=True)
        return self.data

    @staticmethod
    def _price_band(price: float) -> str:
        if price < 20:
            return "Low"
        if price < 50:
            return "Medium"
        return "High"

    @staticmethod
    def _rating_level(rating: float) -> str:
        if rating < 2:
            return "Poor"
        if rating < 3:
            return "Average"
        if rating < 4:
            return "Good"
        return "Excellent"

    def product_structures(self) -> dict[str, Any]:
        if self.data is None:
            self.clean()
        assert self.data is not None
        df = self.data

        products = {
            row.product_id: (
                row.product_name,
                row.category,
                float(row.price),
                float(row.rating),
            )
            for row in df.itertuples(index=False)
        }
        tuples = [
            (row.product_id, row.product_name, row.category, row.price, row.rating)
            for row in df.itertuples(index=False)
        ]
        category_counts = df["category"].value_counts().to_dict()
        category_prices = df.groupby("category")["price"].apply(list).to_dict()
        return {
            "product_dictionary": products,
            "product_tuples": tuples,
            "category_counts": category_counts,
            "category_prices": category_prices,
        }

    def save(self, output_path: str = "clean_products.csv") -> None:
        if self.data is None:
            self.clean()
        assert self.data is not None
        self.data.to_csv(output_path, index=False)