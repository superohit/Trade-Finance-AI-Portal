# TradeOS — Compliance AI

## Setup

```bash
pip install -r requirements.txt
cp .env .env        # add your GEMINI_API_KEY
python run.py               # open http://localhost:3000
```

## Structure

```
tradeos/
├── app/
│   ├── main.py         # FastAPI routes + HTML serving
│   ├── models.py       # Pydantic request/response models
│   ├── compliance.py   # Statutory rule engine
│   ├── ai_client.py    # Gemini AI integration
│   └── templates/
│       └── index.html  # UI
├── run.py
├── requirements.txt
└── .env
```
