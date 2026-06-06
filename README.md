# NetApp Troubleshooting RAG Chatbot

A lightweight Retrieval-Augmented Generation (RAG) chatbot for answering NetApp troubleshooting questions from a curated local knowledge base. The app runs with the Python standard library, exposes a small HTTP API, and includes a browser chat UI.

## Features

- NetApp troubleshooting knowledge base seeded with ONTAP, NAS, SAN, SnapMirror, snapshots, networking, and performance runbooks.
- Local TF-IDF retrieval over chunked Markdown documents; no external service or model key is required.
- Extractive answers grounded in retrieved runbook chunks.
- Source citations returned with every answer.
- REST endpoints for health checks, knowledge search, and chat.
- Simple web chatbot interface.

## Project layout

```text
app/
  main.py              # HTTP routes and web app serving
  rag.py               # Document loading, chunking, retrieval, answer generation
  static/index.html    # Chatbot UI
data/
  netapp_troubleshooting.md  # Seed troubleshooting knowledge base
tests/
  test_rag.py          # Retrieval and API tests
```

## Quick start

```bash
python -m app.main
```

Open <http://127.0.0.1:8000> and ask a NetApp troubleshooting question, such as:

- `Why are CIFS clients getting access denied?`
- `How do I troubleshoot a laggy NFS mount?`
- `SnapMirror replication is failing. What should I check?`
- `What should I do if a LUN is not visible to the host?`

## API

### `GET /health`

Returns service and index status.

### `POST /api/search`

```json
{
  "query": "nfs latency troubleshooting",
  "top_k": 5
}
```

### `POST /api/chat`

```json
{
  "message": "SnapMirror is failing, what should I check?",
  "top_k": 5
}
```

## Add more knowledge

Add Markdown files under `data/`. The app loads every `*.md` file in that directory at startup and chunks content by headings and paragraph boundaries.

> Note: Always validate operational commands and procedures against your NetApp ONTAP version, support contracts, and site change-control process before running them in production.
