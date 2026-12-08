import os
import time
import threading
import psycopg2
import redis
from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel

SERVER_NAME = os.getenv("SERVER_NAME", "app-1")
MACHINE_ID = int(os.getenv("MACHINE_ID", "1"))
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_NAME = os.getenv("DB_NAME", "urlshortener")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASS = os.getenv("DB_PASS", "postgres")

app = FastAPI(title="URL Shortener HLD Lab")

# --- 1. Snowflake-Style Unique ID Generator + Base62 Encoder ---
BASE62_CHARS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
EPOCH = 1700000000000  # Custom epoch (ms)
_lock = threading.Lock()
_last_ts = -1
_seq = 0


def generate_snowflake_id() -> int:
    global _last_ts, _seq
    with _lock:
        ts = int(time.time() * 1000)
        if ts == _last_ts:
            _seq = (_seq + 1) & 0xFFF  # 12-bit sequence (4096 IDs/ms)
            if _seq == 0:
                while ts <= _last_ts:
                    ts = int(time.time() * 1000)
        else:
            _seq = 0
        _last_ts = ts
        return ((ts - EPOCH) << 17) | (MACHINE_ID << 12) | _seq


def encode_base62(num: int) -> str:
    if num == 0:
        return BASE62_CHARS[0]
    chars = []
    while num > 0:
        chars.append(BASE62_CHARS[num % 62])
        num //= 62
    return "".join(reversed(chars))


# --- 2. Database & Redis Connections ---
cache = redis.Redis(host=REDIS_HOST, port=6379, decode_responses=True)


def get_db_conn():
    return psycopg2.connect(host=DB_HOST, dbname=DB_NAME, user=DB_USER, password=DB_PASS)


@app.on_event("startup")
def init_db():
    for _ in range(10):
        try:
            conn = get_db_conn()
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS urls (
                        id BIGINT PRIMARY KEY,
                        short_code VARCHAR(16) UNIQUE NOT NULL,
                        long_url TEXT NOT NULL,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    );
                    """
                )
            conn.commit()
            conn.close()
            return
        except Exception:
            time.sleep(2)


class ShortenRequest(BaseModel):
    long_url: str


# --- 3. Simple Browser UI for Tracing ---
@app.get("/", response_class=HTMLResponse)
def home():
    return """
    <html>
      <head><title>URL Shortener HLD Lab</title></head>
      <body style="font-family: sans-serif; max-width: 620px; margin: 50px auto; line-height: 1.6;">
        <h2>🔗 URL Shortener — HLD Lab</h2>
        <p>Open DevTools (<b>Network Tab</b>) to see <code>X-App-Server</code> and <code>X-Cache</code> headers!</p>
        <input id="url" type="text" placeholder="https://www.google.com" style="width: 72%; padding: 8px;" />
        <button onclick="shorten()" style="padding: 8px 16px;">Shorten</button>
        <div id="result" style="margin-top: 20px;"></div>
        <script>
          async function shorten() {
            const long_url = document.getElementById("url").value;
            const res = await fetch("/api/v1/shorten", {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: JSON.stringify({ long_url })
            });
            const data = await res.json();
            const server = res.headers.get("X-App-Server");
            document.getElementById("result").innerHTML =
              `<p><b>Short URL:</b> <a href="/${data.short_code}?mode=302" target="_blank">http://localhost:8080/${data.short_code}</a></p>
               <p><b>Handled by:</b> ${server} | <b>Snowflake ID:</b> ${data.id}</p>`;
          }
        </script>
      </body>
    </html>
    """


# --- 4. Write API: Create Short URL ---
@app.post("/api/v1/shorten")
def shorten_url(req: ShortenRequest, response: Response):
    if not req.long_url.startswith(("http://", "https://")):
        raise HTTPException(status_code=400, detail="URL must start with http:// or https://")

    uid = generate_snowflake_id()
    short_code = encode_base62(uid)

    conn = get_db_conn()
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO urls (id, short_code, long_url) VALUES (%s, %s, %s)",
            (uid, short_code, req.long_url),
        )
    conn.commit()
    conn.close()

    response.headers["X-App-Server"] = SERVER_NAME
    return {
        "id": uid,
        "short_code": short_code,
        "short_url": f"http://localhost:8080/{short_code}",
        "served_by": SERVER_NAME,
    }


# --- 5. Read API: Redirect (Cache-Aside Pattern) ---
@app.get("/{short_code}")
def redirect_url(short_code: str, mode: int = 301):
    # Step 1: Check Redis Cache first
    long_url = cache.get(short_code)
    cache_status = "HIT"

    # Step 2: On Cache Miss, query Database and populate Redis
    if not long_url:
        cache_status = "MISS"
        conn = get_db_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT long_url FROM urls WHERE short_code = %s", (short_code,))
            row = cur.fetchone()
        conn.close()

        if not row:
            raise HTTPException(status_code=404, detail="Short URL not found")

        long_url = row[0]
        cache.set(short_code, long_url, ex=3600)  # Cache for 1 hour

    status = 302 if mode == 302 else 301
    return RedirectResponse(
        url=long_url,
        status_code=status,
        headers={"X-App-Server": SERVER_NAME, "X-Cache": cache_status},
    )
