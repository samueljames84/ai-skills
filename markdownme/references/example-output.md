# Nginx Reverse Proxy for a Dockerised Web App

> **STYLE EXAMPLE ONLY.** Invented subject, never to be returned as the answer. Write from the user's own conversation.

## Table of Contents

- [🎯 Objective](#-objective)
- [🧰 Environment and Tools](#-environment-and-tools)
- [🔄 Workflow Overview](#-workflow-overview)
- [🛠️ Implementation Steps](#️-implementation-steps)
- [⚙️ Final Configuration](#️-final-configuration)
- [⚠️ Gotchas](#️-gotchas)

---

## 🎯 Objective

Expose a Docker container running on port `8080` through Nginx with HTTPS at `app.example.com`, so the app is reachable from outside the home network.

---

## 🧰 Environment and Tools

| Item | Value |
|---|---|
| Host | Ubuntu 24.04 VPS |
| Reverse proxy | Nginx |
| App | Docker container, port `8080` |
| Certificates | Let's Encrypt via `certbot` |
| Domain | `app.example.com` |

---

## 🔄 Workflow Overview

```mermaid
flowchart LR
    A["Browser"] -->|HTTPS 443| B["Nginx"]
    B -->|HTTP 8080| C["Docker app"]
    D["certbot"] -->|renews certificates| B
```

---

## 🛠️ Implementation Steps

1. Point the DNS `A` record of `app.example.com` to the server IP.
2. Start the container and confirm it answers locally:

```bash
docker run -d --name webapp -p 127.0.0.1:8080:80 myorg/webapp:latest
curl -I http://127.0.0.1:8080
```

3. Create the Nginx site file (full content in [Final Configuration](#️-final-configuration)).
4. Enable the site, test and reload:

```bash
sudo ln -s /etc/nginx/sites-available/webapp /etc/nginx/sites-enabled/webapp
sudo nginx -t && sudo systemctl reload nginx
```

5. Issue the certificate:

```bash
sudo certbot --nginx -d app.example.com
```

### 🧪 Verification

The task is done when `https://app.example.com` loads and `curl -I` returns `HTTP/2 200`.

---

## ⚙️ Final Configuration

File: `/etc/nginx/sites-available/webapp`

```nginx
server {
    listen 80;
    server_name app.example.com;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

> 💡 **Tip:** If a config grows longer than about a page, save it as a separate file and refer to it by name instead of pasting it here.

---

## ⚠️ Gotchas

> ⚠️ **Warning:** Binding the container to `0.0.0.0:8080` exposes it directly and bypasses Nginx. Bind to `127.0.0.1` as shown above.

- Run `sudo nginx -t` before every reload, because a syntax error will take the site down.
- Never commit the real values of tokens or passwords; use placeholders such as `<API_TOKEN>`.

---
Date: YYYY-MM-DD
