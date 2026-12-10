"""Synthetic read-only ERP API. Run from kit root: uvicorn mock_erp.api:app --port 8001."""
import asyncio
import json
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
app = FastAPI(title='SupplyGuard Mock ERP', version='1.0.0')
PROFILES = json.loads((HERE / 'fault_profiles.json').read_text())
ATTEMPTS = {sid: 0 for sid in PROFILES}

def rows(filename, scenario_id=None):
    data = json.loads((HERE / filename).read_text())
    if scenario_id is None:
        return data
    if scenario_id not in PROFILES:
        raise HTTPException(404, 'Unknown scenario')
    return [row for row in data if row['scenario_id'] == scenario_id]

@app.get('/health')
async def health():
    return {'status': 'ok', 'service': 'synthetic ERP'}

@app.get('/erp/purchase-orders')
async def purchase_orders(scenario_id: str | None = None, shipment_id: str | None = None):
    data = rows('purchase_orders.json', scenario_id)
    return [r for r in data if shipment_id is None or r['shipment_id'] == shipment_id]

@app.get('/erp/warehouse-stock')
async def warehouse_stock(scenario_id: str | None = None, sku: str | None = None):
    return [r for r in rows('warehouse_stock.json', scenario_id) if sku is None or r['sku'] == sku]

@app.get('/erp/backup-vendors')
async def backup_vendors(scenario_id: str | None = None, sku: str | None = None):
    return [r for r in rows('backup_vendors.json', scenario_id) if sku is None or r['sku'] == sku]

@app.get('/erp/scenarios/{scenario_id}/snapshot')
async def snapshot(scenario_id: str, simulate_faults: bool = True, timeout_delay_seconds: float = Query(3.0, ge=0.0, le=15.0)):
    if scenario_id not in PROFILES:
        raise HTTPException(404, 'Unknown scenario')
    if simulate_faults:
        idx = ATTEMPTS[scenario_id]
        ATTEMPTS[scenario_id] += 1
        profile = PROFILES[scenario_id]
        event = profile[min(idx, len(profile) - 1)]
        if event == '503':
            raise HTTPException(503, 'Simulated ERP service unavailable', headers={'Retry-After': '0'})
        if event == 'timeout':
            # Set client timeout below timeout_delay_seconds to exercise a genuine client timeout.
            await asyncio.sleep(timeout_delay_seconds)
    path = ROOT / 'test_dataset' / 'scenarios' / scenario_id / 'erp_snapshot.json'
    return json.loads(path.read_text())

@app.post('/erp/scenarios/{scenario_id}/reset')
async def reset(scenario_id: str):
    if scenario_id not in PROFILES:
        raise HTTPException(404, 'Unknown scenario')
    ATTEMPTS[scenario_id] = 0
    return {'scenario_id': scenario_id, 'attempts': 0}
