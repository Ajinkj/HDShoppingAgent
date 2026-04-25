import os
import json
import asyncio
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from playwright.async_api import async_playwright, Browser, Playwright

# --- Playwright Singleton Setup ---
playwright_instance: Optional[Playwright] = None
browser_instance: Optional[Browser] = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global playwright_instance, browser_instance
    print("Starting Playwright Headless Browser...")
    playwright_instance = await async_playwright().start()
    browser_instance = await playwright_instance.chromium.launch(headless=True)
    yield
    print("Shutting down Playwright Headless Browser...")
    if browser_instance:
        await browser_instance.close()
    if playwright_instance:
        await playwright_instance.stop()

# --- FastAPI Initialization ---
app = FastAPI(lifespan=lifespan)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- State & Data Models ---
# In-memory Session Management
SESSION_STORE: Dict[str, List[dict]] = {}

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

# --- Tool Definition ---
async def search_harley_davidson(query: str) -> List[dict]:
    """Intercepts live search data from Harley Davidson website for products matching the query."""
    if not browser_instance:
        return []

    context = await browser_instance.new_context()
    page = await context.new_page()
    
    extracted_products = []
    response_event = asyncio.Event()

    async def handle_response(response):
        if "www.harley-davidson.com/br/search/" in response.url and response.request.resource_type in ["fetch", "xhr"]:
            try:
                body = await response.json()
                if "response" in body and "docs" in body["response"]:
                    docs = body["response"]["docs"]
                    for doc in docs[:5]: # Extract up to 5 items
                        item = {
                            "baseProductCode": doc.get("baseProductCode", ""),
                            "pid": doc.get("pid", ""),
                            "title": doc.get("title", doc.get("formattedName", "")),
                            "priceFormatted": doc.get("priceFormatted", ""),
                            "primaryThumbnailUrl": doc.get("defaultProductThumbnailUrl", doc.get("primaryThumbnailUrl", ""))
                        }
                        extracted_products.append(item)
                    response_event.set()
            except Exception as e:
                print(f"Error extracting JSON from intercepted response: {e}")

    page.on("response", handle_response)
    
    try:
        # Use query directly for now as simple stub since we turned off the AI for this phase
        url = f"https://www.harley-davidson.com/us/en/search.html?q={query}"
        asyncio.create_task(page.goto(url, wait_until="networkidle"))
        
        try:
            await asyncio.wait_for(response_event.wait(), timeout=12.0)
        except asyncio.TimeoutError:
            print("Timeout waiting for Bloomreach intercept...")
    except Exception as e:
         print(f"Error navigating: {e}")
    finally:
        await context.close()

    return extracted_products

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    # Initialize history
    if req.session_id not in SESSION_STORE:
        SESSION_STORE[req.session_id] = []
        
    SESSION_STORE[req.session_id].append({"role": "user", "message": req.message})

    # Since AI is reserved for Phase 2, we directly query the site using the raw text
    products = await search_harley_davidson(req.message)
    
    if len(products) > 0:
        bot_response = f"Here are some items I found for '{req.message}':"
    else:
        bot_response = f"I couldn't find any items matching '{req.message}'. Please try another search term!"
        
    SESSION_STORE[req.session_id].append({"role": "agent", "message": bot_response})

    return ChatResponse(response=bot_response, products=products)
