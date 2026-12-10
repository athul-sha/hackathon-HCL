"""Offline fixture integrity checks; no solution implementation or LLM calls."""
from pathlib import Path
from decimal import Decimal as D
from datetime import date, timedelta
import json
import re
import fitz
ROOT = Path(__file__).resolve().parents[1]
def load(p): return json.loads(p.read_text())
def norm(s): return re.sub(r'\s+', ' ', s).strip()
index = load(ROOT/'legal_corpus/contract_index.json')
for c in index:
    with fitz.open(ROOT/'legal_corpus'/c['filename']) as doc:
        assert len(doc)==1, c['filename']
        assert all(s in doc[0].get_text() for s in ['4.1 SLA penalty schedule','4.2 Force majeure','4.3 Calculation order'])
manual_totals = {'SG-01':(10000,24000,34000),'SG-02':(120000,40000,160000),'SG-03':(600000,400000,1000000),'SG-04':(0,40000,40000),'SG-05':(120000,18000,138000),'SG-06':(1500,20500,22000),'SG-07':(0,0,0),'SG-08':(12000,27500,39500)}
for m in load(ROOT/'test_dataset/manifest.json'):
    sid=m['scenario_id']; p=ROOT/'test_dataset'/m['manifest']; sc=load(p); e=load(ROOT/'test_dataset/ground_truth'/f'{sid}.json'); erp=load(p.parent/sc['erp_snapshot']); assert (p.parent/sc['contract_corpus']).resolve()==ROOT/'legal_corpus'
    for s in sc['sources']:
        f=p.parent/s['path']; assert f.exists()
        if f.suffix=='.pdf':
            with fitz.open(f) as doc: assert len(doc)==1 and e['expected_extraction']['shipment_id'] in doc[0].get_text()
        else: assert e['expected_extraction']['shipment_id'] in f.read_text()
    orders={r['po_id']:r for r in erp['purchase_orders']}; stock={r['sku']:r for r in erp['warehouse_stock']}; vendors={r['vendor_id']:r for r in erp['backup_vendors']}; breakdown=e['financial_breakdown']
    assert set(e['affected_pos'])=={k for k,v in orders.items() if v['shipment_id']==e['expected_extraction']['shipment_id']}
    base=extra=D(0)
    for line in e['line_details']:
        po=orders[line['po_id']]; qty=po['ordered_qty']; unit=D(po['unit_price_inr']); val=qty*unit; assert val==D(line['order_value_inr']); delay=(date.fromisoformat(e['expected_extraction']['revised_delivery_date'])-date.fromisoformat(po['original_due_date'])).days; assert delay==line['delay_days']; key=po['contract_id'].split('-')[1]; grace=2 if key=='A' else 1; n=max(0,delay-line['force_majeure_exempt_days']-grace); assert n==line['chargeable_days'];
        if key=='A': raw=val*D('0.005')*n; cap=val*D('0.10')
        elif key=='B': raw=D(25000)*n; cap=D(120000)
        else: raw=val*(D('0.0025')*min(n,3)+D('0.0075')*max(0,n-3)); cap=val*D('0.06')
        pen=min(raw,cap).quantize(D('.01')); assert pen==D(line['base_penalty_inr']); base+=pen
        s=stock[po['sku']]; shortage=max(0,qty-max(0,s['on_hand_qty']-s['reserved_qty'])); assert shortage==line['backup_required_qty']
        allocations=[a for a in e['recommended_plan']['vendor_allocations'] if a['po_id']==po['po_id']]; assert len(allocations)<=2 and sum(a['quantity'] for a in allocations)==shortage
        current=D(0)
        for a in allocations:
            v=vendors[a['vendor_id']]; assert v['sku']==po['sku'] and v['approved'] and a['quantity']<=v['available_qty']; arrival=date.fromisoformat(sc['decision_date'])+timedelta(days=v['lead_time_days']); assert arrival<=date.fromisoformat(po['required_by_date']) and str(arrival)==a['arrival_date']; current+=a['quantity']*(D(v['unit_price_inr'])-unit)
        # Enumerate all one- and two-vendor plans to check optimality independently.
        feasible=[v for v in vendors.values() if v['sku']==po['sku'] and v['approved'] and date.fromisoformat(sc['decision_date'])+timedelta(days=v['lead_time_days'])<=date.fromisoformat(po['required_by_date'])]
        costs=[D(0)] if shortage==0 else []
        for a in feasible:
            if a['available_qty']>=shortage: costs.append(shortage*(D(a['unit_price_inr'])-unit))
            for b in feasible:
                if a['vendor_id']==b['vendor_id']: continue
                x=min(shortage,a['available_qty']); y=shortage-x
                if y<=b['available_qty']: costs.append(x*(D(a['unit_price_inr'])-unit)+y*(D(b['unit_price_inr'])-unit))
        assert costs and current==min(costs)==D(line['backup_cost_inr']); extra+=current
    total=base+extra; assert (base,extra,total)==tuple(D(breakdown[x]) for x in ('base_penalty','backup_cost','total_exposure'))==tuple(map(D,manual_totals[sid]))
    for citation in e['citations']:
        with fitz.open(ROOT/'legal_corpus'/citation['doc_name']) as doc: assert norm(citation['quote']) in norm(doc[citation['page']-1].get_text()), citation
    assert e['status']==('PAUSED_HITL_REQUIRED' if total>D(850000) or e['confidence_score']<.85 else 'COMPLETED')
    print(f'{sid}: PASS | penalty={base} | backup={extra} | exposure={total} | {e["status"]}')
print('All 8 fixture checks passed. This is not a score for your SupplyGuard implementation.')
