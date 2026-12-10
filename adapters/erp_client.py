from __future__ import annotations

import json
import os
import random
import time
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional


class ERPTransientError(Exception):
    def __init__(self, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ERPClient:
    def __init__(
        self,
        data_dir: str | Path = "data",
        erp_filename: str = "erp.json",
        orders_filename: str = "orders.json",
        max_retries: int = 3,
        base_delay_sec: float = 0.1,
        max_delay_sec: float = 1.0,
        failure_rate_503: float = 0.0,
        timeout_rate: float = 0.0,
        rng: Optional[random.Random] = None,
        fetcher: Optional[Callable[[str], Any]] = None,
        sleeper: Callable[[float], None] = time.sleep,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.erp_path = self.data_dir / erp_filename
        self.orders_path = self.data_dir / orders_filename
        self.max_retries = max(0, int(max_retries))
        self.base_delay_sec = max(0.0, float(base_delay_sec))
        self.max_delay_sec = max(self.base_delay_sec, float(max_delay_sec))
        self.failure_rate_503 = min(1.0, max(0.0, float(failure_rate_503)))
        self.timeout_rate = min(1.0, max(0.0, float(timeout_rate)))
        self._rng = rng or random.Random()
        self._fetcher = fetcher
        self._sleep = sleeper

        env_503 = os.getenv("ERP_FORCE_503_COUNT", "").strip()
        self._forced_503_remaining = int(env_503) if env_503.isdigit() else 0

    def _read_json_file(self, path: Path) -> Any:
        if not path.exists():
            raise FileNotFoundError(f"Mock ERP file not found: {path}")
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def _default_fetch(self, resource: str) -> Any:
        if self._forced_503_remaining > 0:
            self._forced_503_remaining -= 1
            raise ERPTransientError(f"Simulated 503 Service Unavailable for '{resource}'", status_code=503)

        if self.timeout_rate > 0.0 and self._rng.random() < self.timeout_rate:
            raise TimeoutError(f"Simulated ERP timeout while fetching '{resource}'")

        if self.failure_rate_503 > 0.0 and self._rng.random() < self.failure_rate_503:
            raise ERPTransientError(f"Simulated 503 Service Unavailable for '{resource}'", status_code=503)

        if resource == "vendors":
            raw = self._read_json_file(self.erp_path)
            if isinstance(raw, dict):
                for key in ("vendors", "backup_vendors", "suppliers", "items"):
                    if isinstance(raw.get(key), list):
                        return raw[key]
            if isinstance(raw, list):
                return raw
            raise ValueError(f"Unsupported vendor JSON structure in {self.erp_path}")

        if resource == "orders":
            raw = self._read_json_file(self.orders_path)
            if isinstance(raw, dict):
                for key in ("orders", "purchase_orders", "pos", "items"):
                    if isinstance(raw.get(key), list):
                        return raw[key]
            if isinstance(raw, list):
                return raw
            raise ValueError(f"Unsupported orders JSON structure in {self.orders_path}")

        raise ValueError(f"Unknown ERP resource: {resource}")

    def _call_with_retry(self, resource: str) -> Any:
        operation = self._fetcher if self._fetcher is not None else self._default_fetch
        attempt = 0

        while True:
            try:
                return operation(resource)
            except TimeoutError as exc:
                if attempt >= self.max_retries:
                    raise ERPTransientError(
                        f"ERP request for '{resource}' timed out after {attempt + 1} attempt(s)"
                    ) from exc
            except ERPTransientError as exc:
                if exc.status_code is not None and exc.status_code != 503:
                    raise
                if attempt >= self.max_retries:
                    raise

            backoff = min(self.max_delay_sec, self.base_delay_sec * (2**attempt))
            jitter = self._rng.uniform(0.0, backoff * 0.25) if backoff > 0 else 0.0
            sleep_for = backoff + jitter
            attempt += 1
            if sleep_for > 0:
                self._sleep(sleep_for)

    @staticmethod
    def _normalize_vendor(record: Dict[str, Any]) -> Dict[str, Any]:
        vendor_id = str(record.get("vendor_id") or record.get("supplier_id") or record.get("id") or "")
        sku = str(record.get("sku") or record.get("item_sku") or "")
        raw_qty = (
            record.get("available_qty")
            if record.get("available_qty") is not None
            else record.get("quantity_available")
            if record.get("quantity_available") is not None
            else record.get("stock", 0)
        )
        available_qty = int(raw_qty)
        lead_time_days = int(
            record.get("lead_time_days")
            if record.get("lead_time_days") is not None
            else record.get("delivery_days", 0)
        )
        unit_price = Decimal(
            str(
                record.get("unit_price_inr")
                if record.get("unit_price_inr") is not None
                else record.get("unit_price", "0.00")
            )
        )
        additional_cost = Decimal(
            str(
                record.get("additional_cost_inr")
                if record.get("additional_cost_inr") is not None
                else record.get("shipping_cost_inr", "0.00")
            )
        )
        return {
            **record,
            "vendor_id": vendor_id,
            "sku": sku,
            "available_qty": available_qty,
            "lead_time_days": lead_time_days,
            "unit_price_inr": unit_price,
            "additional_cost_inr": additional_cost,
        }

    def get_backup_vendors(self, sku: Optional[str] = None) -> List[Dict[str, Any]]:
        rows = self._call_with_retry("vendors")
        normalized = [self._normalize_vendor(r) for r in rows if isinstance(r, dict)]
        if sku is None:
            return normalized
        target = sku.strip().lower()
        return [v for v in normalized if v["sku"].strip().lower() == target]

    def get_purchase_orders(self, po_ids: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        rows = self._call_with_retry("orders")
        orders = [r for r in rows if isinstance(r, dict)]
        if not po_ids:
            return orders
        wanted = {str(po).strip() for po in po_ids}
        return [
            o
            for o in orders
            if str(o.get("po_id") or o.get("id") or "").strip() in wanted
        ]