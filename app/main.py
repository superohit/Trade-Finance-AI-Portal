import os
import io
import base64
import logging
from urllib.parse import unquote
from pathlib import Path

import fitz  # PyMuPDF
import docx  # python-docx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi import Request

from app.models import (
    TradeTransactionPayload,
    WatchlistAddRequest,
    RAGExtractRequest,
    RAGQueryRequest,
)
from app.compliance import check_rule_compliance, SANCTIONED_ENTITIES
from app.ai_client import run_compliance_audit, run_rag_query, extract_pdf_with_gemini

load_dotenv()
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="TradeOS Compliance API", version="2.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

TEMPLATES_DIR = Path(__file__).parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


# ─── Serve UI ─────────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def serve_ui(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


# ─── Watchlist ────────────────────────────────────────────────────────────────

@app.get("/api/watchlist")
async def get_watchlist():
    return {"watchlist": list(SANCTIONED_ENTITIES)}


@app.post("/api/watchlist")
async def add_or_edit_entity(payload: WatchlistAddRequest):
    entity = payload.entity.strip().upper()
    if not entity:
        raise HTTPException(status_code=400, detail="Watchlist entity name is required.")
    if payload.old_entity:
        SANCTIONED_ENTITIES.discard(payload.old_entity.strip().upper())
    SANCTIONED_ENTITIES.add(entity)
    return {"success": True, "watchlist": list(SANCTIONED_ENTITIES)}


@app.delete("/api/watchlist/{entity}")
async def delete_entity(entity: str):
    entity_upper = unquote(entity).upper().strip()
    deleted = entity_upper in SANCTIONED_ENTITIES
    SANCTIONED_ENTITIES.discard(entity_upper)
    return {"success": True, "deleted": deleted, "watchlist": list(SANCTIONED_ENTITIES)}


# ─── Compliance Audit ─────────────────────────────────────────────────────────

@app.post("/api/trade/comply")
async def trade_comply(tx: TradeTransactionPayload):
    try:
        rules_report = check_rule_compliance(tx)
        ai_report = await run_compliance_audit(tx, rules_report)
        return {"rulesReport": rules_report, "aiReport": ai_report}
    except Exception as e:
        logger.error(f"Compliance audit error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── RAG Extract ──────────────────────────────────────────────────────────────

@app.post("/api/rag/extract")
async def rag_extract(payload: RAGExtractRequest):
    try:
        if not payload.base64:
            raise HTTPException(status_code=400, detail="No base64 file buffer supplied.")

        raw_bytes = base64.b64decode(payload.base64)
        fname = (payload.filename or "").lower()
        extracted_text = ""

        if fname.endswith(".pdf") or payload.mime_type == "application/pdf":
            logger.info(f"[RAG] Processing PDF: {payload.filename}")
            extracted_text = await extract_pdf_with_gemini(payload.base64, payload.filename)
            if not extracted_text:
                logger.info(f"[RAG] Falling back to PyMuPDF for: {payload.filename}")
                pdf_doc = fitz.open(stream=raw_bytes, filetype="pdf")
                extracted_text = "\n".join(page.get_text() for page in pdf_doc)
                pdf_doc.close()

        elif fname.endswith(".docx") or "wordprocessingml" in (payload.mime_type or ""):
            logger.info(f"[RAG] Processing DOCX: {payload.filename}")
            doc = docx.Document(io.BytesIO(raw_bytes))
            extracted_text = "\n".join(p.text for p in doc.paragraphs)

        else:
            extracted_text = raw_bytes.decode("utf-8", errors="replace")

        if not extracted_text.strip():
            extracted_text = f"[Empty or unparseable source file: {payload.filename}]"

        return {
            "success": True,
            "filename": payload.filename,
            "extractedText": extracted_text,
            "extCharLength": len(extracted_text),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"RAG extraction error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ─── RAG Query ────────────────────────────────────────────────────────────────

@app.post("/api/rag/query")
async def rag_query(payload: RAGQueryRequest):
    try:
        if not payload.documents:
            raise HTTPException(status_code=400, detail="Knowledge base is empty. Load compliance manuals before querying.")
        return await run_rag_query(payload.question, payload.documents)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"RAG query error: {e}")
        raise HTTPException(status_code=500, detail=str(e))
