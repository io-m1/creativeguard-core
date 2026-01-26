# Contributing to CreativeGuard Core

Thank you for your interest in contributing to CreativeGuard Core!

## Getting Started

1. **Fork the repository**
2. **Clone your fork:**
   ```bash
   git clone https://github.com/YOUR_USERNAME/creativeguard-core.git
   cd creativeguard-core
   ```
3. **Set up development environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate
   pip install poetry
   poetry install --with dev
   ```

## Development Guidelines

### Code Style
- **Formatter:** Black (line length: 100)
  ```bash
  black app/ tests/
  ```
- **Linter:** Flake8
  ```bash
  flake8 app/ --max-line-length=100
  ```
- **Type Hints:** Required for all functions
  ```bash
  mypy app/ --ignore-missing-imports
  ```

### Testing
- Write tests for all new features
- Run full test suite before committing:
  ```bash
  pytest tests/ -v --cov=app --cov-report=html
  ```
- Aim for 80%+ code coverage

### Commit Messages
Follow conventional commits:
```
feat: add semantic fingerprinting
fix: resolve race condition in cache
docs: update API examples
test: add integration tests for validation
refactor: optimize fingerprinting pipeline
```

## Pull Request Process

1. Create a feature branch:
   ```bash
   git checkout -b feature/your-feature-name
   ```
2. Make your changes with tests
3. Ensure all tests pass and coverage is maintained:
   ```bash
   pytest tests/ -v --cov=app --cov-report=term-missing
   ```
4. Update documentation if needed
5. Run linters and formatters:
   ```bash
   black app/ tests/
   flake8 app/ --max-line-length=100
   mypy app/ --ignore-missing-imports
   ```
6. Push and create PR with description of changes

## Security Issues

**Do not** create public issues for security vulnerabilities.

Report security issues privately to: security@creativeauthority.com

Include:
- Description of the vulnerability
- Steps to reproduce
- Potential impact
- Suggested fix (if any)

## Code Review

All PRs require:
- [ ] Passing CI/CD checks (GitHub Actions)
- [ ] Test coverage ≥ 80%
- [ ] Documentation updates (if applicable)
- [ ] One approving review from maintainers
- [ ] No merge conflicts

## Project Structure

```
app/
├── main.py              # FastAPI app entry point
├── api/v1/              # API endpoints (register, validate, etc.)
├── core/                # Core infrastructure (DB, config, logging)
├── services/            # Business logic (validation, fingerprinting)
├── schemas/             # Pydantic models for request/response
└── tasks/               # Celery background tasks

tests/
├── unit/                # Unit tests
├── integration/         # Integration tests
├── e2e/                 # End-to-end tests
└── conftest.py          # Pytest fixtures and configuration

docs/
├── architecture/        # Architecture and design docs
├── security/            # Security and compliance docs
├── deployment/          # Deployment guides
├── guides/              # Usage and development guides
└── history/             # Historical status reports

k8s/                     # Kubernetes deployment manifests
web/                     # Next.js frontend application
```

## Development Workflow

1. **Create feature branch** from `main`:
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feature/my-feature
   ```

2. **Make changes** and commit regularly:
   ```bash
   git add app/services/my_service.py tests/unit/test_my_service.py
   git commit -m "feat: add new fingerprinting algorithm"
   ```

3. **Push to your fork:**
   ```bash
   git push origin feature/my-feature
   ```

4. **Create Pull Request** on GitHub with:
   - Clear title: `feat: add semantic similarity detection`
   - Detailed description of changes
   - Reference any related issues: `Fixes #123`
   - Checklist of requirements

5. **Address review feedback** by pushing additional commits
6. **Maintainer merges** when all checks pass

## Local Development

### Running the API locally:
```bash
# Start supporting services
docker-compose up -d postgres redis

# Install dependencies
poetry install --with dev

# Run migrations (if any)
alembic upgrade head

# Start development server
poetry run python app/main.py
# Or with auto-reload:
poetry run uvicorn app.main:app --reload
```

### Running tests:
```bash
# All tests
pytest tests/

# Specific test file
pytest tests/unit/test_fingerprinting.py

# With coverage
pytest tests/ --cov=app --cov-report=html
```

### Running linters:
```bash
# Format code
black app/ tests/

# Check style
flake8 app/ --max-line-length=100

# Type checking
mypy app/ --ignore-missing-imports
```

## Documentation

- **API Documentation:** Available at `http://localhost:8000/docs` when running
- **OpenAPI Schema:** `http://localhost:8000/openapi.json`
- **Architecture Guide:** [docs/architecture/](docs/architecture/)
- **Deployment Guide:** [docs/deployment/](docs/deployment/)

## Licensing

By contributing, you agree that your contributions will be licensed under AGPL-3.0 License.

See [LICENSE](LICENSE) for full details.

## Questions?

- **Issues:** Open an issue on GitHub
- **Discussions:** Use GitHub Discussions for questions
- **Email:** support@creativeauthority.com

---

Happy contributing! 🚀
