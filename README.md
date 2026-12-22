<p align="center">
  <img src="Assests/logo.svg" width="130" alt="DepGuard logo">
</p>

<h1 align="center">DepGuard</h1>

<p align="center">
  <b>Automated dependency security for software supply-chain security.</b>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/backend-FastAPI-111111?style=flat-square" alt="FastAPI">
  <img src="https://img.shields.io/badge/frontend-React-111111?style=flat-square" alt="React">
  <img src="https://img.shields.io/badge/database-PostgreSQL-111111?style=flat-square" alt="PostgreSQL">
  <img src="https://img.shields.io/badge/tests-pytest-111111?style=flat-square" alt="pytest">
</p>

DepGuard analyzes the dependencies of a public GitHub repository. It extracts direct and transitive npm dependencies, builds a dependency graph, checks packages against known-vulnerability data, examines supply-chain indicators, prioritizes the findings and generates a report.

It was built as an academic project combining **Data Structures and Algorithms**, **cybersecurity** and **full-stack development**. The core algorithms (graph, BFS, DFS, topological sort, binary min-heap, merge sort, binary search) are implemented by hand, with no graph or algorithm libraries.

> **What DepGuard is not.** It does not detect every supply-chain attack and cannot guarantee that a project is secure. "No known advisories" means no record exists for that exact version, not that the package is safe. Heuristic findings and missing evidence are labelled as such and are never presented as confirmed attacks.

---

## Table of contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Tech stack](#tech-stack)
- [Architecture](#architecture)
- [Getting started](#getting-started)
- [Configuration](#configuration)
- [Usage](#usage)
- [Algorithms and where they are used](#algorithms-and-where-they-are-used)
- [How findings and risk are calculated](#how-findings-and-risk-are-calculated)
- [API overview](#api-overview)
- [Database](#database)
- [Security design](#security-design)
- [Testing](#testing)
- [Performance experiments](#performance-experiments)
- [Project structure](#project-structure)
- [Design system](#design-system)
- [Limitations](#limitations)
- [Future work](#future-work)

---

## Features

- **Repository analysis:** submit a public GitHub URL and optional branch. Only supported manifests and lockfiles are downloaded. Repository code is never executed.
- **Dependency extraction:** `package.json`, `package-lock.json` (v1/v2/v3), `npm-shrinkwrap.json`, `pnpm-lock.yaml` (v5/v6/v9) and `yarn.lock` (classic and berry). Direct vs transitive and production vs development are classified, and nested `node_modules` copies are resolved the way Node resolves them.
- **Honest missing-lockfile handling:** without a lockfile, exact versions cannot be established, so vulnerability matching is skipped and the report says so.
- **Dependency graph:** adjacency-list directed graph with cycle detection, shortest paths from the project root and an interactive Cytoscape.js view.
- **Vulnerability scanning:** OSV.dev batch queries, with each installed version re-checked locally against the advisory's own semver ranges. Fixed versions, CVE IDs, CVSS scores and references are stored.
- **Supply-chain checks:** known malicious packages (OSV `MAL-` records only), outdated and deprecated packages, non-standard or insecure sources, integrity hashes (missing, weak, mismatching), provenance evidence and licenses.
- **Evidence labelling:** every finding is tagged *confirmed*, *heuristic* or *missing evidence*, with a confidence level and a recommended action.
- **Risk assessment:** a documented, reproducible 0-100 score, with findings ordered by a hand-written heap.
- **Algorithm Lab:** replays the real recorded execution of BFS, DFS, topological sort, the heap, merge sort and binary search on a scanned project.
- **Reports:** PDF (ReportLab) and JSON, with coverage, evidence, limitations and remediation.
- **Scan history, deletion with confirmation, real scan stages** (no fabricated progress) and a **System Check** page for frontend, backend and database.

## Screenshots
<table>
  <tr>
    <td align="center"><img src="Assests/images/1.png" width="420" alt="Home"><br><sub>Home</sub></td>
    <td align="center"><img src="Assests/images/2.png" width="420" alt="Dashboard"><br><sub>Dashboard</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="Assests/images/3.png" width="420" alt="Findings"><br><sub>Findings</sub></td>
    <td align="center"><img src="Assests/images/5.png" width="420" alt="Dependency graph"><br><sub>Dependency graph</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="Assests/images/6.png" width="420" alt="Algorithm Lab"><br><sub>Algorithm Lab</sub></td>
    <td align="center"><img src="Assests/images/7.png" width="420" alt="Scan history"><br><sub>Scan history</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="Assests/images/8.png" width="420" alt="Reports"><br><sub>Reports</sub></td>
    <td></td>
  </tr>
</table>


## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React, Vite, Tailwind CSS v4, React Router, Axios, Cytoscape.js, Recharts, Lucide React |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy 2, Alembic, httpx, PyYAML, ReportLab |
| Database | PostgreSQL |
| Testing | Pytest, HTTPX mocks (no internet needed for tests) |
| External data (free, no API key) | GitHub REST API, OSV.dev, public npm registry |

## Architecture

```
Browser (React + Vite)
   │  /api/*  (Vite dev proxy)
   ▼
FastAPI  ──►  api/        routes (scans, security, algorithms, reports, health)
   │          services/   github, dependency extraction, OSV, npm registry,
   │                      supply-chain checks, risk, reports, graph, lab
   │          scanner/    parsers: package.json, npm, pnpm, yarn lockfiles
   │          algorithms/ graph, bfs, dfs, topological_sort, priority_queue,
   │                      merge_sort, binary_search, hashmap, baselines
   ▼
PostgreSQL (repositories, scans, dependencies, dependency_edges,
            vulnerabilities, findings, scan_reports)
```

**Scan pipeline.** Each stage is stored in `scan.status` as it really happens:

`pending → retrieving_repository → parsing_dependencies → building_graph → checking_vulnerabilities → analyzing_supply_chain → calculating_risk → completed` (or `failed`)

Scans run as FastAPI background tasks. On startup, any scan left in an active stage by a server restart is marked `failed` with an explanation (single-process assumption).

## Getting started

### Prerequisites

| Tool | Version |
|---|---|
| Python | 3.11 or newer (developed on 3.14) |
| Node.js | 20 or newer |
| PostgreSQL | 15 or newer |
| Git | any recent version |

Ubuntu example:

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip git curl build-essential libpq-dev postgresql
```

### 1. Clone

```bash
git clone https://github.com/<your-username>/DepGuard.git
cd DepGuard
```

### 2. Create the database

```bash
sudo -u postgres psql
```

```sql
CREATE USER depguard WITH PASSWORD 'choose-a-password';
CREATE DATABASE depguard OWNER depguard;
\q
```

Use letters and numbers only in the password, since it goes inside a URL.

### 3. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `backend/.env` and set `DATABASE_URL` (see [Configuration](#configuration)). Then create the tables and start the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Interactive API docs: <http://127.0.0.1:8000/docs>

### 4. Frontend

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:5173>. The dev server proxies `/api` to the backend on port 8000.

## Configuration

`backend/.env` (never commit it; `.env.example` is the template):

| Variable | Description | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy URL, e.g. `postgresql+psycopg://depguard:PASSWORD@localhost:5432/depguard` | local example |
| `CORS_ORIGINS` | Comma-separated allowed browser origins | `http://localhost:5173,http://127.0.0.1:5173` |
| `GITHUB_TOKEN` | Optional. A token with **no permissions** raises the GitHub rate limit from 60 to 5000 requests/hour. Never logged. | empty |
| `ENVIRONMENT`, `APP_NAME`, `APP_VERSION` | Informational | development |

OSV.dev and the npm registry need no key.

## Usage

1. **Home:** paste a public GitHub URL, optionally a branch, choose a scan configuration and press **Scan**.
2. Watch the real scan stages, then open the dashboard.

| Configuration | What it runs |
|---|---|
| **Quick** | Extraction, graph, OSV vulnerabilities, malicious-package records, source and integrity checks |
| **Full** | Quick plus registry lookups for outdated, deprecated and provenance (up to 300 packages, direct dependencies first) |
| **Audit** | Full plus license review (up to 600 registry lookups) |

For useful results, scan a repository that **commits a lockfile**. Without one, only declared version ranges are known.

Pages: Home, Scan progress, Dashboard, Findings, Dependency inventory (with package details drawer), Dependency graph, Algorithm Lab, Scan history, Reports and System Check.

## Algorithms and where they are used

All are implemented manually in `backend/app/algorithms/`. Python dictionaries and sets are used only as storage.

| Algorithm | File | Used in DepGuard for | Time | Space |
|---|---|---|---|---|
| Adjacency-list graph | `graph.py` | Stores the dependency graph; set-based duplicate edge detection | add O(1); traversal O(V+E) | O(V+E) |
| Hash map (dict) | `hashmap.py` | Package lookup and deduplication by `name@version` | O(1) average, O(n) worst | O(n) |
| BFS (queue) | `bfs.py` | Shortest path from the project root to any package; depth | O(V+E) | O(V) |
| DFS (explicit stack) | `dfs.py` | Dependency chains, cycle detection, alternative paths | O(V+E) | O(V) |
| Topological sort (Kahn) | `topological_sort.py` | Dependency-respecting order; second cycle check | O(V+E) | O(V) |
| Binary min-heap | `priority_queue.py` | Orders findings by (severity, -risk) | push/pop O(log n), peek O(1) | O(n) |
| Merge sort (stable) | `merge_sort.py` | Sorts findings, vulnerabilities, paths and the package index | O(n log n) | O(n) |
| Binary search | `binary_search.py` | Package lookup in the sorted index | O(log n) | O(1) |
| Insertion sort, linear search | `baselines.py` | Baselines for the experiments only | O(n²), O(n) | O(1) |

An edge `A → B` means "A depends on B". The Algorithm Lab replays steps that each algorithm actually recorded while running on a real scan. Nothing is simulated in the browser.

## How findings and risk are calculated

**Evidence types:** *confirmed* (a fact from an advisory or the registry), *heuristic* (a warning sign that may be innocent) and *missing evidence* (something not found; absence is not proof of a problem).

**Per-finding score (0-100):**
- Vulnerability: CVSS v3 score × 10 when known, otherwise by severity (critical 90, high 70, medium 45, low 20). Unrated advisories are assumed medium and flagged.
- Confirmed malicious package: 100.
- Other categories: a fixed base per type.
- Adjustments: +5 direct dependency, +5 no fix available (vulnerabilities only), ×0.75 for development scope.

**Overall score:**

```
overall = 100 × (1 − Π(1 − wᵢ·sᵢ/100))   over the top 25 unique findings
w = 1.0 vulnerability/malicious, 0.8 integrity mismatch, 0.15 everything else
```

Identical advisories (same CVE or ID) count once. The score is reproducible from the stored findings. It is an application-defined assessment, not a guarantee of security.

**Provenance** is reported as `unverified` (an attestation is published), `missing` or `unsupported`. DepGuard does not cryptographically verify attestations, so it never reports `verified`.

## API overview

Base path `/api`. Full interactive documentation is at `/docs` while the backend runs.

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/scans` | Start a scan (returns 202) |
| GET | `/scans`, `/scans/{id}` | List scans, get one scan |
| DELETE | `/scans/{id}` | Delete a finished scan |
| GET | `/scans/{id}/summary` | Dependency counts and notes |
| GET | `/scans/{id}/dependencies` | Searchable, filterable, sortable, paginated inventory |
| GET | `/scans/{id}/dependencies/{pid}` | Package details |
| GET | `/scans/{id}/dependencies/{pid}/paths` | Shortest and alternative paths from the root |
| GET | `/scans/{id}/graph` | Graph nodes, edges and statistics |
| GET | `/scans/{id}/algorithms/bfs` `dfs` `topological-sort` `priority-queue` `merge-sort` `binary-search` | Algorithm runs with recorded steps |
| GET | `/scans/{id}/findings` | Heap-ordered findings with filters |
| GET | `/scans/{id}/vulnerabilities` | Merge-sorted advisories |
| GET | `/scans/{id}/dashboard` | Aggregated dashboard data and coverage |
| GET | `/scans/{id}/reports/json`, `/reports/pdf` | Report downloads |
| GET | `/history` | Scan history with counts |
| GET | `/health`, `/health/db` | Backend and database checks |

Errors use a consistent `{"detail": "..."}` body. Internal details are never exposed.

## Database

PostgreSQL with SQLAlchemy models and Alembic migrations (`backend/alembic/`).

`repositories` 1─N `scans` 1─N `dependencies` (unique `scan_id + package_key`) 1─N `vulnerabilities`; `dependency_edges` connect dependencies (a NULL parent is the project root); `findings` and `scan_reports` belong to scans. Foreign keys cascade on delete. No authentication exists yet, but `scans` can receive a `user_id` later without redesign.

## Security design

Every submitted repository is treated as untrusted.

- **No code execution.** DepGuard never runs `npm install`, scripts or anything from a repository. It downloads a few text files and parses them statically.
- **SSRF protection.** Only `https://github.com/<owner>/<repo>` is accepted (no credentials, ports, other hosts or lookalike domains). Outbound requests go only to the fixed hosts `api.github.com`, `api.osv.dev` and `registry.npmjs.org`. URLs are built from validated parts, never from user input or from URLs found inside repository files.
- **Redirects disabled** on all outbound clients, plus timeouts and retries.
- **Limits.** 5 MB per file, a 120-second download limit, a 10,000-package limit and a cap on concurrent scans.
- **Safe parsing.** `json.loads` and `yaml.safe_load` only. Deeply nested input is handled without crashing.
- **Input validation** for branch names, advisory IDs and package names before they reach any URL.
- **Secrets.** The GitHub token is read from `.env`, sent only to `api.github.com` and never logged or returned. `.env` is git-ignored.
- **PDF safety.** Every dynamic string is XML-escaped before ReportLab parses it.
- **Responses.** Security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), a generic 500 handler and a restricted CORS list.

## Testing

Backend tests (about 165) use mocked GitHub, OSV and registry responses and a temporary SQLite database, so no internet is needed:

```bash
cd backend
source .venv/bin/activate
python -m pytest -q
```

They cover URL validation, the GitHub client, all lockfile formats, direct/transitive classification, deduplication, every algorithm (empty, single-node, disconnected, multi-path, cyclic and 5000-deep graphs), version matching, CVSS, scoring, the whole security pipeline, reports, history, deletion and security headers.

Frontend checks:

```bash
cd frontend
npm run lint
npm run build
npm run audit:colors   # fails on any colour outside the approved theme
```

## Performance experiments

Measured, never estimated:

```bash
cd backend
python -m experiments.run_experiments --scan-id <a completed scan id>
```

It writes `docs/performance_results.md` and `.json` comparing BFS vs DFS, linear vs binary search, insertion sort vs merge sort and graph construction at several sizes, recording V, E, operation counts and times. Operation counts are deterministic. Times depend on the machine.

## Project structure

```
DepGuard/
├── backend/
│   ├── app/
│   │   ├── api/          routes
│   │   ├── core/         settings, URL validation
│   │   ├── database/     SQLAlchemy session
│   │   ├── models/       tables
│   │   ├── schemas/      Pydantic schemas
│   │   ├── scanner/      manifest and lockfile parsers
│   │   ├── algorithms/   hand-written DSA engine
│   │   ├── services/     GitHub, OSV, registry, risk, reports, graph, lab
│   │   └── tests/
│   ├── alembic/          migrations
│   ├── experiments/      performance experiments
│   └── requirements.txt
├── frontend/
│   ├── src/              components, pages, layouts, hooks, services, utils
│   └── scripts/          colour audit
├── docs/                 documentation and experiment results
└── README.md
```

## Design system

The interface is built on a black, white and gray palette with Tailwind design tokens (`frontend/src/index.css`). Light and dark appearances are both supported. A small accent set was added for readability and branding:

- Blue accent for the logo, primary buttons, focus ring and the active sidebar link.
- Green and red appear only on the online/offline indicators and form errors.

Severity badges, charts and the dependency graph remain strictly grayscale and are distinguished by shade, labels, shapes, borders and line styles, never by colour alone. Evidence types use solid, dashed and dotted borders. `npm run audit:colors` enforces the palette.

## Limitations

- Only **root-level** manifests are analyzed. Monorepo workspaces are not expanded.
- Supports **npm ecosystems only** (Python, Java and Rust are detected and reported as unsupported).
- Vulnerability matching depends on OSV.dev data and on lockfile versions. Advisories whose ranges cannot be checked locally are reported with lower confidence.
- OSV results paginated beyond one page are not followed (counted in the coverage data).
- Registry checks cover up to 300 (Full) or 600 (Audit) packages, direct dependencies first.
- Provenance attestations are not cryptographically verified.
- Compatibility of newer versions with your code is not checked.
- Background tasks assume a single server process. There is no authentication.

## Future work

- Subdirectory and workspace support
- Python, Java and Rust ecosystems
- Cryptographic verification of npm provenance
- Authentication and per-user scan history
- A job queue (e.g. a worker process) for multi-instance deployment
- Scheduled re-scans and diffs between scans

## Disclaimer

DepGuard is an educational project. Its findings are informational and may be incomplete. License findings are policy guidance, not legal advice.
