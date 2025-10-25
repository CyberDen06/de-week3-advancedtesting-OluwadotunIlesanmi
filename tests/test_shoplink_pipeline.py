import pytest
from order_pipeline.validator import ShoplinkValidator

@pytest.fixture
def validator():            # Validator Test
    return ShoplinkValidator(min_qty=1.0, min_price=0.1, min_total=0.1)

def test_valid_record_passes(validator):
    record = {
        "order_id": "ORD001",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Mouse",
        "payment_status": "paid",
        "quantity": "2",
        "price": "10",
        "total": "20"
    }
    result = validator.validate_record(record)
    assert result is not None
    assert result.item == "mouse"
    assert result.total == 20.0

def test_missing_required_field_fails(validator):
    record = {
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Mouse",
        "payment_status": "paid"
    }
    assert validator.validate_record(record) is None

def test_invalid_order_id_format(validator):
    record = {
        "order_id": "123ORD",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Mouse",
        "payment_status": "paid",
        "quantity": 1,
        "price": 10,
        "total": 10
    }
    assert validator.validate_record(record) is None

def test_invalid_timestamp_format(validator):
    record = {
        "order_id": "ORD002",
        "timestamp": "01-10-2025 10:00",  # unsupported format
        "item": "Mouse",
        "payment_status": "paid",
        "quantity": 1,
        "price": 10,
        "total": 10
    }
    assert validator.validate_record(record) is None

def test_negative_values_rejected(validator):
    record = {
        "order_id": "ORD003",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Mouse",
        "payment_status": "paid",
        "quantity": -1,
        "price": 10,
        "total": -10
    }
    assert validator.validate_record(record) is None

def test_missing_numeric_field_computed(validator):
    record = {
        "order_id": "ORD004",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Mouse",
        "payment_status": "paid",
        "quantity": 2,
        "price": 10
        # total missing
    }
    result = validator.validate_record(record)
    assert result.total == 20.0

def test_invalid_payment_status(validator):
    record = {
        "order_id": "ORD005",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Mouse",
        "payment_status": "unknown",
        "quantity": 1,
        "price": 10,
        "total": 10
    }
    assert validator.validate_record(record) is None

def test_clean_numeric_string_with_symbols(validator):
    assert validator.clean_numeric("₦1,200.50") == 1200.50
    assert validator.clean_numeric("USD 99.99") == 99.99
    assert validator.clean_numeric("abc") is None

def test_clean_numeric_none_input(validator):
    assert validator.clean_numeric(None) is None

def test_clean_numeric_invalid_input(validator):
    assert validator.clean_numeric("5,0000usd") is not 50000


def test_item_field_lowercased(validator):
    record = {
        "order_id": "ORD006",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "KEYBOARD",
        "payment_status": "paid",
        "quantity": 1,
        "price": 50,
        "total": 50
    }
    result = validator.validate_record(record)
    assert result.item == "keyboard" 

def test_zero_quantity_rejected(validator):
    record = {
        "order_id": "ORD007",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Monitor",
        "payment_status": "paid",
        "quantity": 0,
        "price": 150,
        "total": 0
    }
    assert validator.validate_record(record) is None

def test_zero_price_rejected(validator):
    record = {
        "order_id": "ORD008",
        "timestamp": "2025-10-01T10:00:00Z",
        "item": "Monitor",
        "payment_status": "paid",
        "quantity": 1,
        "price": 0,
        "total": 0
    }
    assert validator.validate_record(record) is None

# Transformer Test. 
def test_transformer_removes_duplicates():
    from order_pipeline.transformer import ShoplinkTransformer
    from order_pipeline.reader import ShoplinkReader as ShoplinkOrder
    transformer = ShoplinkTransformer()
    records = [ 
        ShoplinkOrder("ORD001", "2025-10-01T10:00:00Z", "Mouse", 2, 10.0, 20.0, "paid"),
        ShoplinkOrder("ORD001", "2025-10-01T10:00:00Z", "Mouse", 3, 10.0, 30.0, "paid"),  
        ShoplinkOrder("ORD002", "2025-10-01T11:00:00Z", "Keyboard", 1, 50.0, 50.0, "paid")
    ]
    result = transformer.transform(records)
    assert len(result) == 2
    assert any(r["item"] == "mouse" for r in result)
    assert any(r["item"] == "keyboard" for r in result)

def test_transform_rounds_values():
    transformer = ShoplinkValidator()
    records = [
        ShoplinkValidator("ORD003", "2025-10-01T12:00:00Z", "webcam", "paid", 1.234, 29.999, 37.001)
    ]
    result = transformer.transform(records)
    assert result[0]["quantity"] == 1.23
    assert result[0]["price"] == 30.0
    assert result[0]["total"] == 37.0

def test_transform_normalizes_item_name():
    transformer = ShoplinkValidator()
    records = [
        ShoplinkValidator("ORD004", "2025-10-01T13:00:00Z", "  Mouse Pad  ", "paid", 1, 5, 5)
    ]
    result = transformer.transform(records)
    assert result[0]["item"] == "mouse pad"

# Test Analyzer

from datetime import datetime
from collections import defaultdict, Counter
from typing import List, Dict, Any
from statistics import mean, stdev
import logging

logger = logging.getLogger(__name__)


class ShoplinkAnalyzer:
    def __init__(self):
        pass


    def aggregate_by_item(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        grouped = defaultdict(list)
        for r in records:
            grouped[r["item"]].append(r)

        summary = []
        for item, rows in grouped.items():
            total_qty = sum(r["quantity"] for r in rows)
            total_revenue = sum(r["total"] for r in rows)
            avg_price = mean(r["price"] for r in rows)
            price_std = stdev([r["price"] for r in rows]) if len(rows) > 1 else 0.0

            summary.append({
                "item": item,
                "total_quantity": round(total_qty, 2),
                "total_revenue": round(total_revenue, 2),
                "average_price": round(avg_price, 2),
                "price_std_dev": round(price_std, 2),
                "orders": len(rows)
            })

        logger.info("Aggregated sales by item")
        return sorted(summary, key=lambda x: x["total_revenue"], reverse=True)



    def aggregate_by_status(self, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        status_group = defaultdict(list)
        for r in records:
            status_group[r["payment_status"]].append(r)

        summary = []
        for status, rows in status_group.items():
            total = sum(r["total"] for r in rows)
            summary.append({
                "payment_status": status,
                "total_orders": len(rows),
                "total_value": round(total, 2)
            })

        logger.info("Aggregated by payment status")
        return summary



    def top_sellers(self, records: List[Dict[str, Any]], by: str = "quantity", top_n: int = 5) -> List[Dict[str, Any]]:
        grouped = defaultdict(lambda: {"quantity": 0.0, "total": 0.0})
        for r in records:
            grouped[r["item"]]["quantity"] += r["quantity"]
            grouped[r["item"]]["total"] += r["total"]

        sorted_items = sorted(grouped.items(), key=lambda x: x[1][by], reverse=True)
        return [
            {
                "item": item,
                "total_quantity": round(data["quantity"], 2),
                "total_revenue": round(data["total"], 2)
            }
            for item, data in sorted_items[:top_n]
        ]



    def detect_price_anomalies(self, records: List[Dict[str, Any]], threshold: float = 0.25) -> List[Dict[str, Any]]:
        grouped = defaultdict(list)
        for r in records:
            grouped[r["item"]].append(r["price"])

        anomalies = []
        for item, prices in grouped.items():
            if len(prices) < 2:
                continue
            _mean = mean(prices)
            _stdev = stdev(prices)
            if _mean > 0 and (_stdev / _mean) > threshold:
                anomalies.append({
                    "item": item,
                    "average_price": round(_mean, 2),
                    "price_std_dev": round(_stdev, 2),
                    "coefficient_of_variation": round(_stdev / _mean, 2),
                    "samples": len(prices)
                })

        logger.info("Detected price anomalies")
        return anomalies



    def sales_by_day(self, records: List[Dict[str, Any]]) -> Dict[str, float]:
        daily_sales = defaultdict(float)
        for r in records:
            try:
                dt = datetime.strptime(r["timestamp"], "%Y-%m-%dT%H:%M:00Z")
                day = dt.strftime("%Y-%m-%d")
                daily_sales[day] += r["total"]
            except Exception:
                continue
        logger.info("Computed sales by day")
        return dict(sorted(daily_sales.items()))



    def sales_by_hour(self, records: List[Dict[str, Any]]) -> Dict[int, float]:
        hourly_sales = defaultdict(float)
        for r in records:
            try:
                dt = datetime.strptime(r["timestamp"], "%Y-%m-%dT%H:%M:00Z")
                hour = dt.hour
                hourly_sales[hour] += r["total"]
            except Exception:
                continue
        logger.info("Computed sales by hour")
        return dict(sorted(hourly_sales.items()))



    def refund_loss(self, records: List[Dict[str, Any]]) -> float:
        loss = sum(r["total"] for r in records if r["payment_status"] == "refunded")
        logger.info("Calculated refund loss")
        return round(loss, 2)



    def conversion_rate(self, records: List[Dict[str, Any]]) -> float:
        paid = sum(1 for r in records if r["payment_status"] == "paid")
        total = len(records)
        rate = (paid / total) * 100 if total > 0 else 0.0
        logger.info("Calculated conversion rate")
        return round(rate, 2)



    def item_frequency(self, records: List[Dict[str, Any]]) -> Dict[str, int]:
        counter = Counter(r["item"] for r in records)
        logger.info("Computed item frequency")
        return dict(counter)



    def average_order_value(self, records: List[Dict[str, Any]]) -> float:
        if not records:
            return 0.0
        avg = mean(r["total"] for r in records)
        logger.info("Calculated average order value")
        return round(avg, 2)



    def high_value_orders(self, records: List[Dict[str, Any]], threshold: float = 100.0) -> List[Dict[str, Any]]:
        high_orders = [r for r in records if r["total"] >= threshold]
        logger.info("Identified high-value orders")
        return high_orders
    

# Test Exporter 

import pytest
import json
import csv
from pathlib import Path
from order_pipeline.exporter import ShoplinkExporter


@pytest.fixture
def sample_data():
    return [
        {"order_id": "ORD001", "item": "Mouse", "price": 10, "quantity": 2, "total": 20},
        {"order_id": "ORD002", "item": "Keyboard", "price": 15, "quantity": 1, "total": 15},
    ]


@pytest.fixture
def tmp_csv_path(tmp_path: Path):
    return tmp_path / "orders.csv"


@pytest.fixture
def tmp_json_path(tmp_path: Path):
    return tmp_path / "orders.json"


def test_export_csv_creates_file_with_expected_content(sample_data, tmp_csv_path: Path):
    fieldnames = ["order_id", "item", "price", "quantity", "total"]
    exporter = ShoplinkExporter(fieldnames, tmp_csv_path, format="csv")

    exporter.export(sample_data)
    assert tmp_csv_path.exists()

    with open(tmp_csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 2
    assert rows[0]["order_id"] == "ORD001"
    assert rows[1]["item"] == "Keyboard"


def test_export_json_creates_file_with_expected_content(sample_data, tmp_json_path: Path):
    fieldnames = ["order_id", "item", "price", "quantity", "total"]
    exporter = ShoplinkExporter(fieldnames, tmp_json_path, format="json")

    exporter.export(sample_data)
    assert tmp_json_path.exists()

    with open(tmp_json_path, encoding="utf-8") as f:
        data = json.load(f)

    assert len(data) == 2
    assert data[0]["order_id"] == "ORD001"


def test_export_empty_data_writes_only_header(tmp_csv_path):
    fieldnames = ["order_id", "item", "price", "quantity", "total"]
    exporter = ShoplinkExporter(fieldnames, tmp_csv_path, format="csv")

    exporter.export([])

    with open(tmp_csv_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        rows = list(reader)

    assert len(rows) == 1  # only header row
    assert rows[0] == fieldnames


def test_export_unsupported_format_raises_error(sample_data, tmp_csv_path):
    fieldnames = ["order_id", "item", "price", "quantity", "total"]
    exporter = ShoplinkExporter(fieldnames, tmp_csv_path, format="xml")

    with pytest.raises(ValueError, match="Unsupported format"):
        exporter.export(sample_data)


def test_json_serialization_error(tmp_json_path):
    fieldnames = ["order_id"]
    exporter = ShoplinkExporter(fieldnames, tmp_json_path, format="json")

    bad_data = [{"order_id": {"ORD001", "ORD002"}}]

    with pytest.raises(TypeError):
        exporter.export(bad_data)

