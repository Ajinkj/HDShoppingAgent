from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional, Dict, Any
from services.harley_service import search_products

router = APIRouter()

SESSION_STORE = {}

class ChatRequest(BaseModel):
    message: str
    session_id: str

class ProductResponse(BaseModel):
    baseProductCode: str
    pid: Optional[str] = None
    title: Optional[str] = None
    priceFormatted: Optional[str] = None
    primaryThumbnailUrl: Optional[str] = None

class ChatResponse(BaseModel):
    response: str
    products: List[ProductResponse] = []
    
class StructuredSearchRequest(BaseModel):
    query: str
    facets: Optional[Dict[str, str]] = None

class SearchResponse(BaseModel):
    products: List[ProductResponse] = []
    facets: Dict[str, Any] = {}

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    if req.session_id not in SESSION_STORE:
        SESSION_STORE[req.session_id] = []
        
    SESSION_STORE[req.session_id].append({"role": "user", "message": req.message})
    search_data = await search_products(req.message)
    products = search_data.get("products", [])
    
    if len(products) > 0:
        bot_response = f"Here are some items I found for '{req.message}':"
    else:
        bot_response = f"I couldn't find any items matching '{req.message}'. Please try another search term!"
        
    SESSION_STORE[req.session_id].append({"role": "agent", "message": bot_response})
    return ChatResponse(response=bot_response, products=products)

@router.post("/search", response_model=SearchResponse)
async def structured_search_endpoint(req: StructuredSearchRequest):
    search_data = await search_products(req.query, req.facets)
    products = search_data.get("products", [])
    facets = search_data.get("facets", {})
    return SearchResponse(products=products, facets=facets)
