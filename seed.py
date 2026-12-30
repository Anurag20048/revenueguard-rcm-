"""Idempotent synthetic sample data; run only in a demo database."""
from rcm_v2 import db
import random
from datetime import date,timedelta
r=random.Random(12)
with db() as c:
    for i in range(1,31):
        pid=f'DEMO-P-{i:03}'
        c.execute('INSERT OR IGNORE INTO patients VALUES(?,?,?)',(pid,f'Synthetic Patient {i:03}', ['Mock A','Mock B','Mock C'][i%3]))
    for i in range(1,101):
        sid=f'DEMO-SVC-{i:04}'
        pid=f'DEMO-P-{(i-1)%30+1:03}'
        amount=r.randint(5000,90000)
        c.execute('INSERT OR IGNORE INTO services(id,amount,patient_id,procedure_code,service_date) VALUES(?,?,?,?,?)',
                  (sid,amount,pid,'DEMO'+str(i%5),str(date.today()-timedelta(days=i%60))))
        if i<=90:
            s=c.execute('SELECT s.amount,p.payer FROM services s JOIN patients p ON p.id=s.patient_id WHERE s.id=?',(sid,)).fetchone()
            cur=c.execute('INSERT OR IGNORE INTO claims(service_id,payer,billed,eligibility,authorization,coding,created) VALUES(?,?,?,?,?,?,?)',
                      (sid,s['payer'],s['amount'],int(r.random()>.1),int(r.random()>.2),int(r.random()>.1),str(date.today()-timedelta(days=i%60))))
            if cur.rowcount and i%4!=0:
                cid=cur.lastrowid
                c.execute("UPDATE claims SET status='submitted',attempts=1,eligibility=1,authorization=1,coding=1 WHERE id=?",(cid,))
                c.execute("INSERT INTO payer_events(claim_id,attempt,result,detail) VALUES(?,1,'submitted','Synthetic seeded submission')",(cid,))
                if i%5==0:
                    c.execute("UPDATE claims SET status='denied' WHERE id=?",(cid,))
                    c.execute("INSERT INTO denials VALUES(?,'Synthetic coverage review',0)",(cid,))
                    c.execute("INSERT INTO payer_events(claim_id,attempt,result,detail) VALUES(?,1,'denied','Synthetic coverage review')",(cid,))
                elif i%3==0:
                    c.execute("INSERT INTO payer_events(claim_id,attempt,result,detail) VALUES(?,1,'accepted','Synthetic acknowledgement')",(cid,))
                    paid=s['amount'] if i%2 else s['amount']//2
                    c.execute('INSERT INTO remittances(ref,claim_id,cents) VALUES(?,?,?)',(f'DEMO-REMIT-{i:04}',cid,paid))
                    c.execute('UPDATE claims SET paid=?,status=? WHERE id=?',(paid,'paid' if paid==s['amount'] else 'partial',cid))
print('Synthetic sample records ready')
