import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from rcm_v2 import app,db
from datetime import date
from concurrent.futures import ThreadPoolExecutor
import unittest
class Scenarios(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.admin=TestClient(app);cls.billing=TestClient(app);cls.analyst=TestClient(app)
        for c,u in [(cls.admin,'admin'),(cls.billing,'billing'),(cls.analyst,'analyst')]:
            r=c.post('/api/login',json={'username':u,'password':'test-'+u+'-12345'})
            assert r.status_code==200,r.text
    def test_01_auth_and_permissions(self):
        self.assertEqual(TestClient(app).get('/api/claims').status_code,401)
        self.assertEqual(self.analyst.get('/api/audit').status_code,403)
        self.assertEqual(self.billing.get('/api/users').status_code,403)
        self.assertEqual(self.analyst.post('/api/patients',json={}).status_code,403)
        self.assertEqual(self.admin.post('/api/patients',headers={'Origin':'https://evil.invalid'},json={}).status_code,403)
        self.assertEqual(self.admin.get('/portal/analyst').status_code,403)
        self.assertEqual(self.admin.get('/health').json()['status'],'ok')
    def test_02_linked_lifecycle(self):
        p={'id':'P1','name':'Synthetic Patient','payer':'Mock Payer'}
        s={'id':'S1','patient_id':'P1','amount':10000,'procedure_code':'DEMO1','service_date':str(date.today())}
        flag={'service_id':'S1','eligibility':True,'authorization':True,'coding':True}
        self.assertEqual(self.billing.post('/api/services',json=s).status_code,404)
        self.assertEqual(self.billing.post('/api/claims',json=flag).status_code,404)
        self.assertEqual(self.billing.post('/api/patients',json=p).status_code,200)
        self.assertEqual(self.billing.post('/api/services',json=s).status_code,201)
        self.assertEqual(self.billing.post('/api/services',json=s).status_code,409)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results=list(pool.map(lambda _:self.billing.post('/api/claims',json=flag),range(2)))
        self.assertEqual(sorted(r.status_code for r in results),[201,409])
        claim=next(r.json() for r in results if r.status_code==201);i=claim['id']
        self.assertEqual(claim['billed'],10000);self.assertEqual(claim['payer'],'Mock Payer')
        base=f'/api/claims/{i}'
        self.assertEqual(self.billing.post(base+'/submit').status_code,200)
        self.assertEqual(self.billing.post('/api/remittances',json={'ref':'premature','claim_id':i,'cents':1}).status_code,409)
        self.assertEqual(self.billing.post(base+'/simulate',json={'decision':'denied','reason':'Synthetic coding correction'}).status_code,200)
        self.assertEqual(self.billing.post(base+'/correct',json={k:v for k,v in flag.items() if k!='service_id'}).status_code,200)
        self.assertEqual(self.billing.post(base+'/submit').json()['attempt'],2)
        self.assertEqual(self.billing.post(base+'/simulate',json={'decision':'accepted'}).status_code,200)
        self.assertEqual(self.billing.post(base+'/simulate',json={'decision':'accepted'}).status_code,409)
        pay={'ref':'SIM-R1','claim_id':i,'cents':4000}
        self.assertEqual(self.billing.post('/api/remittances',json=pay).json()['status'],'partial')
        self.assertEqual(self.billing.post('/api/remittances',json=pay).json()['status'],'duplicate_ignored')
        self.assertEqual(self.billing.post('/api/remittances',json={**pay,'ref':'SIM-R2','cents':6001}).status_code,409)
        self.assertEqual(self.billing.post('/api/remittances',json={**pay,'ref':'SIM-R2','cents':6000}).json()['status'],'paid')
        self.assertEqual(self.analyst.get('/api/overview').json()['collected'],10000)
        self.assertEqual(len(self.analyst.get('/api/payer_events').json()),4)
        self.assertEqual(self.analyst.get(base+'/explain').json()['synthetic'],True)
        self.assertIn('10000',self.analyst.get('/api/export').text)
    def test_03_account_revocation(self):
        self.assertEqual(self.admin.post('/api/users',json={'username':'user1','password':'a-long-local-secret','role':'billing'}).status_code,201)
        c=TestClient(app);self.assertEqual(c.post('/api/login',json={'username':'user1','password':'a-long-local-secret'}).status_code,200)
        self.assertEqual(self.admin.post('/api/users/user1',json={'role':'billing','active':False}).status_code,200)
        self.assertEqual(c.get('/api/me').status_code,401)
    def test_04_login_throttle(self):
        c=TestClient(app)
        codes=[c.post('/api/login',json={'username':'nope','password':'wrong'}).status_code for _ in range(9)]
        self.assertIn(429,codes)
if __name__=='__main__': unittest.main(verbosity=2)
