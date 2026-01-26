# 📋 CreativeGuard Core - Documentation Index

Welcome to the CreativeGuard Core documentation. This index helps you find what you need quickly.

**Project:** CreativeGuard Core - DRM Protection & Content Validation  
**Version:** 0.1.0-MVP  
**Status:** ✅ Production-Ready  
**Last Updated:** 2026-01-26

---

## 🚀 Getting Started

Start with these documents in order:

1. **[README.md](README.md)** ← **START HERE** (15 min read)
   - Project overview and features
   - System architecture
   - API endpoint examples
   - Quick start guide

2. **[QUICKSTART.md](QUICKSTART.md)** (5 min read)
   - Local development setup
   - Common commands
   - Running tests and linters
   - Troubleshooting

3. **[STATUS.md](STATUS.md)** (10 min read)
   - Implementation status by feature
   - Known issues and limitations
   - Roadmap and planned work
   - Next sprint priorities

4. **[CONTRIBUTING.md](CONTRIBUTING.md)** (10 min read)
   - How to contribute
   - Development workflow
   - Code style guidelines
   - Pull request process

---

## 📚 Core Documentation

### Architecture & Design

- **[Architecture Overview](docs/architecture/BRAIN.md)** - System design and component overview
- **[APEX Protocol Adherence](docs/architecture/APEX_ADHERENCE.md)** - Protocol compliance verification
- **[Consistency Matrix](docs/architecture/CONSISTENCY_MATRIX.md)** - Feature completeness tracking

### Security & Compliance

- **[Security Audit Report](docs/security/SECURITY_AUDIT_RED_TEAM.md)** - Red team assessment and findings
- **[Red Team Response](docs/security/RED_TEAM_RESPONSE.md)** - Security incident response procedures
- **[Threat Model & Monetization](docs/security/THREAT_MODEL_AND_MONETIZATION.md)** - Threat analysis and business model
- **[Compliance Requirements](docs/security/COMPLIANCE.md)** - Legal and compliance checklist

### Deployment & Operations

- **[Production Deployment Guide](docs/deployment/PRODUCTION_DEPLOYMENT.md)** - Deploy to Vercel, Railway, or Docker
- **[Market Readiness Checklist](docs/deployment/MARKET_READINESS.md)** - Pre-launch verification
- **[Kubernetes Deployment](k8s/README.md)** - Deploy with Helm and Kubernetes

## 💻 Development

### Setup & Configuration

- **[.env.example](.env.example)** - Environment variables template
- **[pyproject.toml](pyproject.toml)** - Python dependencies and project metadata
- **[docker-compose.yml](docker-compose.yml)** - Local development services (PostgreSQL, Redis)

### Testing

- **Test Suite:** `tests/` directory
- **Run all tests:**
  ```bash
  pytest tests/ -v --cov=app --cov-report=html
  ```
- **Run specific test:**
  ```bash
  pytest tests/unit/test_fingerprinting.py -v
  ```

### Code Quality

```bash
# Format code
black app/ tests/

# Check linting
flake8 app/ --max-line-length=100

# Type checking
mypy app/ --ignore-missing-imports
```

## 📖 API Documentation

- **Interactive Docs:** `http://localhost:8000/docs` (when running)
- **OpenAPI Spec:** `http://localhost:8000/openapi.json`
- **Alternative UI:** `http://localhost:8000/redoc`

### Main Endpoints

- `POST /api/v1/register` - Register new content creator
- `POST /api/v1/validate` - Validate content against existing claims
- `POST /api/v1/claim` - File new copyright claim
- `GET /api/v1/claims/{id}` - Get claim details
- `POST /api/v1/appeals/{id}` - Appeal a decision

## 📁 Code Structure

```
app/
├── main.py              # FastAPI app entry point & routes
├── api/v1/              # API v1 endpoints
│   ├── endpoints.py     # Main API endpoints
│   └── appeals.py       # Appeals workflow endpoints
├── core/
│   ├── config.py        # Configuration management
│   ├── db.py            # Database connection & session
│   ├── models.py        # SQLAlchemy ORM models
│   ├── logging.py       # Logging configuration
│   ├── monetization.py  # Monetization & licensing
│   └── observability.py # Metrics & observability
├── services/
│   ├── fingerprinting.py          # Hashing algorithms
│   ├── fingerprinting_enhanced.py # Semantic similarity
│   ├── validation.py              # Validation logic
│   ├── security.py                # Auth & encryption
│   ├── storage.py                 # File storage (S3)
│   └── vectordb.py                # Vector database integration
├── schemas/
│   └── validation.py    # Pydantic request/response models
└── tasks/
    └── celery.py        # Background job configuration

tests/
├── unit/                # Unit tests
├── integration/         # Integration tests
└── conftest.py          # Pytest fixtures

docs/
├── architecture/        # Architecture docs
├── security/            # Security & compliance
├── deployment/          # Deployment guides
├── guides/              # Usage guides
└── history/             # Historical status reports

k8s/                     # Kubernetes deployment
web/                     # Next.js frontend (separate docs)
```

## 🔗 External Links

- **GitHub:** https://github.com/io-m1/creativeguard-core
- **Issues & Features:** https://github.com/io-m1/creativeguard-core/issues
- **Discussions:** https://github.com/io-m1/creativeguard-core/discussions
- **Support:** support@creativeauthority.com

## 📋 Historical Documentation

Previous implementation reports and status updates:
- [docs/history/](docs/history/) - Complete archive

## 🆘 Quick Help

### Common Tasks

**Local Development**
```bash
# Setup
python -m venv venv && source venv/bin/activate
poetry install --with dev && docker-compose up -d

# Run
poetry run uvicorn app.main:app --reload
```

**Testing**
```bash
pytest tests/ -v --cov=app
```

**Build Docker Image**
```bash
docker build -t creativeguard-core:latest .
```

**Deploy to Production**
See [Production Deployment Guide](docs/deployment/PRODUCTION_DEPLOYMENT.md)

### Need Help?

1. **Check README:** [README.md](README.md)
2. **See CONTRIBUTING:** [CONTRIBUTING.md](CONTRIBUTING.md)
3. **Search Issues:** [GitHub Issues](https://github.com/io-m1/creativeguard-core/issues)
4. **Email Support:** support@creativeauthority.com

---

**Last Updated:** 2026-01-26  
**Version:** 0.1.0-MVP
