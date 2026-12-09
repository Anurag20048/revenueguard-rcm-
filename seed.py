from app import db
import random
r=random.Random(12)
with db() as c:
 for i in range(1,101):
  sid=f'SVC-{i:04}'; amount=r.randint(5000,90000); c.execute('INSERT OR IGNORE INTO services VALUES(?,?)',(sid,amount))
  if i<=90: c.execute('INSERT OR IGNORE INTO claims(service_id,payer,billed,eligibility,authorization,coding) VALUES(?,?,?,?,?,?)',(sid,r.choice(['Mock A','Mock B','Mock C']),amount,int(r.random()>.1),int(r.random()>.2),int(r.random()>.1)))
print('Synthetic records ready')
