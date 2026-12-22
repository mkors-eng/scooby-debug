"""Generate ordinary synthetic functional test fixtures, not exploits."""
import json, random
from pathlib import Path
rng=random.Random(1969)
rows=[]
for kind in ('deposit','withdrawal','transfer','insufficient_funds','invalid_amount','unknown_account','repeat_operation','history_consistency'):
    for i in range(16):
        balance=rng.randint(100,100000)
        amount=rng.randint(1,balance)
        if kind=='insufficient_funds': amount=balance+1+rng.randint(0,100)
        if kind=='invalid_amount': amount=0 if i%2==0 else -rng.randint(1,100)
        rows.append(dict(id=f'{kind}-{i+1:02}',category=kind,initial_cents={'A':balance,'B':rng.randint(0,100000)},amount_cents=amount,source='A',destination='UNKNOWN' if kind=='unknown_account' else 'B',operation_id=f'op-{kind}-{i+1:02}',expectation={'deposit':'credit_exactly_once','withdrawal':'debit_exactly_once','transfer':'conserve_total','insufficient_funds':'reject_no_change','invalid_amount':'reject_no_change','unknown_account':'reject_no_change','repeat_operation':'one_effect_only','history_consistency':'one_record_per_success'}[kind]))
path=Path(__file__).resolve().parents[1]/'scenarios'/'catalog.json'
path.write_text(json.dumps(rows,indent=2)+'\n')
print(f'{len(rows)} synthetic fixtures -> {path}')
