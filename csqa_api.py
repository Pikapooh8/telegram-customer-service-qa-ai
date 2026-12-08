import os
from contextlib import contextmanager
from fastapi import APIRouter,HTTPException,Depends,Security
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
from pydantic import BaseModel,Field
import core,service as s
from access import parse_ids,valid_key
router=APIRouter(prefix="/v3")
bearer=HTTPBearer(auto_error=False)
def actor(cred:HTTPAuthorizationCredentials|None=Security(bearer)):
    token=cred.credentials if cred else ""
    for role in ("supervisor","agent","integration"):
        if valid_key(token,os.getenv("CSQA_"+role.upper()+"_KEY","")):return role
    raise HTTPException(401,"Unauthorized")
def scope(g,role,roles):
    if role not in roles:raise HTTPException(403,"Not permitted")
    if g not in parse_ids(os.getenv("ALLOWED_GROUPS","")) or g not in parse_ids(os.getenv("CSQA_ALLOWED_GROUPS","")):raise HTTPException(404,"Group unavailable")
    with core.connect() as c:
        if not c.execute("SELECT 1 FROM groups WHERE id=? AND enabled=1",(g,)).fetchone():raise HTTPException(404,"Group unavailable")
@contextmanager
def db(g,role,roles):
    scope(g,role,roles)
    try:
        with core.connect() as c:
            s.init(c)
            c.execute("BEGIN IMMEDIATE") if not c.in_transaction else None
            if not c.execute("SELECT 1 FROM groups WHERE id=? AND enabled=1",(g,)).fetchone():raise HTTPException(404,"Group unavailable")
            yield c
    except ValueError as e:raise HTTPException(400,str(e)) from e
A=("agent","supervisor","integration"); S=("supervisor",)
class NewCase(BaseModel):
    role:str
    category:str=Field(max_length=100)
    consent:bool=False
class Event(BaseModel):
    kind:str
    value:int|None=None
class Candidate(BaseModel):
    role:str
    question:str=Field(min_length=1,max_length=2000)
    answer:str=Field(min_length=1,max_length=4000)
    source:str=Field(max_length=120)
    authorized:bool=False
class Approval(BaseModel):
    decision:str
    auto:bool=False
class Query(BaseModel):
    question:str=Field(min_length=1,max_length=2000)
class QA(BaseModel):
    courtesy:int=Field(ge=1,le=5)
    clarity:int=Field(ge=1,le=5)
    accuracy:int=Field(ge=1,le=5)
    empathy:int=Field(ge=1,le=5)
    sop:int=Field(ge=1,le=5)
    notes:str=Field(max_length=1000)
class Evaluation(BaseModel):
    passed:bool
@router.post("/groups/{g}/cases")
def create(g:int,p:NewCase,role=Depends(actor)):
    with db(g,role,A) as c:return {"id":s.create_case(c,g,p.role,p.category,p.consent)}
@router.get("/groups/{g}/cases/{cid}")
def read(g:int,cid:str,role=Depends(actor)):
    with db(g,role,A) as c:return s.case(c,g,cid)
@router.post("/groups/{g}/cases/{cid}/event")
def event(g:int,cid:str,p:Event,role=Depends(actor)):
    with db(g,role,A) as c:
        if p.kind=="csat" and role!="integration":raise HTTPException(403,"Verified feedback via integration only")
        s.event(c,g,cid,p.kind,role,p.value);return s.case(c,g,cid)
@router.post("/groups/{g}/cases/{cid}/qa")
def qa(g:int,cid:str,p:QA,role=Depends(actor)):
    with db(g,role,S) as c:
        s.case(c,g,cid);rid=s.uid()
        c.execute("INSERT INTO qa3 VALUES(?,?,?,?,?,?,?,?,?,?)",(rid,cid,role,p.courtesy,p.clarity,p.accuracy,p.empathy,p.sop,s.redact(p.notes),s.now()))
        s.audit(c,g,"case_qa",rid,role);return {"id":rid}
@router.post("/groups/{g}/knowledge")
def knowledge(g:int,p:Candidate,role=Depends(actor)):
    with db(g,role,A) as c:return {"id":s.candidate(c,g,p.role,p.question,p.answer,p.source,p.authorized)}
@router.get("/groups/{g}/knowledge")
def list_k(g:int,role=Depends(actor)):
    with db(g,role,S) as c:
        c.row_factory=__import__('sqlite3').Row
        return {"knowledge":[dict(r) for r in c.execute("SELECT id,role,question,answer,source,state,auto FROM kb3 WHERE g=?",(g,))]}
@router.post("/groups/{g}/knowledge/{kid}/review")
def review(g:int,kid:str,p:Approval,role=Depends(actor)):
    with db(g,role,S) as c:s.approve(c,g,kid,p.decision,p.auto);return {"status":p.decision}
@router.post("/groups/{g}/knowledge/{kid}/evaluate")
def evaluate(g:int,kid:str,p:Evaluation,role=Depends(actor)):
    with db(g,role,S) as c:
        s.knowledge(c,g,kid);eid=s.uid();c.execute("INSERT INTO evaluation3 VALUES(?,?,?,?,?)",(eid,g,kid,int(p.passed),s.now()));s.audit(c,g,"evaluation",eid,role);return {"id":eid}
@router.post("/groups/{g}/cases/{cid}/draft")
def draft(g:int,cid:str,p:Query,role=Depends(actor)):
    with db(g,role,A) as c:return s.draft(c,g,cid,p.question)
@router.post("/groups/{g}/drafts/{did}/release")
def release(g:int,did:str,role=Depends(actor)):
    with db(g,role,S) as c:return s.authorize_draft(c,g,did)
@router.get("/groups/{g}/metrics")
def metrics(g:int,role=Depends(actor)):
    with db(g,role,S) as c:return s.metrics(c,g)
@router.get("/groups/{g}/audit")
def audit(g:int,role=Depends(actor)):
    with db(g,role,S) as c:
        c.row_factory=__import__('sqlite3').Row
        return {"events":[dict(r) for r in c.execute("SELECT * FROM audit3 WHERE g=? ORDER BY ts DESC LIMIT 500",(g,))]}
class Extract(BaseModel):
    text:str=Field(min_length=1,max_length=8000)
    authorized:bool=False
class Copilot(BaseModel):
    question:str=Field(min_length=1,max_length=2000)
    language:str="English"
@router.post("/groups/{g}/extract")
def extract(g:int,p:Extract,role=Depends(actor)):
    scope(g,role,A)
    if not p.authorized:raise HTTPException(400,"Authorized source required")
    import local_ai
    try:return {"proposal":s.redact(local_ai.extract(p.text)),"status":"unreviewed; manually submit generic Q&A candidate"}
    except ValueError as e:raise HTTPException(503,str(e))
    except Exception:raise HTTPException(503,"Local model unavailable")
@router.post("/groups/{g}/cases/{cid}/copilot")
def copilot(g:int,cid:str,p:Copilot,role=Depends(actor)):
    if p.language not in ("English","Malay","Tamil","Manglish"):raise HTTPException(400,"Unsupported language")
    with db(g,role,A) as c:
        r=s.case(c,g,cid)
        matches=s.retrieve(c,g,r["role"],p.question)
        if not matches or matches[0]["similarity"]<.65:
            return {"status":"human_review_required","reason":"No sufficiently similar approved reference"}
        kid=matches[0]["id"]; answer=matches[0]["answer"]
        s.audit(c,g,"copilot_requested",cid,role)
    import local_ai
    try:return {"draft":s.redact(local_ai.copilot(p.question,answer,p.language)),"reference":kid,"status":"unreviewed; human must verify and send"}
    except ValueError as e:raise HTTPException(503,str(e))
    except Exception:raise HTTPException(503,"Local model unavailable")
@router.get("/groups/{g}/cases")
def list_cases(g:int,role=Depends(actor)):
    with db(g,role,A) as c:
        c.row_factory=__import__('sqlite3').Row
        return {"cases":[dict(r) for r in c.execute("SELECT * FROM cases3 WHERE g=? ORDER BY created DESC LIMIT 500",(g,))]}
@router.get("/groups/{g}/reports/{fmt}")
def report(g:int,fmt:str,role=Depends(actor)):
    import io,json
    from fastapi.responses import Response
    with db(g,role,S) as c: m=s.metrics(c,g)
    if fmt=="xlsx":
        import openpyxl
        w=openpyxl.Workbook(); sh=w.active;sh.title="Team metrics";sh.append(["Metric","Value"])
        for k,v in m.items():sh.append([k,json.dumps(v) if isinstance(v,dict) else v])
        out=io.BytesIO();w.save(out);mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif fmt=="pdf":
        from reportlab.pdfgen import canvas
        out=io.BytesIO();cv=canvas.Canvas(out);cv.drawString(40,800,"Customer Service QA — Team report");y=780
        for k,v in m.items():
            if y<60:cv.showPage();y=800
            cv.drawString(40,y,f"{k}: {v}"[:110]);y-=19
        cv.save();mime="application/pdf"
    else:raise HTTPException(404,"Report unavailable")
    return Response(out.getvalue(),media_type=mime,headers={"Content-Disposition":f'attachment; filename="team-report.{fmt}"'})

@router.post("/groups/{g}/cases/{cid}/automatic")
def automatic(g:int,cid:str,p:Query,role=Depends(actor)):
    with db(g,role,("integration",)) as c:return s.automatic(c,g,cid,p.question)
