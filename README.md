# TradeOS — DGFT Compliance AI (100% Python)

No Node.js. No npm. No build step. One command to run.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env        # add your GEMINI_API_KEY
python run.py               # open http://localhost:3000
```

## Structure

```
tradeos_v2/
├── app/
│   ├── main.py         # FastAPI routes + HTML serving
│   ├── models.py       # Pydantic request/response models
│   ├── compliance.py   # Statutory rule engine
│   ├── ai_client.py    # Gemini AI integration
│   └── templates/
│       └── index.html  # Full UI — vanilla JS, Tailwind CDN
├── run.py
├── requirements.txt
└── .env.example
```

## API endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/` | Serve the web UI |
| GET | `/api/watchlist` | List sanctioned entities |
| POST | `/api/watchlist` | Add or edit entity |
| DELETE | `/api/watchlist/{entity}` | Remove entity |
| POST | `/api/trade/comply` | Run compliance audit |
| POST | `/api/rag/extract` | Extract text from PDF/DOCX/TXT |
| POST | `/api/rag/query` | Grounded RAG query |
