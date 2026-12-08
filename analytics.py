"""Dependency-free descriptive analytics. No inference about personal intent."""
from statistics import median,mean,stdev
from collections import Counter,defaultdict
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from math import sqrt

def percentile(values,p):
    a=sorted(values)
    if not a: return None
    k=(len(a)-1)*p
    i=int(k)
    return a[i]+(a[min(i+1,len(a)-1)]-a[i])*(k-i)

def latency_stats(values,minimum=10):
    a=list(values)
    result={"reply_samples":len(a),"sample_status":"sufficient descriptive sample" if len(a)>=minimum else "limited sample"}
    for key in ("mean_s","median_s","p25_s","p75_s","p90_s","iqr_s","sd_s"):
        result[key]=None
    if len(a)<minimum: return result
    result.update(mean_s=mean(a),median_s=median(a),p25_s=percentile(a,.25),p75_s=percentile(a,.75),p90_s=percentile(a,.9),iqr_s=percentile(a,.75)-percentile(a,.25),sd_s=stdev(a) if len(a)>1 else None)
    return result

def sessions(rows,gap_minutes=30):
    """Group sessions defined by gaps in observed messages, not true conversation boundaries."""
    chunks=[]
    for r in sorted(rows,key=lambda x:x["ts"]):
        if not chunks or r["ts"]-chunks[-1][-1]["ts"]>gap_minutes*60: chunks.append([])
        chunks[-1].append(r)
    return [{"start":c[0]["ts"],"end":c[-1]["ts"],"duration_minutes":(c[-1]["ts"]-c[0]["ts"])/60,
             "messages":len(c),"participants":len({r["member"] for r in c}),"members":sorted({r["member"] for r in c})} for c in chunks]

def interactions(rows):
    edges=Counter((r["member"],r["recipient"]) for r in rows if r.get("latency") is not None and r.get("recipient") and r["member"]!=r["recipient"])
    return [{"sender":a,"recipient":b,"replies":n,"reverse_replies":edges[b,a],
             "reciprocity":round(2*min(n,edges[b,a])/(n+edges[b,a]),3)} for (a,b),n in sorted(edges.items())]

def member_stats(rows,minimum=10,gap_minutes=30):
    by=defaultdict(list)
    for row in rows: by[row["member"]].append(row)
    s=sessions(rows,gap_minutes)
    edges=interactions(rows)
    result=[]
    for member,items in sorted(by.items()):
        lat=[x["latency"] for x in items if x.get("latency") is not None]
        incoming=sum(e["replies"] for e in edges if e["recipient"]==member)
        result.append({"member":member,"messages":len(items),"share_pct":100*len(items)/len(rows),
                       "observed_reply_pct":100*len(lat)/len(items),"incoming_replies":incoming,
                       "sessions_participated":sum(member in x["members"] for x in s),
                       **latency_stats(lat,minimum)})
    return result

def daily_series(rows,start,end,tz="Asia/Kuala_Lumpur"):
    zone=ZoneInfo(tz)
    counts=Counter(datetime.fromtimestamp(r["ts"],zone).date() for r in rows)
    return [{"date":(start+timedelta(days=i)).isoformat(),"messages":counts[start+timedelta(days=i)]} for i in range((end-start).days+1)]

def compare_windows(daily,window=7):
    """Equal contiguous windows; no significance claims."""
    if len(daily)<2*window: return {"status":"insufficient complete days"}
    old=[r["messages"] for r in daily[-2*window:-window]]
    new=[r["messages"] for r in daily[-window:]]
    a,b=mean(old),mean(new)
    return {"status":"descriptive comparison","prior_daily_mean":a,"recent_daily_mean":b,"absolute_change":b-a,
            "percent_change":100*(b-a)/a if a else None,"days_per_window":window}

def shifts(daily,window=7,threshold=3):
    """Adjacent-window screening; not a hypothesis test."""
    out=[]
    for i in range(2*window,len(daily)+1):
        a=[r["messages"] for r in daily[i-2*window:i-window]]
        b=[r["messages"] for r in daily[i-window:i]]
        se=sqrt(stdev(a)**2/window+stdev(b)**2/window)
        delta=mean(b)-mean(a)
        if se>0 and abs(delta)/se>=threshold:
            out.append({"window_end":daily[i-1]["date"],"prior_mean":mean(a),"recent_mean":mean(b),"screening_score":delta/se})
    return out

def tone_summary(rows):
    counts=Counter(r.get("tone","unknown") for r in rows)
    return [{"tone":k,"count":counts[k],"percent":100*counts[k]/len(rows) if rows else 0} for k in ("positive","negative","neutral","unknown")]
