"""
Run with: python run.py
Or:       uvicorn app.main:app --reload --port 3000
"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("app.main:app", host="0.0.0.0", port=3000, reload=True, log_level="info")
