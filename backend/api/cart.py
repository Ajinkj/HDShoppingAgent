from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional
import uuid

router = APIRouter()

# In-memory cart store. Structure: { session_id: [ CartItem, ... ] }
carts = {}

class CartItem(BaseModel):
    id: str
    product_code: str
    name: str
    size: str
    delivery_option: str
    price_formatted: str
    image_url: Optional[str] = None

class AddToCartRequest(BaseModel):
    session_id: str
    product_code: str
    name: str
    size: str
    delivery_option: str
    price_formatted: str
    image_url: Optional[str] = None

class RemoveFromCartRequest(BaseModel):
    session_id: str
    item_id: str

class ClearCartRequest(BaseModel):
    session_id: str

@router.get("/cart/{session_id}")
async def get_cart(session_id: str):
    return {"items": carts.get(session_id, [])}

@router.post("/cart/add")
async def add_to_cart(req: AddToCartRequest):
    if req.session_id not in carts:
        carts[req.session_id] = []
    
    item = CartItem(
        id=str(uuid.uuid4()),
        product_code=req.product_code,
        name=req.name,
        size=req.size,
        delivery_option=req.delivery_option,
        price_formatted=req.price_formatted,
        image_url=req.image_url
    )
    carts[req.session_id].append(item)
    return {"status": "success", "item": item}

@router.post("/cart/remove")
async def remove_from_cart(req: RemoveFromCartRequest):
    if req.session_id in carts:
        carts[req.session_id] = [item for item in carts[req.session_id] if item.id != req.item_id]
    return {"status": "success"}

@router.post("/cart/clear")
async def clear_cart(req: ClearCartRequest):
    if req.session_id in carts:
        carts[req.session_id] = []
    return {"status": "success"}
