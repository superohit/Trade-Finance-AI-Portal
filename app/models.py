from typing import Optional, List
from pydantic import BaseModel


class PartyDetails(BaseModel):
    name: str
    country: str
    address: str


class FinancialDetails(BaseModel):
    amount: float
    currency: str
    issuingBank: str
    expiryDate: Optional[str] = ""


class TradeTransactionPayload(BaseModel):
    transactionId: Optional[str] = None
    importer: PartyDetails
    exporter: PartyDetails
    financials: FinancialDetails
    portOfLoading: str
    portOfDischarge: str
    goodsDescription: str
    timestamp: Optional[str] = None


class WatchlistAddRequest(BaseModel):
    entity: str
    old_entity: Optional[str] = None


class DocumentChunk(BaseModel):
    id: str
    filename: str
    content: str


class RAGExtractRequest(BaseModel):
    filename: Optional[str] = ""
    base64: str
    mime_type: Optional[str] = ""


class RAGQueryRequest(BaseModel):
    question: str
    documents: List[DocumentChunk]
