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
    cart_updated: bool = False
    
class StructuredSearchRequest(BaseModel):
    query: str
    facets: Optional[Dict[str, str]] = None

class SearchResponse(BaseModel):
    products: List[ProductResponse] = []
    facets: Dict[str, Any] = {}

from ai_agent.graph import app
from langchain_core.messages import HumanMessage

@router.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    config = {"configurable": {"thread_id": req.session_id}}
    
    # Allow the frontend to pass a selected product code in the message
    # Format: "__SELECT_PRODUCT__:<code>" is a special signal
    selected_product_code = None
    message_text = req.message
    if req.message.startswith("__SELECT_PRODUCT__:"):
        selected_product_code = req.message.split(":", 1)[1].strip()
        message_text = f"I'd like this product (code: {selected_product_code})"

    input_state: dict = {
        "messages": [HumanMessage(content=message_text)],
        "session_id": req.session_id,
    }
    if selected_product_code:
        input_state["selected_product_code"] = selected_product_code
        input_state["intent"] = "finalizing"
        input_state["missing_info"] = ["size", "delivery_option", "confirmation"]
        input_state["collected_info"] = {}

    try:
        result = await app.ainvoke(input_state, config=config)

        last_message = result["messages"][-1]
        bot_response = last_message.content

        # Products are stored in state['last_products'] by search_node
        raw_products = result.get("last_products") or []
        products = raw_products[:6]  # cap at 6

        # cart_updated flag from finalizer
        cart_updated = last_message.additional_kwargs.get("cart_updated", False)

        return ChatResponse(response=bot_response, products=products, cart_updated=cart_updated)
    except Exception as e:
        import traceback
        print(f"[chat_endpoint] Graph execution error: {e}\n{traceback.format_exc()}")
        return ChatResponse(response="I'm having trouble right now. Please try again!", products=[])

@router.post("/search", response_model=SearchResponse)
async def structured_search_endpoint(req: StructuredSearchRequest):
    search_data = await search_products(req.query, req.facets)
    products = search_data.get("products", [])
    facets = search_data.get("facets", {})
    return SearchResponse(products=products, facets=facets)
