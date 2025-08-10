# Replicate Hub Backend

Backend API for Replicate Hub - AI template management platform built with FastAPI.

## Features

- **Authentication**: JWT-based authentication with user registration and login
- **Multi-tenant Workspaces**: Support for team workspaces and collaboration
- **Template Management**: CRUD operations for AI templates with rich metadata
- **AI Model Integration**: Support for Replicate, OpenAI, Hugging Face, and custom providers
- **Background Job Processing**: Celery-based async template execution
- **Real-time Updates**: WebSocket streaming for live logs and status updates
- **File Storage**: AWS S3/Cloudflare R2 integration for media and file uploads
- **API Documentation**: Auto-generated OpenAPI/Swagger docs

## Tech Stack

- **Framework**: FastAPI (Python 3.11+)
- **Database**: PostgreSQL with SQLAlchemy ORM
- **Queue**: Celery + Redis for background jobs
- **Storage**: AWS S3 / Cloudflare R2
- **Auth**: JWT tokens with bcrypt password hashing
- **Real-time**: WebSockets for live updates
- **Deployment**: Docker + docker-compose

## Quick Start

### Prerequisites

- Python 3.11+
- Docker and Docker Compose
- PostgreSQL (if running locally)
- Redis (if running locally)

### Using Docker (Recommended)

1. Clone the repository:
```bash
git clone <repository-url>
cd replicate-hub-backend
```

2. Copy environment variables:
```bash
cp env.example .env
```

3. Update `.env` with your configuration (API keys, etc.)

4. Start all services:
```bash
docker-compose up --build
```

The API will be available at:
- **API**: http://localhost:8000
- **API Docs**: http://localhost:8000/docs
- **Celery Flower**: http://localhost:5555

### Local Development

1. Install dependencies:
```bash
pip install -r requirements.txt
# or with poetry
poetry install
```

2. Set up environment:
```bash
cp env.example .env
# Edit .env with your database and API credentials
```

3. Start PostgreSQL and Redis:
```bash
# Using Docker
docker run -d -p 5432:5432 -e POSTGRES_PASSWORD=password postgres:15
docker run -d -p 6379:6379 redis:7-alpine
```

4. Run database migrations:
```bash
alembic upgrade head
```

5. Start the development server:
```bash
uvicorn app.main:app --reload
```

6. Start Celery worker (in another terminal):
```bash
celery -A app.workers.celery_app worker --loglevel=info
```

## API Documentation

Once the server is running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## API Endpoints

### Authentication
- `POST /api/auth/register` - Register new user
- `POST /api/auth/login` - Login user
- `GET /api/auth/me` - Get current user

### Workspaces
- `GET /api/workspaces` - List workspaces
- `POST /api/workspaces` - Create workspace
- `GET /api/workspaces/{id}` - Get workspace
- `PUT /api/workspaces/{id}` - Update workspace
- `DELETE /api/workspaces/{id}` - Delete workspace

### Templates
- `GET /api/templates` - List templates
- `POST /api/templates` - Create template
- `GET /api/templates/{id}` - Get template
- `PUT /api/templates/{id}` - Update template
- `DELETE /api/templates/{id}` - Delete template
- `POST /api/templates/{id}/clone` - Clone template
- `GET /api/templates/search` - Search templates

### Template Runs
- `POST /api/templates/{id}/run` - Execute template
- `GET /api/runs` - List runs
- `GET /api/runs/{id}` - Get run details
- `GET /api/runs/{id}/logs` - Get run logs
- `GET /api/runs/{id}/status` - Get run status

### WebSocket
- `WS /ws/runs/{run_id}/logs` - Real-time log streaming

## Environment Variables

Key environment variables (see `env.example` for complete list):

```env
# Database
DATABASE_URL=postgresql://postgres:password@localhost:5432/replicate_hub

# Redis
REDIS_URL=redis://localhost:6379/0
CELERY_BROKER_URL=redis://localhost:6379/1

# JWT Authentication
SECRET_KEY=your-secret-key-here
ACCESS_TOKEN_EXPIRE_MINUTES=30

# AI Provider APIs
REPLICATE_API_TOKEN=your-replicate-token
OPENAI_API_KEY=your-openai-key
HUGGINGFACE_API_TOKEN=your-hf-token

# AWS S3 / Cloudflare R2
AWS_ACCESS_KEY_ID=your-access-key
AWS_SECRET_ACCESS_KEY=your-secret-key
S3_BUCKET=your-bucket-name
```

## Database Migrations

Create new migration:
```bash
alembic revision --autogenerate -m "Description of changes"
```

Apply migrations:
```bash
alembic upgrade head
```

## Testing

Run tests:
```bash
pytest
```

Run with coverage:
```bash
pytest --cov=app --cov-report=html
```

## Architecture

```
app/
├── api/                 # API routes and dependencies
│   ├── routes/         # Route handlers
│   └── deps.py         # Dependencies (auth, db)
├── db/                 # Database models and connection
│   ├── models.py       # SQLAlchemy models
│   └── base.py         # Database setup
├── schemas/            # Pydantic models for validation
├── services/           # Business logic services
│   ├── auth_service.py # Authentication logic
│   └── provider_service.py # AI provider integrations
├── workers/            # Celery background tasks
│   ├── celery_app.py   # Celery configuration
│   └── tasks.py        # Task definitions
├── utils/              # Utility functions
│   ├── websocket_manager.py # WebSocket management
│   └── s3.py           # File storage utilities
├── config.py           # Configuration settings
└── main.py             # FastAPI application
```

## AI Provider Integration

The system supports multiple AI providers:

### Replicate
- Model execution via Replicate API
- Streaming results and progress updates
- Support for various model types

### OpenAI
- GPT models for text generation
- DALL-E for image generation
- Streaming chat completions

### Hugging Face
- Inference API integration
- Support for various model types
- Custom model endpoints

### Custom Providers
- HTTP endpoint integration
- Configurable request/response handling
- Custom authentication support

## Deployment

### Docker Production Setup

1. Update docker-compose.yml for production
2. Set production environment variables
3. Use proper secrets management
4. Configure SSL/TLS termination
5. Set up monitoring and logging

### Kubernetes Deployment

Example manifests available in `k8s/` directory (create as needed).

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run tests and linting
6. Submit a pull request

## License

[MIT License](LICENSE)

## Support

For questions or issues, please:
1. Check the documentation
2. Search existing issues
3. Create a new issue with detailed information