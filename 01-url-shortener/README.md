# 🔗 01 — URL Shortener (TinyURL / Bit.ly)

A complete High-Level Design breakdown + **runnable local lab** with **Nginx Load Balancer**, **2 Stateless App Servers**, **Redis Cache**, and **PostgreSQL** so you can trace every `POST` and `GET` request in your browser.

---

## 1. Requirements & Scope (Step 1 — ASK)

### Functional Requirements
1. **Shorten URL:** Given a long URL, generate a unique 7-character short URL.
2. **Redirect:** Clicking the short URL redirects the user to the original long URL.
3. **Expiration:** Links expire after a default retention period (10 years).

### Non-Functional Requirements
* **Ultra-Low Latency:** Redirects must complete in **< 50 ms**.
* **High Availability (AP):** 99.99% availability (existing links must never break; eventual consistency for newly created links across replicas is acceptable).
* **Heavily Read-Dominant:** 10:1 Read-to-Write ratio.

---

## 2. Back-of-the-Envelope Estimation

* **Inputs:** `100 Million` new URLs/day | `10:1` Read:Write ratio | `500 bytes` per record | `10 years` retention.

| Metric | Calculation | Result |
| :--- | :--- | :--- |
| **Avg Write QPS** | $100\text{M} \div 100,000\text{ sec}$ | **1,000 writes/sec** (Peak: **3K/sec**) |
| **Avg Read QPS** | $1,000 \times 10$ | **10,000 reads/sec** (Peak: **30K/sec**) |
| **Daily Storage** | $100\text{M} \times 500\text{ bytes}$ | **50 GB/day** |
| **10-Year Storage** | $50\text{ GB} \times 365 \times 10$ | **~182.5 TB** |
| **Redis Cache (80-20 Rule)** | $20\% \times (10^4 \times 10^5) \times 500\text{ B}$ | **100 GB RAM** |

### What the Math Proves
1. **30,000 Peak Reads/sec + < 50ms latency** $\rightarrow$ Must put **Redis Cache** (100 GB RAM) in front of the database.
2. **182.5 TB Storage + simple `short_code → long_url` lookup** $\rightarrow$ Exceeds a single SQL node (~5 TB limit); in production, use **Cassandra / DynamoDB** (horizontally scalable NoSQL). *(In this local lab, we run PostgreSQL so you can inspect SQL tables easily).*

---

## 3. High-Level Architecture (Step 2 — DRAW)

```mermaid
flowchart TD
    C["📱 CLIENT (Browser / curl)\nHTTPS Requests"]
    LB["⚖️ LOAD BALANCER (Nginx)\nDistributes traffic across App Servers"]
    AS1["🖥️ APP SERVER 1 (FastAPI)\nSnowflake ID + Base62"]
    AS2["🖥️ APP SERVER 2 (FastAPI)\nSnowflake ID + Base62"]
    RED[("⚡ REDIS CACHE\nHot short_code → long_url")]
    DB[("🗄️ DATABASE\nProd: Cassandra (182.5 TB) | Lab: PostgreSQL")]

    C ==> LB
    LB ==> AS1
    LB ==> AS2
    AS1 ==>|"1. Read Cache"| RED
    AS2 ==>|"1. Read Cache"| RED
    AS1 ==>|"2. Write / Cache Miss"| DB
    AS2 ==>|"2. Write / Cache Miss"| DB
```

### APIs
* **Create Short URL:** `POST /api/v1/shorten` with `{ "long_url": "https://..." }` $\rightarrow$ returns `short_code`.
* **Redirect:** `GET /{short_code}` $\rightarrow$ returns **HTTP 301/302** with `Location: https://...`.

---

## 4. Deep Dive & Key Trade-Offs (Step 3 — DEEP)

### A. Short Code Generation: `Snowflake ID + Base62` vs `MD5`
* **Why not `MD5(long_url)`?** Chopping MD5 to 7 chars causes **hash collisions** (two different URLs producing the same 7 chars), forcing a slow DB check on every write.
* **Our choice (`Snowflake ID + Base62`):**
  * Generate a globally unique 64-bit integer ID (timestamp + machine ID + sequence) $\rightarrow$ zero coordination, zero collisions.
  * Encode that number in **Base62** (`0-9`, `a-z`, `A-Z` = 62 chars).
  * $62^7 \approx \mathbf{3.5 \text{ Trillion}}$ unique 7-character codes — plenty for decades!

### B. HTTP 301 vs. HTTP 302 Redirect
| Status | Meaning | Browser Behavior | Best For |
| :--- | :--- | :--- | :--- |
| **301 Moved Permanently** | Permanent redirect | Browser **caches** it; future clicks skip our server | **Maximum speed & lowest server cost** |
| **302 Found** | Temporary redirect | Browser **never caches**; every click hits our server | **Click analytics** (counting clicks, location, device) |

---

## 5. Run & Trace This Lab Locally (Docker)

### Start the Stack
```bash
cd 01-url-shortener
docker compose up --build
```
Open **`http://localhost:8080`** in your browser!

### What to Trace & Observe
1. **Open Browser DevTools (`Cmd + Option + I`) $\rightarrow$ Network Tab.**
2. **Shorten a URL (`POST /api/v1/shorten`):**
   * Look at the response headers: `X-App-Server: app-1` (or `app-2`) — refresh and shorten again to see Nginx Load Balancer alternating between servers!
3. **Click the Short URL (`GET /{short_code}`):**
   * First click: Look at response header `X-Cache: MISS` (fetched from PostgreSQL, then saved to Redis).
   * Second click *(use `curl -i http://localhost:8080/<code>` if browser cached 301)*: Look at `X-Cache: HIT` (served directly from Redis in RAM!).
4. **Inspect Redis Live:**
   ```bash
   docker exec -it url_redis redis-cli KEYS "*"
   docker exec -it url_redis redis-cli GET <short_code>
   ```
5. **Inspect PostgreSQL Live:**
   ```bash
   docker exec -it url_postgres psql -U postgres -d urlshortener -c "SELECT * FROM urls;"
   ```
6. **Stop Everything:**
   ```bash
   docker compose down
   ```
