"""Server-only client for your existing Python app. Enforce app user permissions before invoking."""
import os,httpx
class CSQAClient:
    def __init__(self,role="integration",base=None):
        if role not in ("agent","supervisor","integration"):raise ValueError("Invalid role")
        self.base=(base or os.getenv("ANALYTICS_API_URL","http://127.0.0.1:8502")).rstrip("/")
        self.key=os.environ["CSQA_"+role.upper()+"_KEY"]
    def call(self,g,path,body=None):
        with httpx.Client(timeout=75,trust_env=False) as client:
            r=client.request("GET" if body is None else "POST",f"{self.base}/v3/groups/{int(g)}{path}",json=body,headers={"Authorization":"Bearer "+self.key})
            r.raise_for_status();return r.json()
    def open_case(self,g,role,category,consent=False):
        return self.call(g,"/cases",dict(role=role,category=category,consent=consent))
    def event(self,g,case_id,kind,value=None):
        return self.call(g,f"/cases/{case_id}/event",dict(kind=kind,value=value))
    def automatic(self,g,case_id,question):
        return self.call(g,f"/cases/{case_id}/automatic",dict(question=question))
