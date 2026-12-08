# 🏗️ HLD_Practice — High-Level Design Labs & Notes

Hands-on High-Level Design (HLD) implementations, architecture diagrams, capacity estimations, and custom distributed systems projects built to master scalable software engineering.

---

## 📋 Problems Tracker (Top 10 HLD Roadmap)

| # | Problem | Core Concepts | Status | Lab |
| :---: | :--- | :--- | :---: | :--- |
| 1 | **URL Shortener** (TinyURL / Bit.ly) | Base62, Snowflake ID, Redis Cache-Aside, 301 vs 302, Sharding | ✅ Ready | [01-url-shortener](./01-url-shortener) |
| 2 | **Real-Time Chat System** (WhatsApp) | WebSockets, Presence (Heartbeats + Redis TTL), Kafka, Cassandra LSM | 📝 Notes Ready | *Coming next* |
| 3 | **Distributed Rate Limiter** | Token Bucket, Sliding Window Counter, Redis Atomic Counters, HTTP 429 | ⏳ Planned | — |
| 4 | **Notification System** | Kafka/Queues, Worker Pools, Retries, Deduplication, APNS/FCM | ⏳ Planned | — |
| 5 | **Social Media News Feed** | Fan-out on Write vs Read, Hybrid Model (Celebrity Problem) | ⏳ Planned | — |
| 6 | **Search Autocomplete / Typeahead** | Trie, Top-K Caching, Offline Spark/MapReduce Aggregation | ⏳ Planned | — |
| 7 | **Video Streaming** (YouTube / Netflix) | Pre-signed URLs, Async Transcoding DAG, HLS/DASH, CDN | ⏳ Planned | — |
| 8 | **Ride-Hailing Service** (Uber / Ola) | Geohash / Quadtree, Location Updates, Concurrency Locking | ⏳ Planned | — |
| 9 | **E-Commerce Flash Sale** (Amazon) | ACID Transactions, Distributed Locks, Idempotency Keys | ⏳ Planned | — |
| 10 | **Cloud Storage & Sync** (Google Drive) | 4MB Chunking, SHA-256 Deduplication, Delta Sync | ⏳ Planned | — |

---

## 🧭 The 4-Step HLD Framework

Every problem in this repository follows the standard 4-step system design framework:

| Step | Phase | What Happens |
| :---: | :--- | :--- |
| **1** | **ASK (Scope & Math)** | Clarify Functional & Non-Functional requirements, ask scale inputs, calculate QPS / Storage / Cache RAM. |
| **2** | **DRAW (High-Level Design)** | Define APIs, sketch the end-to-end architecture, and trace Write & Read flows. |
| **3** | **DEEP (Deep Dive)** | Solve the 2–3 hardest bottlenecks and justify engineering trade-offs (SQL vs NoSQL, 301 vs 302, Push vs Pull). |
| **4** | **WRAP (Scale & Reliability)** | Identify Single Points of Failure (SPOFs), replication, monitoring, and alerting. |

---

## 🧱 Reusable 5-Stage System Blueprint

```mermaid
flowchart TD
    C["📱 1. CLIENTS\nBrowser / Mobile (HTTPS or WebSocket)"]
    LB["⚖️ 2. LOAD BALANCER\nTLS Termination + Traffic Distribution"]
    GW["🛡️ 3. API GATEWAY + RATE LIMITER\nAuth (JWT) + Token Bucket / Sliding Window"]
    AS["🖥️ 4. COMPUTE TIER\nStateless API Servers / Stateful WebSocket Servers"]
    DATA["⚡ 5. DATA & ASYNC LAYER\nRedis Cache | Kafka Queue | SQL / NoSQL | S3 + CDN"]

    C ==> LB ==> GW ==> AS ==> DATA
```

---

## 🧮 Back-of-the-Envelope Cheat Sheet

### Quick Formulas
* **1 Day** $\approx 86,400 \text{ sec} \approx \mathbf{100,000 \text{ sec}}$ ($10^5$)
* **Average QPS** $= \text{Daily Requests} \div 100,000$
* **Peak QPS** $= 2\times \text{ to } 3\times \text{ Average QPS}$
* **Cache Size (80-20 Rule)** $= 20\% \times \text{Daily Reads} \times \text{Record Size}$

### Storage Units (Powers of 10)
| Unit | Power | Mental Anchor |
| :--- | :---: | :--- |
| **KB** | $10^3$ | 1 text message / URL record (~100 B – 1 KB) |
| **MB** | $10^6$ | 1 photo |
| **GB** | $10^9$ | Server RAM (16–256 GB) |
| **TB** | $10^{12}$ | 1 hard drive (~1–5 TB) |
| **PB** | $10^{15}$ | Large-scale distributed DB (WhatsApp 5-yr chats = 3.65 PB) |

### Architecture Thresholds
* **Reads > 1,000/sec** $\rightarrow$ Add **Redis Cache**
* **Writes > 2,000/sec** $\rightarrow$ Add **DB Sharding** or **Write-Optimized NoSQL (Cassandra)**
* **Storage > 5 TB** $\rightarrow$ **Sharding** / **NoSQL** (or **S3** for media files)
