from dataclasses import dataclass, asdict  # 
from typing import List, Dict, Any, Optional, Iterable
import csv
import json
import logging         # This is like a substitute for print or return, it's more dynamic and gives you more control and it's used in larger application systems. Info, debugging, error, warning, and critical.       # Generator is a python concept such thatg if you have a large dataset, you can print them one after the other. 
from collections import OrderedDict # This helps to order your dictionary data. 

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(message)s")


@dataclass # A decorator method that's fast & efficient 
class ShoplinkReader:
    order_id: str
    timestamp: str
    item: str
    quantity: float
    price: float
    payment_status: str
    total: float

    def to_dict(self) -> Dict[str, Any]:        # 
        return asdict(self)



class Reader: # Read shoplink data from JSON or CSV files

    def __init__(self, path: str, format: str = "csv"):
        self.path = path
        self.format = format

    def read(self) -> Iterable[Dict[str, Any]]:  # The read method is to read it as a dictionary. 

        if self.format == "csv":
            with open(self.path, newline="", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                     yield dict(row)             # It's like a return statement

        elif self.format == "json":
            with open(self.path, "r", encoding="utf-8") as f:
                 data = json.load(f)
                 for row in data:
                     yield row
        else:
            raise ValueError("Unsupported format: " + str(self.format))
