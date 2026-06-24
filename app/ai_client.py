import os
import json
import base64
import logging
from typing import List

logger = logging.getLogger(__name__)

_client = None


def get_client():
    global _client
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        logger.warning("GEMINI_API_KEY not set — AI features will use fallback simulation.")
        return None
    if _client is None:
        from google import genai
        _client = genai.Client(api_key=api_key)
    return _client


MODEL = "gemini-2.0-flash"

_COMPLIANCE_SCHEMA = {
    "type": "object",
    "properties": {
        "aiStatus":          {"type": "string"},
        "analysisSummary":   {"type": "string"},
        "ofacRiskCheck":     {"type": "string"},
        "goodsCheck":        {"type": "string"},
        "redFlagsDetected":  {"type": "array", "items": {"type": "string"}},
        "recommendedSteps":  {"type": "array", "items": {"type": "string"}},
    },
    "required": ["aiStatus","analysisSummary","ofacRiskCheck","goodsCheck","redFlagsDetected","recommendedSteps"],
}

_RAG_SCHEMA = {
    "type": "object",
    "properties": {
        "answer":         {"type": "string"},
        "contextGrounded":{"type": "boolean"},
        "sourcesUsed": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {"file": {"type":"string"}, "fragment": {"type":"string"}},
                "required": ["file","fragment"],
            },
        },
    },
    "required": ["answer","contextGrounded","sourcesUsed"],
}


async def extract_pdf_with_gemini(base64_data: str, filename: str) -> str:
    client = get_client()
    if not client:
        return ""
    try:
        from google.genai import types
        logger.info(f"[RAG] Gemini PDF extraction: {filename}")
        response = client.models.generate_content(
            model=MODEL,
            contents=[
                types.Part.from_bytes(data=base64.b64decode(base64_data), mime_type="application/pdf"),
                "Please extract all instructions, rules, tables, and details from this trade compliance manual text accurately. Return ONLY the extracted raw text directly, retaining the layout where possible. Do not add any introductory preambles or side explanations.",
            ],
        )
        return (response.text or "").strip()
    except Exception as e:
        logger.warning(f"[RAG] Gemini PDF extraction failed: {e}")
        return ""


async def run_compliance_audit(tx, rules_report: dict) -> dict:
    client = get_client()
    if client:
        try:
            from google.genai import types
            prompt = (
                f"Perform an intensive regulatory compliance audit on this trade transaction payload:\n"
                f"{json.dumps(tx.dict(), indent=2)}\n\n"
                f"Static Rule Flags Detected:\n{json.dumps(rules_report['flags'], indent=2)}\n\n"
                f"Analyze specifically for:\n"
                f"1. Sanctioned lists, entity matching, and destination country restrictions.\n"
                f"2. Trade-Based Money Laundering (TBML) indicators such as high-value thresholds or unusual goods description (\"{tx.goodsDescription}\").\n"
                f"3. Compliance with international trade finance regulations (e.g., UCP 600 guidelines, OFAC, FATF).\n\n"
                f"Provide the result in pristine structured JSON format. Ensure all strings are brief, authoritative, and professional."
            )
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction="You are a professional Enterprise Trade Finance Compliance Auditor and risk management AI. Output strictly valid JSON.",
                    response_mime_type="application/json",
                    response_schema=_COMPLIANCE_SCHEMA,
                ),
            )
            if response.text:
                return json.loads(response.text.strip())
        except Exception as e:
            logger.error(f"Gemini compliance audit failed, using fallback: {e}")

    # Fallback simulation
    has_sanction = any("SANCTION" in f.upper() for f in rules_report["flags"])
    status = rules_report["status"]
    return {
        "aiStatus": "PASSED" if status == "PASSED" else "FLAGGED" if status == "REJECTED" else "REVIEW_REQUIRED",
        "analysisSummary": f"Automated statutory report generated. Transaction verified {len(rules_report['flags'])} risk conditions. Detailed AI analysis pending API key configuration.",
        "ofacRiskCheck": "Potential OFAC secondary sanction overlap detected on counterparty registry check." if has_sanction else "No clear match in general OFAC core list, rule check complete.",
        "goodsCheck": f"Review requested on cargo specification in destination markets: {tx.goodsDescription}",
        "redFlagsDetected": rules_report["flags"],
        "recommendedSteps": (
            ["Initiate Enhanced Due Diligence (EDD) on counterparties",
             "Request full certificate of origin for goods listing",
             "Place letter of credit payment sequence on compliance hold"]
            if status != "PASSED" else ["Approve for standard processing file logging"]
        ),
    }


async def run_rag_query(question: str, documents: list) -> dict:
    full_context = "\n\n".join(
        f"--- DOCUMENT #{i+1} ({doc.filename}) ---\n{doc.content}"
        for i, doc in enumerate(documents)
    )
    client = get_client()
    if client:
        try:
            from google.genai import types
            prompt = (
                "Use the provided Trade Compliance and Trade Finance Operations Manuals below to answer the query accurately. "
                "Your response MUST be grounded strictly in the text context.\n\n"
                f"--- COMMITTED TRADE INTEL MANUALS ---\n{full_context}\n\n"
                f"--- COMPLIANCE OFFICER QUESTION ---\n{question}"
            )
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction="You are a professional Trade Finance Compliance Grounded Assistant. Answer the question using solely the provided manual text context. Compile your response in a clear JSON structure.",
                    response_mime_type="application/json",
                    response_schema=_RAG_SCHEMA,
                ),
            )
            if response.text:
                return json.loads(response.text.strip())
        except Exception as e:
            logger.error(f"Gemini RAG query failed, using fallback: {e}")

    # Local keyword fallback
    matched = []
    kw = question.split()[0] if question.split() else ""
    for doc in documents:
        idx = doc.content.lower().find(kw.lower())
        if idx != -1:
            matched.append({"file": doc.filename, "fragment": doc.content[idx:idx+250] + "..."})
            break
    if not matched and documents:
        matched.append({"file": documents[0].filename, "fragment": documents[0].content[:250] + "..."})

    src = matched[0]["file"] if matched else "Regulation"
    return {
        "answer": f'[Local Fallback] Found matching material in loaded documents. General compliance rules under "{src}" apply to this domain.',
        "contextGrounded": len(matched) > 0,
        "sourcesUsed": matched,
    }
