import unittest,tempfile,time,os
from unittest.mock import patch
try:
    from fastapi.testclient import TestClient
    import api
except ImportError:
    TestClient=None
import core
@unittest.skipIf(TestClient is None,"Install server dependencies")
class APITests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=core.DB; core.DB=os.path.join(self.tmp.name,"test.sqlite")
        self.env=patch.dict(os.environ,{"API_KEY":"k"*40,"ALLOWED_GROUPS":"1,2","API_ALLOWED_GROUPS":"1","DASHBOARD_PASSWORD":"test-password"})
        self.env.start()
        for g in (1,2):
            core.enable(g,True); core.consent(g,100,True)
            core.record(g,1,100,int(time.time()),None,"positive")
        self.client=TestClient(api.app)
        self.headers={"Authorization":"Bearer "+"k"*40}
    def tearDown(self):
        core.DB=self.old; self.env.stop(); self.tmp.cleanup()
    def test_auth_scope(self):
        self.assertEqual(self.client.get("/v1/groups").status_code,401)
        self.assertEqual(self.client.get("/v1/groups",headers=self.headers).json(),{"groups":[1]})
        self.assertEqual(self.client.get("/v1/groups/2/summary",headers=self.headers).status_code,404)
    def test_summary(self):
        r=self.client.get("/v1/groups/1/summary",headers=self.headers)
        self.assertEqual(r.status_code,200); self.assertEqual(r.json()["observed_messages"],1)
        self.assertEqual(r.headers["cache-control"],"no-store")
        self.assertEqual(self.client.get("/v1/groups/1/members",headers=self.headers).status_code,200)
    def test_date_limits(self):
        self.assertEqual(self.client.get("/v1/groups/1/summary?start=2000-01-01",headers=self.headers).status_code,422)
