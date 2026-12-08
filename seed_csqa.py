"""Synthetic QA demo; refuses to write into production database."""
import os
from dotenv import load_dotenv
load_dotenv()
import core,service as s
if __name__=="__main__":
    if core.DB!="data/demo.db":raise SystemExit("Set DATABASE=data/demo.db explicitly")
    g=-999000;core.enable(g,False);core.enable(g,True)
    with core.connect() as c:
        s.init(c)
        for role,cat in [("general","Opening hours"),("technical","Setup help"),("complaints","Delivery delay"),("product","Product information")]:
            cid=s.create_case(c,g,role,cat,True)
            s.event(c,g,cid,"reply","agent")
            if role=="complaints":s.event(c,g,cid,"escalate","agent")
            else:s.event(c,g,cid,"resolve","agent");s.event(c,g,cid,"csat","integration",4)
        kid=s.candidate(c,g,"general","What are your opening hours?","Monday to Friday, 9 am to 6 pm.","Synthetic SOP",True)
        s.approve(c,g,kid,"approved",True)
        for _ in range(3):c.execute("INSERT INTO evaluation3 VALUES(?,?,?,?,?)",(s.uid(),g,kid,1,s.now()))
    print("Synthetic QA demo created for group",g)
