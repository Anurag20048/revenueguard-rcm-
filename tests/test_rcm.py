import os,tempfile,unittest
os.environ['RCM_DB']=tempfile.mktemp(suffix='.db');os.environ['RCM_ADMIN_PASSWORD']='test-admin';os.environ['RCM_ANALYST_PASSWORD']='test-analyst'
from upgrade import app
from fastapi.testclient import TestClient
class RCM(unittest.TestCase):
 def test_lifecycle(self):
  c=TestClient(app);a=('admin','test-admin');r=('analyst','test-analyst');v=dict(service_id='S1',payer='Mock',billed=1000,eligibility=True,authorization=True,coding=True)
  self.assertEqual(c.get('/api/claims').status_code,401)
  self.assertEqual(c.post('/api/claims',json=v,auth=r).status_code,403)
  q=c.post('/api/claims',json=v,auth=a);self.assertEqual(q.status_code,201,q.text);i=q.json()['id']
  self.assertEqual(c.post('/api/claims',json=v,auth=a).status_code,409)
  for action,data in [('submit',{}),('deny',{'reason':'mock'}),('correct',dict(eligibility=True,authorization=True,coding=True)),('submit',{})]:self.assertEqual(c.post(f'/api/claims/{i}/{action}',json=data,auth=a).status_code,200)
  p=dict(ref='R1',claim_id=i,cents=500)
  self.assertEqual(c.post('/api/remittances',json=p,auth=a).json()['status'],'partial')
  self.assertEqual(c.post('/api/remittances',json=p,auth=a).json()['status'],'duplicate_ignored')
  self.assertEqual(c.post('/api/remittances',json=dict(p,ref='R2',cents=501),auth=a).status_code,409)
  self.assertEqual(c.post('/api/remittances',json=dict(p,ref='R2'),auth=a).json()['status'],'paid')
  for url in ['/api/analytics','/api/export','/api/leakage','/api/audit',f'/api/claims/{i}/explain']:self.assertEqual(c.get(url,auth=r).status_code,200)
if __name__=='__main__':unittest.main()
