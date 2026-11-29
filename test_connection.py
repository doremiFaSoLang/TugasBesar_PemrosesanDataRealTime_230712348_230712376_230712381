
import os
import psycopg2

try:
    database_url = os.environ["DATABASE_URL"]

    conn = psycopg2.connect(database_url)

    cur = conn.cursor()
    cur.execute("SELECT current_database();")

    database_name = cur.fetchone()[0]

    print("Koneksi PostgreSQL berhasil!")
    print("Database yang terhubung:", database_name)

    cur.close()
    conn.close()

except Exception as error:
    print("Koneksi gagal!")
    print("Penyebab:", error)
