import re
from datetime import datetime
from typing import Dict, Any, Optional
from .reader import ShopLinkReader
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")


class ShoplinkValidator:
    REQUIRED_COL = ["order_id", "timestamp", "item", "payment_status"]
    OTHER_COL = ["quantity", "total", "price"]

    def __init__(self, min_quantity: int = 1, 
                 min_price: float = 0.10, 
                 min_total: float = 0.10):
        
        self.min_quantity = min_quantity
        self.min_price = min_price
        self.min_total = min_total

    def validate_data(self, row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Basic structural checks, required fields and at least two numeric fields present."""
        if not isinstance(row, dict):
            logger.warning("Row is not a dict, skipping: %s", row)
            return None

        for field in self.REQUIRED_COL:
            if field not in row:
                logger.warning("Missing field %s in %s", field, row)
                return None

        present = [col for col in self.OTHER_COL if col in row and row.get(col) not in (None, "")]
        if len(present) < 2:
            logger.warning("insufficient numeric fields in row to compute missing values: %s", row)
            return None

        return row

    def validate_int(self, N: Any) -> Optional[int]:
        if N is None or N == "":
            return None
        if isinstance(N, (int, float)) and not isinstance(N, bool): # If the value is an integer or a float and not a boolean, return float. 
            return int(N)
        if isinstance(N, str): 
            cleaned = re.sub(r"[^\d\.]", "", N)
            try: 
                return int(cleaned)
            except ValueError:
                logger.debug("Failed to convert string to int: '%s'", N)
                return None
        return None

    def validate_float(self, F: Any) -> Optional[float]:
        if F is None or F == "":
            return None
        if isinstance(F, bool):
            return None
        if isinstance(F, (int, float)):
            try:
                return float(F)
            except ValueError:
                return None
        if isinstance(F, str):
            cleaned = re.sub(r"[^0-9\-\.]", "", F)
            if cleaned in ("", "-", ".", "-."):
                return None
            try:
                return float(cleaned)
            except ValueError:
                logger.debug("Failed to convert string to float: '%s'", F)
                return None
        return None

    def validate_str(self, S: Any) -> Optional[str]:
        if S is None:
            return None
        try:
            s = str(S).strip()
            return s if s != "" else None
        except Exception:
            return None

    def validate_timestamp(self, ts: Any) -> Optional[str]:
        """Normalize timestamp to ISO 8601 string or return None if invalid."""
        if ts is None or ts == "":
            return None
        # numeric -> epoch seconds
        if isinstance(ts, (int, float)):
            try:
                return datetime.fromtimestamp(float(ts)).isoformat()
            except Exception:
                return None

        if isinstance(ts, str):
            # try ISO first
            try:
                dt = datetime.fromisoformat(ts)
                return dt.isoformat()
            except Exception:
                pass
            # try common formats
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    dt = datetime.strptime(ts, fmt)
                    return dt.isoformat()
                except Exception:
                    continue
        return None

    def validate_record(self, record: Dict[str, Any]) -> Optional[ShopLinkReader]:
        # Basic ID format
        order_id = record.get("order_id")
        if not re.fullmatch(r"ORD\d+", str(order_id)):
            logger.warning("Invalid order_id format: '%s'", order_id)
            return None

        # timestamp
        timestamp = self.validate_timestamp(record.get("timestamp", ""))
        if not timestamp:
            logger.warning("Invalid timestamp in record: %s", record)
            return None

        # item
        raw_item = record.get("item", "")
        item = raw_item.strip().lower() if isinstance(raw_item, str) else None
        if not item:
            logger.warning("Missing or invalid item field: '%s'", raw_item)
            return None

        quantity = self.validate_int(record.get("quantity"))
        price = self.validate_float(record.get("price"))
        total = self.validate_float(record.get("total"))

        # quick threshold checks (only when present)
        if quantity is not None and quantity < self.min_quantity:
            logger.info("Record rejected due to quantity below threshold: %s", record)
            return None
        if price is not None and price < self.min_price:
            logger.info("Record rejected due to price below threshold: %s", record)
            return None
        if total is not None and total < self.min_total:
            logger.info("Record rejected due to total below threshold: %s", record)
            return None

        # need at least two numeric values to compute the third
        values = {"quantity": quantity, "price": price, "total": total}
        present = [k for k, v in values.items() if v is not None]
        if len(present) < 2:
            logger.warning("Not enough numeric values to compute missing field: %s", record)
            return None

        try:
            if quantity is None:
                # avoid division by zero
                if price == 0:
                    logger.error("Cannot compute quantity: price is zero: %s", record)
                    return None
                quantity = total / price
                logger.debug("Computed missing quantity: %.2f", quantity)
            elif price is None:
                if quantity == 0:
                    logger.error("Cannot compute price: quantity is zero: %s", record)
                    return None
                price = total / quantity
                logger.debug("Computed missing price: %.2f", price)
            elif total is None:
                total = quantity * price
                logger.debug("Computed missing total: %.2f", total)
        except Exception as e:
            logger.error("Error computing missing value: %s", e)
            return None

        # Validate payment_status
        raw_status = record.get("payment_status", "")
        status = raw_status.strip().lower() if isinstance(raw_status, str) else None
        if status not in {"paid", "refunded", "pending"}:
            logger.warning("Invalid payment_status: '%s'", status)
            return None

        # Create the dataclass defined in reader.py
        try:
            cleaned = ShopLinkReader(
                order_id=str(order_id),
                timestamp=str(timestamp),
                item=str(item),
                quantity=float(round(float(quantity), 2)),
                price=float(round(float(price), 2)),
                payment_status=str(status),
                total=float(round(float(total), 2)),
            )
        except Exception as e:
            logger.error("Failed to construct ShopLinkReader: %s", e)
            return None

        logger.info("Validated record: %s", cleaned)
        return cleaned
    
    