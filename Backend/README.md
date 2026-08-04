# Cohere Aya Translation Service

A production-grade FastAPI backend for translating text between English and Indian languages using Cohere's Aya model family.

## Quick Start

```bash
cp .env.example .env
# Edit .env and set COHERE_API_KEY

pip install -e ".[dev]"
uvicorn aya_translation.main:app --reload
```

## Docker

```bash
docker-compose up --build
```

API docs available at: http://localhost:8000/docs
