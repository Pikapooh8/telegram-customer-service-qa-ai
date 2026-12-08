import unittest,tempfile,os,time
from unittest.mock import patch
from fastapi.testclient import TestClient
import api,core,service as s
from datetime import datetime
from zoneinfo import ZoneInfo
class CSQA(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=core.DB;core.DB=os.path.join(self.tmp.name,"test.db")
        self.env=patch.dict(os.environ,{"ALLOWED_GROUPS":"1,2","CSQA_ALLOWED_GROUPS":"1","CSQA_AGENT_KEY":"a"*40,"CSQA_SUPERVISOR_KEY":"s"*40,"CSQA_INTEGRATION_KEY":"i"*40,"SLA_MODE":"continuous"})
        self.env.start();core.enable(1,True);core.enable(2,True);self.client=TestClient(api.app)
    def tearDown(self):core.DB=self.old;self.env.stop();self.tmp.cleanup()
    def req(self,path,body=None,role="a",g=1):
        return self.client.request("GET" if body is None else "POST",f"/v3/groups/{g}"+path,json=body,headers={"Authorization":"Bearer "+role*40})
    def case(self,role="general"):
        r=self.req("/cases",{"role":role,"category":"FAQ","consent":True});self.assertEqual(r.status_code,200,r.text);return r.json()["id"]
    def knowledge(self,role="general"):
        r=self.req("/knowledge",{"role":role,"question":"What are your opening hours?","answer":"Monday to Friday, 9 to 6.","source":"SOP 1","authorized":True});self.assertEqual(r.status_code,200,r.text);return r.json()["id"]
    def test_scope(self):
        self.assertEqual(self.req("/metrics",role="a").status_code,403)
        self.assertEqual(self.req("/metrics",role="s",g=2).status_code,404)
        self.assertEqual(self.client.get("/qa").status_code,200)
    def test_consent(self):
        self.assertEqual(self.req("/cases",{"role":"general","category":"FAQ","consent":False}).status_code,400)
    def test_case_lifecycle(self):
        cid=self.case(); path="/cases/"+cid
        self.assertEqual(self.req(path+"/event",{"kind":"reply"}).status_code,200)
        self.assertEqual(self.req(path+"/event",{"kind":"resolve"}).json()["status"],"resolved")
        self.assertEqual(self.req(path+"/event",{"kind":"csat","value":5}).status_code,403)
        self.assertEqual(self.req(path+"/event",{"kind":"csat","value":5},role="i").status_code,200)
        self.assertEqual(self.req(path+"/event",{"kind":"reopen"}).json()["reopened"],1)
        self.assertEqual(self.req("/metrics",role="s").json()["csat_mean"],5)
    def test_pending_escalates(self):
        kid=self.knowledge();cid=self.case()
        self.assertEqual(self.req("/cases/"+cid+"/draft",{"question":"What are your opening hours?"}).json()["status"],"escalated")
    def test_manual_release(self):
        kid=self.knowledge(); cid=self.case()
        self.assertEqual(self.req("/knowledge/"+kid+"/review",{"decision":"approved"}).status_code,403)
        self.assertEqual(self.req("/knowledge/"+kid+"/review",{"decision":"approved"},role="s").status_code,200)
        r=self.req("/cases/"+cid+"/draft",{"question":"What are your opening hours?"});self.assertEqual(r.status_code,200,r.text)
        did=r.json()["draft_id"]
        self.assertEqual(self.req("/drafts/"+did+"/release",{},role="a").status_code,403)
        self.assertIn("Automated service assistant",self.req("/drafts/"+did+"/release",{},role="s").json()["text"])
        self.assertEqual(self.req("/drafts/"+did+"/release",{},role="s").status_code,400)
    def test_auto_requires_evaluation(self):
        kid=self.knowledge();cid=self.case();p="/cases/"+cid+"/automatic";q={"question":"What are your opening hours?"}
        self.assertEqual(self.req("/knowledge/"+kid+"/review",{"decision":"approved","auto":True},role="s").status_code,200)
        self.assertEqual(self.req(p,q,role="i").json()["status"],"human_review_required")
        for _ in range(3):self.assertEqual(self.req("/knowledge/"+kid+"/evaluate",{"passed":True},role="s").status_code,200)
        self.assertEqual(self.req(p,{"question":"Opening?"},role="i").json()["status"],"human_review_required")
        self.assertEqual(self.req(p,q,role="i").json()["status"],"released")
        self.assertEqual(self.req(p,q,role="i").json()["status"],"human_review_required")
    def test_reports_and_qa(self):
        cid=self.case();body=dict(courtesy=4,clarity=4,accuracy=4,empathy=4,sop=4,notes="No personal data")
        self.assertEqual(self.req("/cases/"+cid+"/qa",body,role="s").status_code,200)
        self.assertEqual(self.req("/metrics",role="s").json()["qa_review_count"],1)
        self.assertTrue(self.req("/reports/pdf",role="s").content.startswith(b"%PDF"))
        self.assertTrue(self.req("/reports/xlsx",role="s").content.startswith(b"PK"))
    def test_redaction_and_hours(self):
        self.assertNotIn("test@example.com",s.redact("test@example.com"))
        z=ZoneInfo("Asia/Kuala_Lumpur")
        a=int(datetime(2026,12,4,17,tzinfo=z).timestamp());b=int(datetime(2026,12,7,10,tzinfo=z).timestamp())
        self.assertEqual(s.business_seconds(a,b),7200)
    def test_group_delete(self):
        cid=self.case();self.knowledge();core.enable(1,False)
        with core.connect() as c:self.assertEqual(c.execute("SELECT count(*) FROM cases3").fetchone()[0],0)
    def test_local_ai_review_gate(self):
        self.assertEqual(self.req("/extract",{"text":"Synthetic example","authorized":False}).status_code,400)
        with patch("local_ai.extract",return_value="Generic candidate"):
            r=self.req("/extract",{"text":"Synthetic example","authorized":True})
            self.assertEqual(r.status_code,200);self.assertIn("unreviewed",r.json()["status"])
        kid=self.knowledge();cid=self.case()
        self.req("/knowledge/"+kid+"/review",{"decision":"approved"},role="s")
        with patch("local_ai.copilot",return_value="Draft in Malay"):
            r=self.req("/cases/"+cid+"/copilot",{"question":"What are your opening hours?","language":"Malay"})
            self.assertEqual(r.status_code,200);self.assertIn("unreviewed",r.json()["status"])
