import os, time, logging
from datetime import datetime, timezone
import requests
import psycopg2
from psycopg2.extras import execute_values

URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
DATABASE_URL = os.environ["DATABASE_URL"]
INTERVAL = 60
logging.basicConfig(filename="collector.log", level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s")

def parse_time(ms):
    if ms is None:
        return None
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc)

def collect_once(conn):
    started = datetime.now(timezone.utc)
    received = inserted = 0
    status = None
    error = None
    cur = conn.cursor()
    cur.execute("""INSERT INTO collection_session(started_at)
                   VALUES (%s) RETURNING session_id""", (started,))
    session_id = cur.fetchone()[0]
    conn.commit()
    try:
        response = requests.get(URL, timeout=20)
        status = response.status_code
        response.raise_for_status()
        payload = response.json()
        features = payload.get("features", [])
        received = len(features)
        now = datetime.now(timezone.utc)
        rows = []
        for feature in features:
            props = feature.get("properties") or {}
            geom = feature.get("geometry") or {}
            coords = geom.get("coordinates") or [None, None, None]
            event_id = feature.get("id")
            revised = parse_time(props.get("updated"))
            if not event_id or revised is None:
                logging.warning("Rejected feature without id/updated: %s", feature)
                continue
            cur.execute("""INSERT INTO earthquake(event_id)
                           VALUES (%s) ON CONFLICT (event_id) DO NOTHING""", (event_id,))
            rows.append((event_id, revised, parse_time(props.get("time")),
                         props.get("mag"), coords[2] if len(coords)>2 else None,
                         props.get("place"), coords[0] if len(coords)>0 else None,
                         coords[1] if len(coords)>1 else None, props.get("status"),
                         now, session_id))
        if rows:
            execute_values(cur, """INSERT INTO earthquake_version
              (event_id,revised_at,event_time,magnitude,depth_km,place,longitude,latitude,
               status,received_at,session_id) VALUES %s
              ON CONFLICT (event_id,revised_at) DO NOTHING""", rows)
            inserted = cur.rowcount
        conn.commit()
        logging.info("session=%s received=%s inserted=%s", session_id, received, inserted)
    except Exception as exc:
        conn.rollback()
        error = str(exc)
        logging.exception("Collection failed")
    finally:
        cur.execute("""UPDATE collection_session
          SET finished_at=%s,http_status=%s,received_count=%s,
              inserted_count=%s,error_message=%s WHERE session_id=%s""",
          (datetime.now(timezone.utc), status, received, inserted, error, session_id))
        conn.commit()
        cur.close()

if __name__ == "__main__":
    conn = psycopg2.connect(DATABASE_URL)
    try:
        while True:
            collect_once(conn)
            time.sleep(INTERVAL)
    finally:
        conn.close()
