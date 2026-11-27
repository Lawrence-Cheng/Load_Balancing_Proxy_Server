# Load Balancing Proxy Server

An HTTP proxy server, written in Python with raw TCP sockets, that distributes browser requests across two backend web servers. It adds response caching, sticky sessions through cookies, and gateway error handling on top of round-robin load balancing.

This was the term project (Topic 2) of EE 4020 Introduction to Computer Networks, Spring 2025, at National Taiwan University. It was built by a team of three.

## Features

| Feature | Behavior |
|---|---|
| Round-robin load balancing | Requests without a valid session cookie alternate between the backends |
| Caching | A successful response body is saved under `cache/` and later requests for the same file are served without contacting a backend |
| Sticky sessions | The proxy adds a `Set-Cookie: sticky_backend=<host>:<port>` header, and later requests carrying that cookie go to the same backend |
| 502 Bad Gateway | Returned when the proxy cannot connect to the chosen backend |
| 504 Gateway Timeout | Returned when the backend sends nothing for 3 seconds |
| Path safety | Only the base name of the requested path is used, which blocks path traversal into the cache directory |

## Architecture

```mermaid
flowchart LR
    B[Browser] <-- request and response --> P["load_balancer.py<br>localhost:9999"]
    P <-- read on a hit, store on a miss --> C[("cache/")]
    P <-- forward and relay --> S1["backend_server1.py<br>127.0.0.1:8001"]
    P <-- forward and relay --> S2["backend_server2.py<br>127.0.0.1:8002"]
```

### Request handling in the proxy

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as Proxy
    participant C as Cache
    participant S as Backend

    B->>P: GET /index.html
    P->>C: Look up index.html
    alt File is cached
        C-->>P: File body
        P-->>B: 200 OK
    else File is not cached
        Note over P: Use the backend named in the sticky_backend cookie,<br>or pick the next one by round robin
        P->>S: Forward the request
        alt Connection fails
            P-->>B: 502 Bad Gateway
        else No data for 3 seconds
            P-->>B: 504 Gateway Timeout
        else Backend answers 404
            S-->>P: 404 Not Found
            P-->>B: 404 Not Found (not cached)
        else Backend answers 200
            S-->>P: 200 OK
            P->>C: Store the body
            P-->>B: 200 OK, with Set-Cookie if round robin chose the backend
        end
    end
```

1. Parse the request line and take the requested file name.
2. If the file is in `cache/`, return it with `200 OK`.
3. Otherwise read the `Cookie` header. If `sticky_backend` names a known backend, use it. If not, pick the next backend by round robin and mark the response to receive a `Set-Cookie` header.
4. Connect to the backend. On failure, return `502`.
5. Forward the request and read the response. If the backend is silent for 3 seconds, return `504`.
6. Cache the body unless the response is `404 Not Found`, then relay the response to the client.

### Backend servers

Each backend is a minimal HTTP server that returns the requested HTML file, or `404 Not Found` if the file does not exist. It appends an HTML comment (`<!-- Backend 1 -->` or `<!-- Backend 2 -->`) so that the serving backend can be identified in the response.

## Test results

Tested with `curl` against the proxy with both backends running on one machine.

| # | Request | Setup | Result |
|---|---|---|---|
| 1 | `GET /helloworld.html` | No cookie | `200 OK` from Backend 1, `Set-Cookie: sticky_backend=localhost:8001` |
| 2 | `GET /missing.html` | No cookie | `404 Not Found` from Backend 2, not cached |
| 3 | `GET /index.html` | No cookie | `200 OK` from Backend 1 |
| 4 | `GET /helloworld.html` | Repeat of request 1 | `200 OK` from cache, no backend contacted |
| 5 | `GET /index.html` | Cache cleared, cookie `sticky_backend=localhost:8002` | `200 OK` from Backend 2 |
| 6 | `GET /helloworld.html` | Cache cleared, same cookie | `200 OK` from Backend 2 |
| 7 | `GET /other.html` | Backend 2 stopped, same cookie | `502 Bad Gateway` |
| 8 | `GET /helloworld.html` | Backend 2 stopped, file cached | `200 OK` from cache |
| 9 | `GET /index.html` | Backend 1 delayed by 10 seconds | `504 Gateway Timeout` after 3.0 seconds |

- Requests 1 to 3 show the round-robin order: Backend 1, Backend 2, Backend 1.
- Requests 5 and 6 show that the cookie overrides round robin.
- Request 8 shows that cached files stay available when a backend is down.

## Run

Python 3 is required. No third-party packages are used.

Open three terminals in `Group18_Topic_2_code/`:

```bash
python3 backend_server1.py
python3 backend_server2.py
python3 load_balancer.py
```

Then open http://127.0.0.1:9999/index.html or http://127.0.0.1:9999/helloworld.html in a browser, or use `curl`:

```bash
curl -i http://localhost:9999/index.html
curl -i -H "Cookie: sticky_backend=localhost:8002" http://localhost:9999/helloworld.html
```

- Delete the `cache/` directory to force requests to reach the backends again.
- To reproduce the `504` case, uncomment `time.sleep(10)` in `backend_server1.py`.

## Limitations

- The proxy and the backends handle one connection at a time.
- Cached files never expire.
- The cache is checked before the cookie, so a cached file is returned no matter which backend the session is bound to.

## Repository layout

| Path | Contents |
|---|---|
| `Group18_Topic_2_code/load_balancer.py` | Proxy: round robin, caching, sticky sessions, error handling |
| `Group18_Topic_2_code/backend_server1.py`, `backend_server2.py` | Backend web servers |
| `Group18_Topic_2_code/index.html`, `helloworld.html` | Test pages |
| `Group18_Topic_2_report_no_id.pdf` | Project report with code walkthrough and screenshots |
| `ICN_Term_Project_v2.pdf` | Project specification |

## Team and contributions

| Member | Work |
|---|---|
| Che Cheng | Session persistence through cookies |
| 唐靖傑 | Round-robin proxy, error handling, caching |
| 張舜凱 | Report writing and code integration |
