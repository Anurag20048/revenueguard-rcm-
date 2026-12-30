"""Local synthetic-data export; explicitly select allowed fields."""
import csv,json
from pathlib import Path
from app import db
FIELDS=['id','service_id','payer','billed','paid','eligibility','authorization','coding','status','created']
out=Path('exports');out.mkdir(exist_ok=True)
with db() as c: rows=[dict(r) for r in c.execute('SELECT '+','.join(FIELDS)+' FROM claims')]
(out/'bronze.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
clean=[r for r in rows if 0<=r['paid']<=r['billed'] and r['billed']>0]
def safe(v): return "'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v
with (out/'silver.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows({k:safe(v) for k,v in r.items()} for r in clean)
gold={}
for r in clean:
    g=gold.setdefault(r['payer'],[0,0,0]);g[0]+=1;g[1]+=r['billed'];g[2]+=r['paid']
with (out/'gold.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f);w.writerow(['payer','claims','billed_cents','paid_cents']);w.writerows([safe(k),*v] for k,v in sorted(gold.items()))
print('Exported',len(clean),'valid records;',len(rows)-len(clean),'invalid')
