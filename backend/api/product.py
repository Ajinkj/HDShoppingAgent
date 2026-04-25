from fastapi import APIRouter, HTTPException
from services.harley_service import get_product_details

router = APIRouter()

@router.get("/product/{base_product_code}")
async def fetch_product_details(base_product_code: str):
    details = await get_product_details(base_product_code)
    if not details:
        raise HTTPException(status_code=404, detail="Product details not found")
    return details
