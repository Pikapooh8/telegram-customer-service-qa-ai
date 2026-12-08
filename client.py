"""Import this client into your existing Python backend, never into browser code."""
import os,httpx
class AnalyticsClient:
    def __init__(self,base_url=None,key=None):
        self.base=(base_url or os.getenv("ANALYTICS_API_URL","http://127.0.0.1:8502")).rstrip("/")
        self.key=key or os.environ["ANALYTICS_API_KEY"]
    def get(self,path,**params):
        with httpx.Client(timeout=15,trust_env=False) as client:
            response=client.get(self.base+path,headers={"Authorization":"Bearer "+self.key},params={k:v for k,v in params.items() if v is not None})
            response.raise_for_status()
            return response.json()
    def groups(self): return self.get("/v1/groups")
    def summary(self,group_id,start=None,end=None): return self.get(f"/v1/groups/{int(group_id)}/summary",start=start,end=end)
    def members(self,group_id): return self.get(f"/v1/groups/{int(group_id)}/members")
    def interactions(self,group_id): return self.get(f"/v1/groups/{int(group_id)}/interactions")
    def trends(self,group_id): return self.get(f"/v1/groups/{int(group_id)}/trends")
    def sessions(self,group_id): return self.get(f"/v1/groups/{int(group_id)}/sessions")
