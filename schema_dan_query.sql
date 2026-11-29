CREATE TABLE IF NOT EXISTS earthquake (
    event_id VARCHAR(32) PRIMARY KEY,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS collection_session (
    session_id BIGSERIAL PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    http_status INTEGER,
    received_count INTEGER NOT NULL DEFAULT 0,
    inserted_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT
);

CREATE TABLE IF NOT EXISTS earthquake_version (
    event_id VARCHAR(32) NOT NULL REFERENCES earthquake(event_id),
    revised_at TIMESTAMPTZ NOT NULL,
    event_time TIMESTAMPTZ,
    magnitude NUMERIC(4,2),
    depth_km NUMERIC(8,3),
    place TEXT,
    longitude DOUBLE PRECISION,
    latitude DOUBLE PRECISION,
    status VARCHAR(30),
    received_at TIMESTAMPTZ NOT NULL,
    session_id BIGINT REFERENCES collection_session(session_id),
    PRIMARY KEY (event_id, revised_at),
    CHECK (magnitude IS NULL OR magnitude BETWEEN -2 AND 10),
    CHECK (latitude IS NULL OR latitude BETWEEN -90 AND 90),
    CHECK (longitude IS NULL OR longitude BETWEEN -180 AND 180)
);

CREATE INDEX IF NOT EXISTS idx_eqv_revised ON earthquake_version(revised_at DESC);
CREATE INDEX IF NOT EXISTS idx_eqv_event_time ON earthquake_version(event_time DESC);
CREATE INDEX IF NOT EXISTS idx_eqv_magnitude ON earthquake_version(magnitude);

-- Query 1: gempa terbaru di atas ambang magnitudo
SELECT event_id, event_time, revised_at, magnitude, depth_km, place
FROM (
  SELECT ev.*, ROW_NUMBER() OVER
    (PARTITION BY event_id ORDER BY revised_at DESC) AS rn
  FROM earthquake_version ev
) latest
WHERE rn = 1 AND magnitude >= 4.5
ORDER BY event_time DESC;

-- Query 2: rekap per jam dan kelas kedalaman (versi terbaru saja)
WITH latest AS (
  SELECT *, ROW_NUMBER() OVER
    (PARTITION BY event_id ORDER BY revised_at DESC) AS rn
  FROM earthquake_version
)
SELECT date_trunc('hour', event_time) AS jam,
       CASE WHEN depth_km < 70 THEN 'Dangkal'
            WHEN depth_km < 300 THEN 'Menengah'
            ELSE 'Dalam' END AS kelas_kedalaman,
       COUNT(*) AS jumlah_gempa
FROM latest
WHERE rn = 1 AND event_time IS NOT NULL AND depth_km IS NOT NULL
GROUP BY 1, 2
ORDER BY 1, 2;

-- Query 3: riwayat magnitudo suatu kejadian
SELECT event_id, revised_at, magnitude, depth_km, place, status
FROM earthquake_version
WHERE event_id = 'ISI_EVENT_ID'
ORDER BY revised_at;
