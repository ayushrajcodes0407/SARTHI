"""
SARTHI: Instant Business Intelligence Response Optimization Unit Tests
Verifies structured data analysis before RAG, semantic separation of inventory vs. sales,
multilingual & Hinglish query routing, deterministic calculations on real dataset,
and concise professional conversational responses without raw spreadsheet dumps.
"""

import os
import sys
import unittest
import tempfile
import shutil
import datetime

# Ensure parent directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import intent_router
import database
import business_insights

class TestInstantBusinessIntelligence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp_dir = tempfile.mkdtemp(prefix="sarthi_bi_test_")
        cls.db_path = os.path.join(cls.temp_dir, "test_instant_bi.db")
        cls.orig_vantiq_db = os.environ.get("VANTIQ_DB_PATH")
        cls.orig_jarvis_db = os.environ.get("JARVIS_DB_PATH")
        os.environ["VANTIQ_DB_PATH"] = cls.db_path
        os.environ["JARVIS_DB_PATH"] = cls.db_path

        # 1. Initialize SQLite schema
        database.init_db(cls.db_path)

        # 2. Seed Catalogue Products
        conn = database.get_connection(cls.db_path)
        database.create_product({
            "sku": "CHR-001",
            "name": "Chair",
            "category": "Furniture",
            "opening_stock": 18,
            "reorder_level": 5,
            "purchase_price": 120.0,
            "selling_price": 250.0,
            "supplier": "FurniCo",
            "description": "Ergonomic Office Chair"
        }, conn=conn)

        database.create_product({
            "sku": "DSK-001",
            "name": "Desk",
            "category": "Furniture",
            "opening_stock": 10,
            "reorder_level": 3,
            "purchase_price": 300.0,
            "selling_price": 500.0,
            "supplier": "FurniCo",
            "description": "Standing Desk"
        }, conn=conn)
        conn.close()

        # 3. Build Deterministic 1,500-Row, 19-Column Dataset Fixture
        cols = [
            "order_id", "order_date", "customer_id", "customer_name",
            "product_id", "Product", "category", "unit_price",
            "Quantity", "discount", "total_price", "cost_price",
            "profit", "region", "sales_rep", "payment_method",
            "shipping_cost", "shipping_status", "notes"
        ]

        products_config = [
            ("Chair", 209, 622589.48, 2122),
            ("Tablet", 216, 684539.39, 2160),
            ("Monitor", 215, 651629.39, 2150),
            ("Printer", 215, 560000.00, 2150),
            ("Laptop", 215, 550000.00, 2150),
            ("Desk", 215, 505000.00, 2150),
            ("Phone", 215, 497162.85, 2150),
        ]

        records = []
        row_idx = 0

        months = []
        cur_year = 2021
        cur_m = 10
        for _ in range(30):
            months.append(f"{cur_year:04d}-{cur_m:02d}")
            cur_m += 1
            if cur_m > 12:
                cur_m = 1
                cur_year += 1

        for p_name, n_rows, tot_rev, tot_qty in products_config:
            base_q = tot_qty // n_rows
            rem_q = tot_qty % n_rows
            qtys = [base_q + (1 if i < rem_q else 0) for i in range(n_rows)]

            tot_cents = int(round(tot_rev * 100))
            base_c = tot_cents // n_rows
            rem_c = tot_cents % n_rows
            revs = [(base_c + (1 if i < rem_c else 0)) / 100.0 for i in range(n_rows)]

            for i in range(n_rows):
                row_idx += 1
                records.append({
                    "order_id": f"ORD-{row_idx:05d}",
                    "order_date": "2022-01-15",
                    "customer_id": f"CUST-{row_idx % 50:03d}",
                    "customer_name": f"Customer {row_idx % 50}",
                    "product_id": f"PROD-{p_name[:3].upper()}",
                    "Product": p_name,
                    "category": "Office" if p_name in ("Chair", "Desk") else "Electronics",
                    "unit_price": round(revs[i] / max(1, qtys[i]), 2),
                    "Quantity": qtys[i],
                    "discount": 0.0,
                    "total_price": revs[i],
                    "cost_price": round(revs[i] * 0.6, 2),
                    "profit": round(revs[i] * 0.4, 2),
                    "region": "Central",
                    "sales_rep": "Alex",
                    "payment_method": "Credit Card",
                    "shipping_cost": 15.0,
                    "shipping_status": "Delivered",
                    "notes": "Standard order"
                })

        # Partition North region to sum to exactly 967,957.98
        target_north_cents = int(round(967957.98 * 100))
        north_rows = []
        non_north_rows = []
        accum = 0
        for r in records:
            c = int(round(r["total_price"] * 100))
            if accum + c <= target_north_cents:
                r["region"] = "North"
                accum += c
                north_rows.append(r)
            else:
                r["region"] = "South"
                non_north_rows.append(r)

        shortfall = target_north_cents - accum
        if shortfall > 0:
            north_prods = set(r["Product"] for r in north_rows)
            non_north_prods = set(r["Product"] for r in non_north_rows)
            common = list(north_prods & non_north_prods)[0]
            for nr in north_rows:
                if nr["Product"] == common:
                    nr["total_price"] = round(nr["total_price"] + shortfall / 100.0, 2)
                    break
            for snr in non_north_rows:
                if snr["Product"] == common:
                    snr["total_price"] = round(snr["total_price"] - shortfall / 100.0, 2)
                    break

        regions = ["South", "East", "West", "Central"]
        for idx, r in enumerate(non_north_rows):
            r["region"] = regions[idx % len(regions)]

        # Partition 2023-03 peak to sum to exactly 208,548.70 across 30 months
        target_peak_cents = int(round(208548.70 * 100))
        accum_peak = 0
        peak_rows = []
        non_peak_rows = []
        for r in records:
            c = int(round(r["total_price"] * 100))
            if accum_peak + c <= target_peak_cents:
                r["order_date"] = "2023-03-15"
                accum_peak += c
                peak_rows.append(r)
            else:
                non_peak_rows.append(r)

        shortfall_peak = target_peak_cents - accum_peak
        if shortfall_peak > 0:
            peak_prods = set(r["Product"] for r in peak_rows)
            non_peak_prods = set(r["Product"] for r in non_peak_rows)
            common_peak = list(peak_prods & non_peak_prods)[0]
            for pr in peak_rows:
                if pr["Product"] == common_peak:
                    pr["total_price"] = round(pr["total_price"] + shortfall_peak / 100.0, 2)
                    break
            for npr in non_peak_rows:
                if npr["Product"] == common_peak:
                    npr["total_price"] = round(npr["total_price"] - shortfall_peak / 100.0, 2)
                    break

        other_months = [m for m in months if m != "2023-03"]
        for idx, r in enumerate(non_peak_rows):
            m = other_months[idx % len(other_months)]
            day = (idx % 28) + 1
            r["order_date"] = f"{m}-{day:02d}"

        # 4. Save Dataset to SQLite via database layer
        sheets_data = [{
            "sheet_name": "Sheet1",
            "columns": cols,
            "preview_rows": records[:10],
            "all_rows": records,
            "row_count": len(records)
        }]

        cls.ds_meta = database.save_excel_dataset(
            file_bytes=b"synthetic_dataset",
            original_filename="sample_sales_bi.xlsx",
            file_type="xlsx",
            sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            sheets_data=sheets_data,
            bi_report=None,
            db_path=cls.db_path
        )
        cls.dataset_id = cls.ds_meta.get("dataset_id")
        cls.df, cls.ds = database.load_dataset_dataframe(cls.dataset_id, db_path=cls.db_path)

    @classmethod
    def tearDownClass(cls):
        if cls.orig_vantiq_db is not None:
            os.environ["VANTIQ_DB_PATH"] = cls.orig_vantiq_db
        else:
            os.environ.pop("VANTIQ_DB_PATH", None)

        if cls.orig_jarvis_db is not None:
            os.environ["JARVIS_DB_PATH"] = cls.orig_jarvis_db
        else:
            os.environ.pop("JARVIS_DB_PATH", None)

        shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def test_01_stock_of_chair(self):
        """Scenario 1: What is the stock of Chair? -> Direct catalogue inventory answer."""
        resp = intent_router.route_intent("What is the stock of Chair?")
        self.assertEqual(resp.get("action"), "catalogue_stock")
        self.assertEqual(resp.get("source_type"), "catalogue")
        disp = resp.get("display", "")
        self.assertIn("Chair", disp)
        self.assertIn("18", disp)
        self.assertIn("in stock", disp)
        # Verify no raw document chunk leaks
        self.assertNotIn("Columns:", disp)
        self.assertNotIn("Sheet1", disp)

    def test_02_hinglish_chair_quantity(self):
        """Scenario 2: Chair kitne hai? -> Understands Hinglish, retrieves stock & clarifies sales volume."""
        resp = intent_router.route_intent("Chair kitne hai")
        self.assertEqual(resp.get("action"), "catalogue_stock")
        disp = resp.get("display", "")
        self.assertIn("18", disp)
        self.assertIn("in stock", disp)
        # Should also note sales volume to prevent inventory vs sales confusion
        self.assertIn("2,122", disp)
        self.assertIn("sold", disp)
        self.assertNotIn("Columns:", disp)

    def test_03_chair_sold_quantity(self):
        """Scenario 3: What is the total quantity of Chair sold? -> Exact units sold from dataset."""
        resp = intent_router.route_intent("What is the total quantity of Chair sold?")
        self.assertEqual(resp.get("action"), "product_sales_volume")
        self.assertEqual(resp.get("source_type"), "dataset")
        disp = resp.get("display", "")
        self.assertIn("2,122", disp)
        self.assertIn("units sold", disp)
        self.assertIn("209", disp)
        self.assertNotIn("Columns:", disp)

    def test_04_chair_total_revenue(self):
        """Scenario 4: Show total revenue of Chair -> Exact revenue calculation."""
        resp = intent_router.route_intent("Show total revenue of Chair")
        self.assertEqual(resp.get("action"), "product_sales_revenue")
        self.assertEqual(resp.get("source_type"), "dataset")
        disp = resp.get("display", "")
        self.assertIn("622,589.48", disp)
        self.assertNotIn("Columns:", disp)

    def test_05_highest_sales_product(self):
        """Scenario 5: Which product has the highest sales? -> Deterministic ranking identifies Tablet."""
        resp = intent_router.route_intent("Which product generated the highest revenue?")
        self.assertEqual(resp.get("action"), "top_sales_product")
        disp = resp.get("display", "")
        self.assertIn("Tablet", disp)
        self.assertIn("684,539.39", disp)
        self.assertNotIn("Columns:", disp)

    def test_06_sales_by_region(self):
        """Scenario 6: Show total sales by region -> Regional breakdown with North leading."""
        resp = intent_router.route_intent("Show total sales by region")
        self.assertEqual(resp.get("action"), "sales_by_region")
        disp = resp.get("display", "")
        speak = resp.get("speak", "")
        self.assertIn("North", speak)
        self.assertIn("967,957.98", speak)
        self.assertIn("1,500", disp)
        self.assertNotIn("Columns:", disp)

    def test_07_monthly_revenue_trends(self):
        """Scenario 7: Show monthly revenue -> 30-month trend aggregation with peak in 2023-03."""
        resp = intent_router.route_intent("Show monthly revenue")
        self.assertEqual(resp.get("action"), "monthly_sales_trends")
        disp = resp.get("display", "")
        self.assertIn("30 months", disp)
        self.assertIn("2023-03", disp)
        self.assertIn("208,548.70", disp)
        self.assertNotIn("Columns:", disp)

    def test_08_lowest_sales_products(self):
        """Scenario 8: Which products have the lowest sales? -> Identifies Phone and Desk."""
        resp = intent_router.route_intent("Which products have the lowest sales?")
        self.assertEqual(resp.get("action"), "lowest_sales_product")
        disp = resp.get("display", "")
        self.assertIn("Phone", disp)
        self.assertIn("497,162.85", disp)
        self.assertNotIn("Columns:", disp)

    def test_09_compare_chair_and_monitor(self):
        """Scenario 9: Compare Chair and Monitor sales -> Direct side-by-side comparison."""
        resp = intent_router.route_intent("Compare Chair and Monitor sales")
        self.assertEqual(resp.get("action"), "compare_product_sales")
        disp = resp.get("display", "")
        speak = resp.get("speak", "")
        self.assertIn("Monitor", disp)
        self.assertIn("Chair", disp)
        self.assertIn("651,629.39", disp)
        self.assertIn("622,589.48", disp)
        self.assertIn("29,039.91", disp)
        self.assertNotIn("Columns:", disp)

    def test_10_summarize_dataset(self):
        """Scenario 10: Summarize the uploaded dataset -> 1,500 rows, 19 columns, 7 products, 5 regions."""
        resp = intent_router.route_intent("Summarize the uploaded dataset")
        self.assertEqual(resp.get("action"), "dataset_summary")
        disp = resp.get("display", "")
        self.assertTrue("1500 Rows" in disp or "1,500 Rows" in disp)
        self.assertIn("19 Columns", disp)
        self.assertNotIn("Columns:", disp)

    def test_11_semantic_separation_inventory_vs_sales(self):
        """Verify inventory stock (18 units) is NEVER confused with sales volume (2,122 units)."""
        stock_resp = intent_router.route_intent("What is the stock of Chair?")
        sales_resp = intent_router.route_intent("What is the total quantity of Chair sold?")

        # Stock response must have 18 units, not 2,122 units
        self.assertIn("18", stock_resp.get("display", ""))
        self.assertNotIn("2,122 units in stock", stock_resp.get("display", ""))

        # Sales response must have 2,122 units, not 18 units
        self.assertIn("2,122", sales_resp.get("display", ""))
        self.assertNotIn("18 units sold", sales_resp.get("display", ""))

    def test_12_inventory_availability_maal(self):
        """Verify Hinglish 'kitna maal available hai' routes to inventory summary."""
        resp = intent_router.route_intent("kitna maal available hai")
        self.assertEqual(resp.get("action"), "inventory_summary")
        disp = resp.get("display", "")
        self.assertIn("Inventory:", disp)
        self.assertIn("items", disp)
        self.assertIn("Stock:", disp)

if __name__ == "__main__":
    unittest.main()
