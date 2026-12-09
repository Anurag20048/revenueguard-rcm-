import unittest
import test_rcm
from enterprise import app
from fastapi.testclient import TestClient
class Enterprise(unittest.TestCase):
 def test_views(self):
  c=TestClient(app); a=('admin','test-admin'); r=('analyst','test-analyst')
  self.assertEqual(c.get('/health').status_code,200)
  for p in ('services','remittances','denials','ar'):
   q=c.get('/api/'+p,auth=r);self.assertEqual(q.status_code,200);self.assertEqual(q.headers['cache-control'],'no-store')
  self.assertEqual(c.post('/api/services',auth=r,json={'id':'x','amount':1}).status_code,403)
  self.assertEqual(c.post('/api/services',auth=a,headers={'sec-fetch-site':'cross-site'},json={'id':'x','amount':1}).status_code,403)
  self.assertEqual(c.post('/api/claims/1/payment',auth=a,json={'cents':1}).status_code,404)
  self.assertEqual(c.get('/',auth=a).status_code,200)
