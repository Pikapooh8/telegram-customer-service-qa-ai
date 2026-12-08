"""Read-only server-to-server analytics API. Never returns raw messages or Telegram member IDs."""
import os
from datetime import date,datetime,timedelta
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
load_dotenv()
from fastapi import FastAPI,Depends,HTTPException,Query,Security,Response
from fastapi.security import HTTPBearer,HTTPAuthorizationCredentials
import core,analytics as an
from access import parse_ids,valid_key,visible_groups
app=FastAPI(title="Telegram Analytics Integration",version="3.0",docs_url=None,redoc_url=None,openapi_url=None)
bearer=HTTPBearer(auto_error=False)
def auth(response:Response,cred:HTTPAuthorizationCredentials|None=Security(bearer)):
    response.headers["Cache-Control"]="no-store"
    if not valid_key(cred.credentials if cred else "",os.getenv("API_KEY","")):
        raise HTTPException(401,"Unauthorized",headers={"WWW-Authenticate":"Bearer","Cache-Control":"no-store"})
def groups():
    with core.connect() as c:
        enabled=[r[0] for r in c.execute("SELECT id FROM groups WHERE enabled=1")]
    return visible_groups(enabled,parse_ids(os.getenv("ALLOWED_GROUPS","")),parse_ids(os.getenv("API_ALLOWED_GROUPS","")))
def context(group_id:int,start:date|None=Query(None),end:date|None=Query(None)):
    if group_id not in groups(): raise HTTPException(404,"Group unavailable")
    tz=os.getenv("TIMEZONE","Asia/Kuala_Lumpur"); zone=ZoneInfo(tz)
    today=datetime.now(zone).date()
    start=start or today-timedelta(days=29); end=end or today
    if end<start or end>today or (end-start).days>90: raise HTTPException(422,"Invalid date range (maximum 91 days)")
    raw=core.fetch(group_id)
    rows=[{"member":core.label(group_id,u),"ts":ts,"tone":tone,"recipient":core.label(group_id,target) if target is not None else None,"latency":lat} for u,ts,tone,target,lat in raw if start<=datetime.fromtimestamp(ts,zone).date()<=end]
    return rows,start,end,tz
@app.get("/health")
def health(): return {"status":"ok"}
@app.get("/v1/groups",dependencies=[Depends(auth)])
def list_groups(): return {"groups":groups()}
@app.get("/v1/groups/{group_id}/summary",dependencies=[Depends(auth)])
def summary(ctx=Depends(context)):
    rows,start,end,tz=ctx
    return {"start":str(start),"end":str(end),"timezone":tz,"observed_messages":len(rows),"active_members":len({r["member"] for r in rows}),"reply_latency":an.latency_stats([r["latency"] for r in rows if r["latency"] is not None]),"tone":an.tone_summary(rows),"coverage":"Observed consenting members only; missing capture possible."}
@app.get("/v1/groups/{group_id}/members",dependencies=[Depends(auth)])
def members(ctx=Depends(context)): return {"members":an.member_stats(ctx[0])}
@app.get("/v1/groups/{group_id}/interactions",dependencies=[Depends(auth)])
def interactions(ctx=Depends(context)): return {"interactions":an.interactions(ctx[0])}
@app.get("/v1/groups/{group_id}/sessions",dependencies=[Depends(auth)])
def sessions(ctx=Depends(context)): 
    return {"sessions":an.sessions(ctx[0])}
@app.get("/v1/groups/{group_id}/trends",dependencies=[Depends(auth)])
def trends(ctx=Depends(context)):
    rows,start,end,tz=ctx
    daily=an.daily_series(rows,start,end,tz)
    zone=ZoneInfo(tz)
    first=datetime.fromtimestamp(min(r["ts"] for r in rows),zone).date() if rows else end
    complete=[r for r in daily if first.isoformat()<r["date"]<datetime.now(zone).date().isoformat()]
    return {"daily":daily,"baseline":an.compare_windows(complete),"change_flags":an.shifts(complete)}

from csqa_api import router as csqa_router
app.include_router(csqa_router)
@app.middleware("http")
async def no_cache(request,call_next):
    response=await call_next(request)
    response.headers["Cache-Control"]="no-store"
    return response
from pathlib import Path
from fastapi.responses import HTMLResponse
@app.get("/qa",response_class=HTMLResponse)
def qa_dashboard():
    return (Path(__file__).parent/"web"/"index.html").read_text(encoding="utf-8")
