import os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class ReleaseTest(unittest.TestCase):
    def test_isolated_release(self):
        with tempfile.TemporaryDirectory() as tmp:
            env=os.environ.copy()
            env.update(RCM_DB=str(Path(tmp)/'test.db'),RCM_ADMIN_PASSWORD='test-admin-12345',RCM_BILLING_PASSWORD='test-billing-12345',RCM_ANALYST_PASSWORD='test-analyst-12345')
            p=subprocess.run([sys.executable,str(ROOT/'tests'/'release_scenarios.py')],cwd=ROOT,env=env,text=True,capture_output=True)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            print(p.stdout+p.stderr)
