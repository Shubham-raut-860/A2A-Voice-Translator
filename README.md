# A2A Voice Translator

Real-time voice-to-voice translation across 100+ languages. Speak into the mic, get translated speech back.

Uses Cohere's Aya Expanse 32B for translation and Google Gemini for the voice interface on the frontend side.

## Stack

- **Backend:** FastAPI + Cohere SDK, SQLAlchemy async, Alembic migrations
- **Frontend:** TypeScript + Vite, Web Speech API, Gemini voice
- **Caching:** LRU in-memory for dev, Redis for production
- Rate limiting, batch translation (up to 50 items), translation history with configurable retention

## Running it

Backend:
```bash
cd Backend
pip install -e ".[dev]"
cp ../.env.example .env
alembic upgrade head
uvicorn src.aya_translation.main:app --reload
```

Frontend:
```bash
cd Frontend
npm install && npm run dev
```

You'll need a Cohere API key and Gemini API key — see `.env.example`.
