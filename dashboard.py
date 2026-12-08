import os,hmac,io
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
load_dotenv()
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
import core,analytics as an
from access import parse_ids
st.set_page_config(page_title="Telegram Group Analytics 2.0",layout="wide")
st.title("Telegram Group Behavioural Analytics 2.0")
password=os.getenv("DASHBOARD_PASSWORD","")
if len(password)<12: st.error("Configure a dashboard password of at least 12 characters."); st.stop()
if not st.session_state.get("authenticated"):
    with st.form("login"):
        entered=st.text_input("Administrator password",type="password")
        if st.form_submit_button("Sign in"):
            if hmac.compare_digest(entered.encode(),password.encode()):
                st.session_state.authenticated=True; st.rerun()
            else: st.error("Invalid password")
    st.stop()
if st.sidebar.button("Sign out"):
    st.session_state.authenticated=False; st.rerun()
with core.connect() as c:
    groups=[r[0] for r in c.execute("SELECT id FROM groups WHERE enabled=1 ORDER BY id")]
if os.getenv("DATABASE")!="data/demo.db":
    groups=[g for g in groups if g in parse_ids(os.getenv("ALLOWED_GROUPS",""))]
if not groups: st.info("No enabled groups. Try demo.bat."); st.stop()
g=st.sidebar.selectbox("Authorised group",groups)
tz=os.getenv("TIMEZONE","Asia/Kuala_Lumpur")
zone=ZoneInfo(tz)
today=datetime.now(zone).date()
raw=core.fetch(g)
if not raw: st.info("No opted-in activity yet."); st.stop()
first=datetime.fromtimestamp(min(x[1] for x in raw),zone).date()
bounds=st.sidebar.date_input("Date range",(first,today),min_value=first,max_value=today)
if len(bounds)!=2: st.stop()
start,end=bounds
minimum=st.sidebar.slider("Minimum reply sample",10,50,10,5)
gap=st.sidebar.slider("Session gap (minutes)",15,120,30,15)
rows=[{"member":core.label(g,u),"ts":ts,"tone":tone,"recipient":core.label(g,target) if target is not None else None,"latency":lat} for u,ts,tone,target,lat in raw if start<=datetime.fromtimestamp(ts,zone).date()<=end]
if not rows: st.info("No data in selected range."); st.stop()
members=sorted({r["member"] for r in rows})
member=st.sidebar.selectbox("Analysis scope",["All members",*members])
view=rows if member=="All members" else [r for r in rows if r["member"]==member]
summary=pd.DataFrame(an.member_stats(rows,minimum,gap))
lat=an.latency_stats([r["latency"] for r in view if r["latency"] is not None],minimum)
a,b,c,d=st.columns(4)
a.metric("Observed messages",len(view)); b.metric("Active members",len({r["member"] for r in view})); c.metric("Explicit replies",lat["reply_samples"]); d.metric("Median reply",f'{lat["median_s"]:.1f}s' if lat["median_s"] is not None else "Limited sample")
st.caption("Only opted-in, observed messages. Unknown coverage, outages and partial days can affect all results. No personality, intent or mental-state inference.")
daily=pd.DataFrame(an.daily_series(view,start,end,tz))
# Exclude first and current day because capture may be partial.
complete=daily[(daily.date>first.isoformat())&(daily.date<today.isoformat())].to_dict("records")
comparison=an.compare_windows(complete)
changes=pd.DataFrame(an.shifts(complete))
df=pd.DataFrame(view)
df["date"]=pd.to_datetime(df.ts,unit="s",utc=True).dt.tz_convert(tz)
heat=pd.crosstab(df.date.dt.dayofweek,df.date.dt.hour).reindex(index=range(7),columns=range(24),fill_value=0)
heat.index=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
edge_list=an.interactions(rows)
edges=pd.DataFrame(edge_list,columns=["sender","recipient","replies","reverse_replies","reciprocity"])
if member!="All members": edges=edges[(edges.sender==member)|(edges.recipient==member)]
sess=an.sessions(rows,gap)
if member!="All members": sess=[s for s in sess if member in s["members"]]
session_df=pd.DataFrame([{**s,"start":datetime.fromtimestamp(s["start"],zone).isoformat(),"end":datetime.fromtimestamp(s["end"],zone).isoformat(),"members":", ".join(s["members"])} for s in sess])
tones=pd.DataFrame(an.tone_summary(view))
tabs=st.tabs(["Overview","Reply behaviour","Interactions","Sessions","Trends & changes","Language & tone","Reports"])
with tabs[0]:
    st.dataframe(summary if member=="All members" else summary[summary.member==member],hide_index=True)
    st.plotly_chart(px.line(daily,x="date",y="messages",title="Daily activity"),use_container_width=True)
    st.plotly_chart(px.imshow(heat,labels={"x":"Local hour","y":"Day","color":"Messages"},title="Activity heatmap"),use_container_width=True)
with tabs[1]:
    st.dataframe(pd.DataFrame([lat]),hide_index=True)
    st.caption("Percentiles and variability hidden below minimum sample; latency is time between explicit reply and retained referenced message, not time to read.")
    if lat["median_s"] is not None:
        st.plotly_chart(px.histogram(df.dropna(subset=["latency"]),x="latency",nbins=30,title="Reply latency distribution (seconds)"),use_container_width=True)
with tabs[2]:
    st.dataframe(edges,hide_index=True)
    if not edges.empty:
        names=sorted(set(edges.sender)|set(edges.recipient))
        st.plotly_chart(go.Figure(go.Sankey(node={"label":names},link={"source":[names.index(x) for x in edges.sender],"target":[names.index(x) for x in edges.recipient],"value":edges.replies.tolist()})).update_layout(title="Directed explicit reply relationships"),use_container_width=True)
    st.caption("Reciprocity is 2 × smaller directional count / total; low counts are unstable. Not relationship quality.")
with tabs[3]:
    st.metric("Observed group sessions" if member=="All members" else "Group sessions participated in",len(sess))
    st.dataframe(session_df,hide_index=True)
    st.caption("Sessions are inferred from gaps in observed group messages; duration is first-to-last observed message.")
with tabs[4]:
    st.dataframe(pd.DataFrame([comparison]),hide_index=True)
    trend=daily.assign(date=pd.to_datetime(daily.date)).set_index("date")
    for freq,title in [("W-MON","Weekly"),("MS","Monthly")]:
        agg=trend.resample(freq).sum().reset_index()
        st.plotly_chart(px.bar(agg,x="date",y="messages",title=title+" observed counts (edge periods may be partial)"),use_container_width=True)
    st.subheader("Exploratory activity change flags")
    st.dataframe(changes,hide_index=True)
    st.caption("Adjacent 7-day windows, absolute standardized difference ≥3. Overlapping screens are not independent tests; zero variance omitted. Not proof of a meaningful personal change.")
with tabs[5]:
    st.plotly_chart(px.bar(tones,x="tone",y="count",title="Estimated tone"),use_container_width=True)
    st.dataframe(tones,hide_index=True)
    st.caption("English, Malay, Tamil and mixed-language heuristic or optional local model. Unknown is retained. No validated confidence probabilities.")
with tabs[6]:
    selected=summary if member=="All members" else summary[summary.member==member]
    tables={"Member stats":selected,"Reply stats":pd.DataFrame([lat]),"Daily counts":daily,"Heatmap":heat.reset_index(),"Interactions":edges,"Sessions":session_df,"Baseline":pd.DataFrame([comparison]),"Change flags":changes,"Tone":tones}
    out=io.BytesIO()
    with pd.ExcelWriter(out,engine="openpyxl") as writer:
        for name,table in tables.items(): table.to_excel(writer,index=False,sheet_name=name)
    st.download_button("Download Excel report",out.getvalue(),"analytics-v2.xlsx")
    pdf=io.BytesIO(); cv=canvas.Canvas(pdf,pagesize=A4); y=790
    def line(s):
        global y
        if y<60: cv.showPage(); y=790
        cv.drawString(40,y,str(s)[:100]); y-=16
    line("Telegram Group Analytics 2.0 - Administrator report")
    line(f"Group {g} | {start} to {end} | {tz}"); line(f"Scope: {member}")
    line(f"Observed messages: {len(view)} | Explicit replies: {lat['reply_samples']}")
    line(f"Reply median: {lat['median_s']} | {lat['sample_status']}")
    line(f"Observed sessions: {len(sess)} | Exploratory change flags: {len(changes)}")
    for k,v in comparison.items(): line(f"{k}: {v}")
    for r in selected.to_dict("records"):
        line(f"{r['member']}: {r['messages']} messages, {r['reply_samples']} replies")
    for r in tones.to_dict("records"): line(f"Tone {r['tone']}: {r['count']}")
    line("Observational data only; capture may be incomplete.")
    cv.save()
    st.download_button("Download PDF summary",pdf.getvalue(),"analytics-v2.pdf",mime="application/pdf")
