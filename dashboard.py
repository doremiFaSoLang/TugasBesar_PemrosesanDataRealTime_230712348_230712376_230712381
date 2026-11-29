import os
import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text

st.set_page_config(page_title="Pemantauan Gempa USGS", layout="wide")
engine = create_engine(os.environ["DATABASE_URL"])
st.title("Dashboard Pemantauan Gempa Bumi")
with engine.connect() as c:
    last = c.execute(text("SELECT MAX(finished_at) FROM collection_session")).scalar()
    status = c.execute(text("""SELECT http_status,error_message
      FROM collection_session ORDER BY session_id DESC LIMIT 1""")).fetchone()
st.metric("Polling terakhir", str(last) if last else "Belum ada data")
st.write("Status sumber:", status[0] if status else "Belum ada sesi")
if status and status[1]:
    st.warning(status[1])
threshold = st.slider("Ambang magnitudo", 0.0, 8.0, 4.5, 0.1)
q = text("""WITH latest AS (
 SELECT *, ROW_NUMBER() OVER(PARTITION BY event_id ORDER BY revised_at DESC) rn
 FROM earthquake_version)
 SELECT event_id,event_time,magnitude,depth_km,place
 FROM latest WHERE rn=1 AND magnitude>=:m ORDER BY event_time DESC LIMIT 100""")
df = pd.read_sql(q, engine, params={"m":threshold})
st.subheader("Gempa terbaru")
st.dataframe(df, use_container_width=True)
if not df.empty:
    st.subheader("Sebaran kedalaman")
    st.bar_chart(df.groupby(pd.cut(df["depth_km"],[-1,70,300,10000],
                    labels=["Dangkal","Menengah","Dalam"]))["event_id"].count())
