import os
import json
import asyncio
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from playwright.async_api import async_playwright, Browser, Playwright

# Provide a fallback for missing OpenAI API key locally so the import doesn't crash entirely.
if "OPENAI_API_KEY" not in os.environ:
    os.environ["OPENAI_API_KEY"] = "sk-placeholder"

try:
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import SystemMessage, HumanMessage, BaseMessage
    from langgraph.prebuilt import create_react_agent
    from langchain_core.tools import tool
except ImportError:
    pass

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
SESSION_STORE: Dict[str, List[BaseMessage]] = {}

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
@tool
async def search_harley_davidson(query: str) -> str:
    """Intercepts live search data from Harley Davidson website for products matching the query."""
    if not browser_instance:
        return json.dumps({"error": "Browser not initialized yet."})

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

    return json.dumps(extracted_products)

# LangChain Setup
try:
    llm = ChatOpenAI(model="gpt-4o", temperature=0)
    agent_executor = create_react_agent(llm, [search_harley_davidson])
except Exception as e:
    print(f"Error setting up LangChain Agent: {e}. Provide an OPENAI_API_KEY environment variable.")
    agent_executor = None

@app.post("/chat", response_model=ChatResponse)
async def chat_endpoint(req: ChatRequest):
    if not agent_executor:
        raise HTTPException(status_code=500, detail="LangChain Agent not setup.")

    # Retrieve or Initialize Session History
    messages = SESSION_STORE.get(req.session_id, [
        SystemMessage(content="You are a helpful Harley-Davidson assistant. You help people find motorcycles, gear, and parts by using the search_harley_davidson tool. Provide a brief friendly response about the items. If you cannot find what they want, say so.")
    ])
    
    messages.append(HumanMessage(content=req.message))
    
    try:
        response_state = await agent_executor.ainvoke({"messages": messages})
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
         
    final_messages = response_state["messages"]
    SESSION_STORE[req.session_id] = final_messages
    
    final_ai_msg = final_messages[-1].content
    
    # Try to extract products if the tool was called in this recent interaction
    extracted_products = []
    # Walk backward from the end looking for the most recent tool call
    for msg in reversed(final_messages):
        if isinstance(msg, HumanMessage):
             break # Reached the message we just sent, stop looking further back
        if hasattr(msg, "type") and msg.type == "tool":
            try:
                 data = json.loads(msg.content)
                 if isinstance(data, list):
                     extracted_products = data
            except Exception:
                 pass
            break

    return ChatResponse(response=final_ai_msg, products=extracted_products)
