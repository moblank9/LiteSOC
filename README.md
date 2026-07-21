# LiteSOC

A lightweight, modular Security Operations Center platform for small-to-medium environments.

## Overview

LiteSOC provides a streamlined approach to security operations, combining alert management, incident response, endpoint monitoring, and threat detection into a single cohesive platform. Built with a modular architecture, it scales from a single-server lab deployment to a distributed production environment.

```
                          +-----------------+
                          |   Frontend SPA  |
                          |   (React/Vue)   |
                          +--------+--------+
                                   |
                            /api + /ws
                                   |
                          +--------v--------+
                          |   FastAPI        |
                          |   Backend        |<---+---+---+
                          +--+----+----+----+     |   |   |
                             |    |    |          |   |   |
              +--------------+    |    +------+   |   |   |
              |                   |           |   |   |   |
    +---------v----+    +--------v---+   +---v---+|  +v-----------+
    |  PostgreSQL   |    |  Redis     |   | Elastic|  |   Celery    |
    |  (Primary DB) |    |  (Cache +  |   | Search |  |   Workers   |
    |               |    |   Broker)  |   |   +    |  |   + Beat    |
    +---------------+    +------------+   |  Logs  |  +-------------+
                                          +--------+

                          +-----------------+
                          |  LiteSOC Agent  |
                          | (Linux/Windows) |
                          +-----------------+
```

### Key Capabilities

- **Real-time Dashboard** — Live security posture overview with severity breakdowns
- **Alert Triage** — Create, assign, escalate, and resolve security alerts
- **Incident Response** — Track incidents from detection through remediation
- **Endpoint Visibility** — Deploy lightweight agents on Linux and Windows hosts
- **Automated Parsing** — Normalize log data from diverse sources into a unified schema
- **Detection Rules** — YAML-based detection engine with MITRE ATT&CK mapping
- **SOAR-lite Playbooks** — Automate response actions with configurable workflows
- **Asset Inventory** — Maintain a live inventory of monitored endpoints
- **Threat Intel Feeds** — Ingest and correlate against external threat intelligence
- **RBAC** — Role-based access control with audit logging
- **Reporting** — Generate and export security reports

## Features

| Feature | Description |
|---------|-------------|
| Dashboard | Real-time overview of alerts, incidents, and system health |
| Alert Management | Full lifecycle: detection, triage, assignment, escalation, resolution |
| Incident Response | Track incidents through detection, investigation, containment, eradication, recovery |
| Endpoint Monitoring | Agent-based host monitoring with heartbeat, process, and network data |
| Log Collection | Centralized log ingestion with automatic field normalization |
| Detection Engine | YAML-defined rules with threshold, pattern, and correlation conditions |
| Playbooks | Automated response workflows triggered by alerts or incidents |
| Asset Inventory | Auto-discovered and manually registered asset management |
| Threat Intelligence | IOC feed ingestion and correlation against incoming events |
| User Management | Admin/analyst/auditor/readonly roles with JWT authentication |
| Audit Logging | Complete audit trail of all user and system actions |
| API | RESTful API with OpenAPI documentation at `/docs` |

## Architecture

LiteSOC follows a decoupled architecture where each component can be scaled independently:

```
┌──────────────────────────────────────────────────────────────────┐
│                        LiteSOC Platform                          │
│                                                                  │
│  ┌────────────┐    ┌────────────┐    ┌──────────────────────┐   │
│  │  Frontend   │    │  Backend   │    │  Background Workers  │   │
│  │  (Nginx)    │───>│  (FastAPI) │───>│  (Celery + Redis)   │   │
│  │  Port 3000  │    │  Port 8000 │    │  Scheduled tasks     │   │
│  └────────────┘    └─────┬──────┘    │  Rule evaluation     │   │
│                          │           │  Playbook execution   │   │
│                          │           └──────────────────────┘   │
│              ┌───────────┼───────────┐                          │
│              │           │           │                          │
│       ┌──────v───┐ ┌────v────┐ ┌───v──────┐                   │
│       │PostgreSQL │ │  Redis  │ │Elastic-  │                   │
│       │  (Data)   │ │(Cache + │ │search    │                   │
│       │  Port 5432│ │Broker)  │ │(Logs +   │                   │
│       └──────────┘ │Port 6379│ │ Events)  │                   │
│                    └─────────┘ │Port 9200 │                   │
│                                └──────────┘                   │
└──────────────────────────────────────────────────────────────────┘
         ^                                        ^
         │                                        │
    ┌────┴─────┐                           ┌─────┴──────┐
    │  Agent   │                           │   Agent    │
    │ (Linux)  │                           │ (Windows)  │
    └──────────┘                           └────────────┘
```

## Quick Start

### Prerequisites

- Docker and Docker Compose v2+
- Python 3.11+ (for local development)
- Node.js 20+ (for local development)

### Using Docker (Recommended)

```bash
# 1. Clone the repository
git clone https://github.com/your-org/litesoc.git
cd litesoc

# 2. Create environment file
cp .env.example .env

# 3. Start all services
make up
# or: docker compose -f docker/docker-compose.yml up -d

# 4. Wait for services to become healthy (check with)
docker compose -f docker/docker-compose.yml ps

# 5. Initialize the database
make migrate

# 6. Seed demo data (optional)
make seed

# 7. Access the dashboard
open http://localhost:3000
```

**Default Login**

| Username | Password | Role |
|----------|----------|------|
| admin | admin123 | Administrator |

### Manual Setup

#### 1. PostgreSQL

```bash
# Create database
createdb litesoc
createuser litesoc -P  # password: litesoc
```

#### 2. Redis

```bash
redis-server
```

#### 3. Elasticsearch

```bash
# Single-node dev instance
docker run -d --name es-dev \
  -p 9200:9200 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.3
```

#### 4. Backend

```bash
cd litesoc
python -m venv venv
source venv/bin/activate
pip install -r backend/requirements.txt

# Set environment variables
export DATABASE_URL=postgresql+asyncpg://litesoc:litesoc@localhost:5432/litesoc
export REDIS_URL=redis://localhost:6379/0
export ELASTICSEARCH_URL=http://localhost:9200
export SECRET_KEY=$(python -c "import secrets; print(secrets.token_urlsafe(64))")

# Run migrations
alembic upgrade head

# Seed demo data
python scripts/seed_data.py

# Start the server
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

#### 5. Frontend

```bash
cd frontend
npm install
npm run dev
```

#### 6. Celery Workers

```bash
celery -A backend.celery_app worker -l info
celery -A backend.celery_app beat -l info
```

## Project Structure

```
LiteSOC/
├── backend/
│   ├── __init__.py
│   ├── main.py                 # FastAPI application entry point
│   ├── config.py               # Application configuration
│   ├── database.py             # Database engine and session management
│   ├── models/
│   │   ├── __init__.py
│   │   ├── user.py             # User and role models
│   │   ├── asset.py            # Asset inventory models
│   │   ├── alert.py            # Alert models
│   │   ├── incident.py         # Incident models
│   │   ├── event.py            # Security event models
│   │   ├── playbook.py         # Playbook and action models
│   │   ├── agent.py            # Agent registration models
│   │   ├── detection.py        # Detection rule models
│   │   ├── threat_intel.py     # Threat intelligence models
│   │   └── audit.py            # Audit log models
│   ├── schemas/
│   │   ├── __init__.py
│   │   ├── user.py
│   │   ├── alert.py
│   │   ├── incident.py
│   │   ├── event.py
│   │   ├── asset.py
│   │   ├── playbook.py
│   │   ├── detection.py
│   │   └── common.py           # Shared schema utilities
│   ├── api/
│   │   ├── __init__.py
│   │   ├── v1/
│   │   │   ├── __init__.py
│   │   │   ├── auth.py         # Authentication endpoints
│   │   │   ├── users.py        # User management
│   │   │   ├── dashboard.py    # Dashboard statistics
│   │   │   ├── alerts.py       # Alert CRUD and workflow
│   │   │   ├── incidents.py    # Incident management
│   │   │   ├── events.py       # Event ingestion and query
│   │   │   ├── assets.py       # Asset inventory
│   │   │   ├── agents.py       # Agent registration/heartbeat
│   │   │   ├── playbooks.py    # Playbook management
│   │   │   ├── detections.py   # Detection rule management
│   │   │   ├── threat_intel.py # Threat intelligence feeds
│   │   │   ├── reports.py      # Report generation
│   │   │   └── audit.py        # Audit log queries
│   │   └── deps.py             # Shared dependencies (auth, db)
│   ├── services/
│   │   ├── __init__.py
│   │   ├── auth.py             # JWT token creation/validation
│   │   ├── alert_service.py    # Alert business logic
│   │   ├── event_service.py    # Event processing pipeline
│   │   ├── detection_service.py # Detection rule evaluation
│   │   ├── playbook_service.py # Playbook execution engine
│   │   ├── elasticsearch_service.py # ES indexing and search
│   │   └── notification_service.py  # Alert notifications
│   ├── tasks/
│   │   ├── __init__.py
│   │   ├── celery_app.py       # Celery application configuration
│   │   ├── scheduled.py        # Periodic/scheduled tasks
│   │   └── on_demand.py        # On-demand async tasks
│   ├── core/
│   │   ├── __init__.py
│   │   ├── security.py         # Password hashing, JWT utilities
│   │   └── exceptions.py       # Custom exception classes
│   └── utils/
│       ├── __init__.py
│       └── helpers.py          # Utility functions
├── frontend/
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── main.ts
│   │   ├── App.tsx
│   │   ├── api/                # API client and hooks
│   │   ├── components/         # Reusable UI components
│   │   ├── pages/              # Page-level components
│   │   ├── store/              # State management
│   │   ├── types/              # TypeScript type definitions
│   │   └── utils/              # Frontend utilities
│   ├── package.json
│   ├── vite.config.ts
│   └── tsconfig.json
├── agent/
│   ├── linux/
│   │   ├── install.sh          # Linux agent installer
│   │   ├── agent.py            # Linux agent implementation
│   │   └── config.yaml         # Default agent configuration
│   └── windows/
│       ├── install.ps1         # Windows agent installer
│       ├── agent.py            # Windows agent implementation
│       └── config.yaml         # Default agent configuration
├── detection_rules/
│   ├── ssh_brute_force.yaml    # SSH brute force detection
│   ├── suspicious_process.yaml # Suspicious process detection
│   ├── lateral_movement.yaml   # Lateral movement detection
│   └── malware_indicators.yaml # Malware indicator detection
├── docker/
│   ├── docker-compose.yml      # Docker Compose orchestration
│   ├── Dockerfile.backend      # Backend multi-stage build
│   ├── Dockerfile.frontend     # Frontend multi-stage build
│   ├── nginx.conf              # Nginx reverse proxy config
│   └── .env.example            # Environment variable template
├── alembic/
│   ├── env.py                  # Alembic environment
│   ├── script.py.mako          # Migration template
│   └── versions/               # Database migrations
├── alembic.ini                 # Alembic configuration
├── Makefile                    # Common development commands
├── .env.example                # Project-level env template
├── .gitignore
└── README.md
```

## Agent Installation

### Linux Agent

```bash
# Download and install the agent
cd agent/linux
sudo bash install.sh \
    --server http://your-server:8000 \
    --api-key YOUR_AGENT_API_KEY

# The agent registers automatically and starts reporting within seconds.
# Check status:
systemctl status litesoc-agent
```

### Windows Agent

```powershell
# Download and install the agent
cd agent\windows
.\install.ps1 -ServerUrl http://your-server:8000 -ApiKey YOUR_AGENT_API_KEY

# Check status:
Get-Service -Name "LiteSOCAgent"
```

### Agent Configuration

The agent configuration file is located at:

- **Linux**: `/etc/litesoc/agent/config.yaml`
- **Windows**: `C:\ProgramData\LiteSOC\agent\config.yaml`

```yaml
server_url: "http://your-server:8000"
api_key: "your-agent-api-key"
heartbeat_interval: 30    # seconds
log_poll_interval: 60     # seconds
collection:
  processes: true
  network_connections: true
  disk_usage: true
  logged_in_users: true
```

## Configuration

### Backend Configuration

All backend configuration is managed through environment variables. Copy `.env.example` to `.env` and adjust:

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://litesoc:litesoc@postgres:5432/litesoc` | PostgreSQL connection string |
| `REDIS_URL` | `redis://redis:6379/0` | Redis connection string |
| `ELASTICSEARCH_URL` | `http://elasticsearch:9200` | Elasticsearch endpoint |
| `SECRET_KEY` | — | JWT signing key (generate a random value) |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `480` | JWT token lifetime in minutes |
| `CELERY_BROKER_URL` | `redis://redis:6379/1` | Celery broker URL |
| `API_V1_PREFIX` | `/api/v1` | API route prefix |
| `CORS_ORIGINS` | `["http://localhost:3000"]` | Allowed CORS origins (JSON array) |
| `DEFAULT_AGENT_API_KEY` | — | Default key for agent authentication |

### Detection Rule Customization

Detection rules are defined as YAML files in `detection_rules/`. Create new rules or modify existing ones:

```yaml
name: SSH Brute Force Detection
description: Detects repeated failed SSH login attempts from a single source
enabled: true
severity: high
mitre_attack:
  tactic: initial-access
  technique: T1110
  sub_technique: T1110.001
  name: Brute Force - Password Guessing

conditions:
  - type: threshold
    field: src_ip
    count: 10
    window: 300           # 5-minute window
    group_by: src_ip
    filters:
      event_type: authentication
      action: failed
      protocol: ssh

actions:
  - type: create_alert
    title: "SSH Brute Force from {{ src_ip }}"
    severity: high
    description: >
      Detected {{ count }} failed SSH authentication attempts from
      {{ src_ip }} within {{ window }} seconds.
  - type: notify
    channel: email
    recipients:
      - security-team@company.com
  - type: playbook
    playbook: "block_ip_temporary"
```

#### Available Condition Types

| Type | Description |
|------|-------------|
| `threshold` | Trigger when event count exceeds a threshold within a time window |
| `pattern` | Match events against regex patterns in specified fields |
| `correlation` | Detect sequences of events matching multiple conditions |
| `anomaly` | Flag deviations from established baseline metrics |
| `compound` | Combine multiple conditions with AND/OR logic |

#### MITRE ATT&CK Mapping

Every detection rule maps to a MITRE ATT&CK technique. The platform tracks:

- **Tactic** (e.g., initial-access, lateral-movement, exfiltration)
- **Technique** (e.g., T1110, T1021, T1041)
- **Sub-technique** (e.g., T1110.001, T1021.001)

This mapping is used in the dashboard for ATT&CK coverage visualization and in reports for compliance.

## API Documentation

Once the backend is running, interactive API documentation is available at:

- **Swagger UI**: `http://localhost:8000/docs`
- **ReDoc**: `http://localhost:8000/redoc`
- **OpenAPI Schema**: `http://localhost:8000/openapi.json`

### Core Endpoint Groups

| Prefix | Description |
|--------|-------------|
| `/api/v1/auth` | Login, token refresh, logout |
| `/api/v1/users` | User CRUD, role assignment |
| `/api/v1/dashboard` | Aggregated statistics and charts |
| `/api/v1/alerts` | Alert listing, triage, assignment, resolution |
| `/api/v1/incidents` | Incident lifecycle management |
| `/api/v1/events` | Event ingestion (agents) and querying |
| `/api/v1/assets` | Asset inventory CRUD |
| `/api/v1/agents` | Agent registration, heartbeat, commands |
| `/api/v1/playbooks` | Playbook definition and execution |
| `/api/v1/detections` | Detection rule CRUD and testing |
| `/api/v1/threat-intel` | Threat intelligence feed management |
| `/api/v1/reports` | Report generation and export |
| `/api/v1/audit` | Audit log queries |

### Authentication

All API requests (except `/auth/login`) require a JWT Bearer token:

```bash
# Get a token
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "admin123"}'

# Use the token
curl http://localhost:8000/api/v1/dashboard/stats \
  -H "Authorization: Bearer <your-token>"
```

## Default Users

| Username | Password | Role | Description |
|----------|----------|------|-------------|
| admin | admin123 | Administrator | Full system access |
| analyst1 | analyst123 | Analyst | Alert triage and incident response |
| analyst2 | analyst123 | Analyst | Alert triage and incident response |
| auditor | auditor123 | Auditor | Read-only access with audit log visibility |
| readonly | readonly123 | Readonly | View-only access to dashboards and alerts |

> **Important**: Change all default passwords immediately in production deployments.

## Development

### Setting Up the Dev Environment

```bash
# Full setup
make setup

# Start only the backend (with external services)
make dev-backend

# Start only the frontend
make dev-frontend

# Start everything in Docker
make dev
```

### Running Tests

```bash
# Run all tests
make test

# Run with coverage
make test-coverage
```

### Code Style

```bash
# Lint and auto-fix
make lint

# Format code
make format
```

### Database Migrations

```bash
# Apply all pending migrations
make migrate

# Create a new migration after model changes
make migrate-make name=add_threat_intel_table
```

## Makefile Commands

| Command | Description |
|---------|-------------|
| `make setup` | Create .env, install all dependencies |
| `make dev` | Start all services in Docker |
| `make dev-backend` | Run backend locally with hot-reload |
| `make dev-frontend` | Run frontend dev server |
| `make build` | Build all Docker images |
| `make up` | Start all services in detached mode |
| `make down` | Stop all services |
| `make restart` | Restart all services |
| `make logs` | Follow logs from all services |
| `make migrate` | Apply database migrations |
| `make seed` | Populate database with demo data |
| `make test` | Run test suite |
| `make lint` | Run linter and type checker |
| `make format` | Format code with ruff |
| `make clean` | Remove containers, volumes, build artifacts |
| `make status` | Show running container status |
| `make shell-backend` | Open bash shell in backend container |
| `make shell-postgres` | Open psql shell in PostgreSQL container |
| `make shell-redis` | Open redis-cli in Redis container |

## License

MIT License. See [LICENSE](LICENSE) for details.
