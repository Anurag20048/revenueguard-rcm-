import csv,json
from pathlib import Path
from app import db
out=Path('exports');out.mkdir(exist_ok=True)
with db() as c: rows=[dict(r) for r in c.execute('SELECT * FROM claims')]
(out/'bronze.json').write_text(json.dumps(rows,indent=2))
clean=[r for r in rows if 0<=r['paid']<=r['billed'] and r['billed']>0]
with (out/'silver.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=['id','service_id','payer','billed','paid','eligibility','authorization','coding','status','created']);w.writeheader();w.writerows(clean)
gold={}
for r in clean:
 g=gold.setdefault(r['payer'],[0,0,0]);g[0]+=1;g[1]+=r['billed'];g[2]+=r['paid']
with (out/'gold.csv').open('w',newline='') as f:
 w=csv.writer(f);w.writerow(['payer','claims','billed_cents','paid_cents']);w.writerows([k,*v] for k,v in gold.items())
print('Exported',len(clean),'valid records;',len(rows)-len(clean),'invalid')
