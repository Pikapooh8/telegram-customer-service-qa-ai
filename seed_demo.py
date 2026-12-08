import os,random,time
from dotenv import load_dotenv
load_dotenv()
import core
def main():
    if os.getenv("DATABASE","data/analytics.db")!="data/demo.db":
        raise SystemExit("Set DATABASE=data/demo.db before running this demo.")
    g=-999000; core.enable(g,False); core.enable(g,True)
    for u in range(1,7): core.consent(g,u,True)
    random.seed(42); now=int(time.time()); m=0
    for day in range(21,0,-1):
        t=now-day*86400
        for _ in range(random.randint(25,60) if day>7 else random.randint(65,95)):
            t+=random.randint(30,600); m+=1
            core.record(g,m,random.randint(1,6),t,m-1 if m>1 and random.random()<.65 else None,random.choice(["positive","negative","neutral","unknown"]))
    print("Synthetic demo ready")
if __name__=="__main__": main()
