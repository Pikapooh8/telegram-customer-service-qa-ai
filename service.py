"""Case-centric service quality and approved institutional knowledge. No employee scoring."""
import os, time, re, math, hashlib, json, uuid
from collections import Counter
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import core
ROLES={"general","technical","billing","operations","complaints","product"}
ROUTINE={"general","product","operations"}
SCHEMA="""
CREATE TABLE IF NOT EXISTS cases3(id TEXT PRIMARY KEY, g INTEGER NOT NULL, role TEXT NOT NULL, category TEXT NOT NULL, created INTEGER NOT NULL, first_reply INTEGER, last_request INTEGER NOT NULL, last_reply INTEGER, resolved INTEGER, status TEXT NOT NULL, reopened INTEGER DEFAULT 0, csat INTEGER, followups INTEGER DEFAULT 0, followup_met INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS qa3(id TEXT PRIMARY KEY, case_id TEXT NOT NULL, reviewer_role TEXT NOT NULL, courtesy INTEGER, clarity INTEGER, accuracy INTEGER, empathy INTEGER, sop INTEGER, notes TEXT NOT NULL, ts INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS kb3(id TEXT PRIMARY KEY, g INTEGER NOT NULL, role TEXT NOT NULL, question TEXT NOT NULL, answer TEXT NOT NULL, source TEXT NOT NULL, state TEXT NOT NULL, auto INTEGER DEFAULT 0, vector TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS audit3(id TEXT PRIMARY KEY, g INTEGER NOT NULL, action TEXT NOT NULL, ref TEXT NOT NULL, actor_role TEXT NOT NULL, ts INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS drafts3(id TEXT PRIMARY KEY, case_id TEXT NOT NULL, g INTEGER NOT NULL, knowledge_id TEXT NOT NULL, state TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS evaluation3(id TEXT PRIMARY KEY, g INTEGER NOT NULL, knowledge_id TEXT NOT NULL, passed INTEGER NOT NULL, ts INTEGER NOT NULL);
"""
def now(): return int(time.time())
def uid(): return uuid.uuid4().hex
def init(c):
    c.executescript(SCHEMA)
    cutoff=now()-max(1,int(os.getenv("CSQA_RETENTION_DAYS","90")))*86400
    c.execute("DELETE FROM qa3 WHERE case_id IN (SELECT id FROM cases3 WHERE created<?)",(cutoff,))
    c.execute("DELETE FROM drafts3 WHERE case_id IN (SELECT id FROM cases3 WHERE created<?)",(cutoff,))
    c.execute("DELETE FROM cases3 WHERE created<?",(cutoff,))
    c.execute("DELETE FROM audit3 WHERE ts<?",(cutoff,))
    c.execute("DELETE FROM evaluation3 WHERE ts<?",(cutoff,))
def audit(c,g,action,ref,role):
    c.execute("INSERT INTO audit3 VALUES(?,?,?,?,?,?)",(uid(),g,action,ref,role,now()))
def redact(text):
    text=re.sub(r'(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b','[EMAIL]',text)
    text=re.sub(r'(?<!\w)(?:\+?\d[\d .()-]{6,}\d)(?!\w)','[NUMBER]',text)
    text=re.sub(r'https?://\S+','[LINK]',text)
    return text.strip()
def vector(text):
    """Local hashed lexical feature vectors; no external embedding service."""
    tokens=re.findall(r'\w+',text.casefold(),re.UNICODE)
    bins=Counter(int(hashlib.sha256(t.encode()).hexdigest()[:8],16)%512 for t in tokens)
    norm=math.sqrt(sum(v*v for v in bins.values())) or 1
    return {str(k):v/norm for k,v in bins.items()}
def similarity(a,b): return sum(v*b.get(k,0) for k,v in a.items())
def case(c,g,cid):
    c.row_factory=__import__('sqlite3').Row
    r=c.execute("SELECT * FROM cases3 WHERE id=? AND g=?",(cid,g)).fetchone()
    if not r: raise ValueError("Case unavailable")
    return dict(r)
def create_case(c,g,role,category,consent):
    if not consent or role not in ROLES: raise ValueError("Consent and valid role required")
    cid=uid(); t=now()
    c.execute("INSERT INTO cases3(id,g,role,category,created,last_request,status) VALUES(?,?,?,?,?,?,?)",(cid,g,role,redact(category)[:100],t,t,"open"))
    audit(c,g,"case_open",cid,"agent"); return cid
def business_seconds(start,end,mode="business",tz="Asia/Kuala_Lumpur",holidays=()):
    if end<=start:return 0
    if mode=="continuous":return end-start
    z=ZoneInfo(tz); a=datetime.fromtimestamp(start,z); b=datetime.fromtimestamp(end,z); day=a.date(); total=0
    while day<=b.date():
        if day.weekday()<5 and day.isoformat() not in holidays:
            lo=datetime.combine(day,datetime.min.time(),z)+timedelta(hours=int(os.getenv("SLA_OPEN_HOUR","9")))
            hi=datetime.combine(day,datetime.min.time(),z)+timedelta(hours=int(os.getenv("SLA_CLOSE_HOUR","18")))
            total+=max(0,(min(b,hi)-max(a,lo)).total_seconds())
        day+=timedelta(days=1)
    return int(total)
def elapsed(a,b):
    return business_seconds(a,b,os.getenv("SLA_MODE","business"),os.getenv("TIMEZONE","Asia/Kuala_Lumpur"),os.getenv("SLA_HOLIDAYS","").split(","))
def event(c,g,cid,kind,actor,value=None):
    r=case(c,g,cid); t=now()
    if kind=="reply" and r["status"] in ("open","escalated"):
        follow=int(r["last_reply"] is not None and r["last_request"]>r["last_reply"])
        met=int(follow and elapsed(r["last_request"],t)<=int(os.getenv("SLA_FOLLOWUP_MIN","15"))*60)
        c.execute("UPDATE cases3 SET first_reply=COALESCE(first_reply,?),last_reply=?,followups=followups+?,followup_met=followup_met+? WHERE id=?",(t,t,follow,met,cid))
    elif kind=="request" and r["status"] in ("open","escalated"):
        c.execute("UPDATE cases3 SET last_request=? WHERE id=?",(t,cid))
    elif kind=="resolve" and r["status"] in ("open","escalated"):
        c.execute("UPDATE cases3 SET status='resolved',resolved=? WHERE id=?",(t,cid))
    elif kind=="reopen" and r["status"]=="resolved":
        c.execute("UPDATE cases3 SET status='open',resolved=NULL,reopened=reopened+1,last_request=? WHERE id=?",(t,cid))
    elif kind=="escalate" and r["status"]=="open":
        c.execute("UPDATE cases3 SET status='escalated' WHERE id=?",(cid,))
    elif kind=="csat" and r["status"]=="resolved" and type(value)==int and 1<=value<=5 and r["csat"] is None:
        c.execute("UPDATE cases3 SET csat=? WHERE id=?",(value,cid))
    else: raise ValueError("Invalid case transition")
    audit(c,g,kind,cid,actor)
def candidate(c,g,role,question,answer,source,authorized):
    if not authorized or role not in ROLES:raise ValueError("Authorized, reviewed source required")
    q,a=redact(question),redact(answer)
    if not q or not a:raise ValueError("Question and answer required")
    kid=uid()
    c.execute("INSERT INTO kb3 VALUES(?,?,?,?,?,?,?,?,?,?)",(kid,g,role,q,a,redact(source)[:120],"pending",0,json.dumps(vector(q)),now()))
    audit(c,g,"knowledge_candidate",kid,"agent");return kid
def knowledge(c,g,kid):
    c.row_factory=__import__('sqlite3').Row
    r=c.execute("SELECT * FROM kb3 WHERE id=? AND g=?",(kid,g)).fetchone()
    if not r:raise ValueError("Knowledge unavailable")
    return dict(r)
def approve(c,g,kid,decision,auto=False):
    r=knowledge(c,g,kid)
    if decision not in ("approved","rejected","retired"):raise ValueError("Invalid decision")
    if decision!="retired" and r["state"]!="pending":raise ValueError("Only pending knowledge may be reviewed")
    if auto and (decision!="approved" or r["role"] not in ROUTINE):raise ValueError("Automatic use is restricted to routine approved knowledge")
    c.execute("UPDATE kb3 SET state=?,auto=? WHERE id=?",(decision,int(auto),kid))
    audit(c,g,"knowledge_"+decision,kid,"supervisor")
def retrieve(c,g,role,query):
    c.row_factory=__import__('sqlite3').Row
    v=vector(redact(query))
    rows=[dict(r) for r in c.execute("SELECT * FROM kb3 WHERE g=? AND role=? AND state='approved'",(g,role))]
    for r in rows:r["similarity"]=similarity(v,json.loads(r["vector"]))
    return sorted(rows,key=lambda r:r["similarity"],reverse=True)[:3]
def draft(c,g,cid,query):
    r=case(c,g,cid)
    if r["status"]!="open":raise ValueError("Case not open")
    matches=retrieve(c,g,r["role"],query)
    if not matches or matches[0]["similarity"]<.65:
        event(c,g,cid,"escalate","system");return {"status":"escalated","reason":"No sufficiently similar approved answer"}
    k=matches[0]; did=uid()
    c.execute("INSERT INTO drafts3 VALUES(?,?,?,?,?,?)",(did,cid,g,k["id"],"pending",now()))
    audit(c,g,"draft_created",did,"system")
    return {"status":"pending_review","draft_id":did,"knowledge_id":k["id"],"answer":"Automated service assistant: "+k["answer"],"similarity":k["similarity"],"exact_match":redact(query).casefold()==k["question"].casefold()}
def authorize_draft(c,g,did,auto=False):
    c.row_factory=__import__('sqlite3').Row
    d=c.execute("SELECT * FROM drafts3 WHERE id=? AND g=?",(did,g)).fetchone()
    if not d or d["state"]!="pending":raise ValueError("Draft unavailable")
    k=knowledge(c,g,d["knowledge_id"]); r=case(c,g,d["case_id"])
    if k["state"]!="approved" or r["status"]!="open":raise ValueError("Draft no longer eligible")
    if auto and not k["auto"]:raise ValueError("Automation not approved")
    c.execute("UPDATE drafts3 SET state='released' WHERE id=?",(did,))
    audit(c,g,"draft_released",did,"supervisor")
    return {"case_id":d["case_id"],"text":"Automated service assistant: "+k["answer"],"delivery":"Your backend must deliver this approved response and record the reply event."}
def metrics(c,g):
    c.row_factory=__import__('sqlite3').Row
    rows=[dict(r) for r in c.execute("SELECT * FROM cases3 WHERE g=?",(g,))]
    responded=[r for r in rows if r["first_reply"] is not None]; resolved=[r for r in rows if r["status"]=="resolved"]
    first=[elapsed(r["created"],r["first_reply"]) for r in responded]
    target=int(os.getenv("SLA_FIRST_MIN","5"))*60
    from statistics import median,mean
    scores=[r["csat"] for r in rows if r["csat"] is not None]
    approvals=c.execute("SELECT count(*) FROM kb3 WHERE g=? AND state='approved'",(g,)).fetchone()[0]
    evals=[r[0] for r in c.execute("SELECT passed FROM evaluation3 WHERE g=?",(g,))]
    qa=c.execute("SELECT count(*),avg(courtesy),avg(clarity),avg(accuracy),avg(empathy),avg(sop) FROM qa3 JOIN cases3 ON qa3.case_id=cases3.id WHERE cases3.g=?",(g,)).fetchone()
    return {"case_categories":dict(Counter(r["category"] for r in rows)),"case_roles":dict(Counter(r["role"] for r in rows)),"cases":len(rows),"open":sum(r["status"]=="open" for r in rows),"escalated":sum(r["status"]=="escalated" for r in rows),"resolved":len(resolved),"reopened":sum(r["reopened"] for r in rows),"responded":len(first),"median_first_response_s":median(first) if first else None,"first_sla_met":sum(v<=target for v in first),"first_sla_denominator":len(first),"unanswered_overdue":sum(r["first_reply"] is None and r["status"]!="resolved" and elapsed(r["created"],now())>target for r in rows),"followups":sum(r["followups"] for r in rows),"followup_met":sum(r["followup_met"] for r in rows),"resolution_sla_met":sum(elapsed(r["created"],r["resolved"])<=int(os.getenv("SLA_RESOLUTION_MIN","120"))*60 for r in resolved),"csat_mean":mean(scores) if scores else None,"csat_n":len(scores),"approved_knowledge":approvals,"evaluation_passed":sum(evals),"evaluation_n":len(evals),"qa_review_count":qa[0],"team_review_means":dict(zip(("courtesy","clarity","accuracy","empathy","sop"),qa[1:]))}

def automatic(c,g,cid,query):
    r=case(c,g,cid)
    if r["status"]!="open" or r["role"] not in ROUTINE:
        return {"status":"human_review_required"}
    # Redaction placeholders cannot establish an exact safe match.
    q=redact(query)
    if q!=query.strip() or any(x in q for x in ("[EMAIL]","[NUMBER]","[LINK]")):
        return {"status":"human_review_required"}
    matches=retrieve(c,g,r["role"],q)
    for k in matches:
        if k["auto"] and k["question"].casefold()==q.casefold():
            evaluations=[x[0] for x in c.execute("SELECT passed FROM evaluation3 WHERE g=? AND knowledge_id=?",(g,k["id"]))]
            if len(evaluations)<3 or not all(evaluations): continue
            existing=c.execute("SELECT 1 FROM drafts3 WHERE case_id=? AND state='released'",(cid,)).fetchone()
            if existing:return {"status":"human_review_required","reason":"Response already released"}
            did=uid()
            c.execute("INSERT INTO drafts3 VALUES(?,?,?,?,?,?)",(did,cid,g,k["id"],"released",now()))
            audit(c,g,"routine_response_released",did,"integration")
            return {"status":"released","draft_id":did,"text":"Automated service assistant: "+k["answer"]}
    return {"status":"human_review_required"}
