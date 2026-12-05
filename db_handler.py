from __future__ import annotations

import os
import random
from typing import Any

import pandas as pd
import pyodbc


class DatabaseHandler:
    def __init__(
        self,
        server: str | None = None,
        random_seed: int | None = 42,
    ):
        self.server = server or os.getenv("SQLSERVER", r".\SQLEXPRESS")
        self.driver = os.getenv(
            "SQLSERVER_DRIVER",
            "ODBC Driver 18 for SQL Server",
        )
        # A fixed seed makes generated discounts repeatable across runs.
        self.random_generator = random.Random(random_seed)

    def _connect(self, database: str = "master") -> pyodbc.Connection:
        connection_string = (
            f"DRIVER={{{self.driver}}};"
            f"SERVER={self.server};"
            f"DATABASE={database};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
        return pyodbc.connect(connection_string, timeout=10)

    def create_database_and_table(self) -> None:
        with self._connect("master") as connection:
            connection.autocommit = True
            cursor = connection.cursor()
            cursor.execute(
                """
                IF DB_ID(?) IS NULL
                    EXEC('CREATE DATABASE ProductDB')
                """,
                "ProductDB",
            )

        with self._connect("ProductDB") as connection:
            cursor = connection.cursor()
            cursor.execute(
                """
                IF OBJECT_ID('dbo.Products', 'U') IS NULL
                CREATE TABLE dbo.Products (
                    ProductID NVARCHAR(255) NOT NULL PRIMARY KEY,
                    ProductName NVARCHAR(500) NOT NULL,
                    Category NVARCHAR(200) NOT NULL,
                    Price FLOAT NULL,
                    Rating FLOAT NULL,
                    Discount FLOAT NULL
                )
                """
            )
            connection.commit()

    def insert_products(self, data: pd.DataFrame, limit: int = 1000) -> int:
        """Insert up to 1,000 products, generating sample discounts if absent."""
        rows: list[tuple[Any, ...]] = []

        for row in data.head(limit).itertuples(index=False):
            discount = (
                float(row.discount)
                if pd.notna(row.discount)
                else float(self.random_generator.randrange(0, 41, 5))
            )

            rows.append(
                (
                    str(row.product_id),
                    str(row.product_name)[:500],
                    str(row.category)[:200],
                    float(row.price) if pd.notna(row.price) else None,
                    float(row.rating) if pd.notna(row.rating) else None,
                    discount,
                )
            )

        sql = """
            IF NOT EXISTS (
                SELECT 1 FROM dbo.Products WHERE ProductID = ?
            )
            INSERT INTO dbo.Products
                (ProductID, ProductName, Category, Price, Rating, Discount)
            VALUES (?, ?, ?, ?, ?, ?)
        """

        with self._connect("ProductDB") as connection:
            cursor = connection.cursor()
            for row in rows:
                cursor.execute(sql, row[0], *row)
            connection.commit()

        return len(rows)

    def run_queries(self) -> dict[str, list[tuple]]:
        queries = {
            "all_records": "SELECT * FROM dbo.Products",
            "top_10_by_price": (
                "SELECT TOP 10 * FROM dbo.Products ORDER BY Price DESC"
            ),
            "category_counts": (
                "SELECT Category, COUNT(*) AS ProductCount "
                "FROM dbo.Products GROUP BY Category ORDER BY ProductCount DESC"
            ),
        }

        results: dict[str, list[tuple]] = {}
        with self._connect("ProductDB") as connection:
            cursor = connection.cursor()
            for name, query in queries.items():
                cursor.execute(query)
                results[name] = cursor.fetchall()

        return results