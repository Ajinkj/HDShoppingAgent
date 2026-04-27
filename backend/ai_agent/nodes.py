"""
AI Agent Nodes — Production Implementation
Fixes applied:
1. All LLM calls are async (ainvoke / awith_structured_output)
2. Manual JSON parsing fallback so structured output never hard-crashes
3. Products are stored in state-level 'last_products' list, not in AIMessage.additional_kwargs
4. Every node has a try/except so crashes produce a friendly message, not a 500
5. State fields accessed with .get() and sensible defaults throughout
"""

import os
import json
import re
import uuid
from typing import List, Optional
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from pydantic import BaseModel, Field
from .state import AgentState
from services.harley_service import search_products, get_product_details
from api.cart import carts, CartItem

load_dotenv()

SYSTEM_PERSONA = (
    "You are Dakota, a rugged and knowledgeable Harley-Davidson gear expert with 15 years of riding experience. "
    "You speak with passion, confidence and a love for the open road. "
    "Be concise, warm and helpful. Never be overly salesy."
)

_llm: Optional[ChatGoogleGenerativeAI] = None

def get_llm() -> ChatGoogleGenerativeAI:
    global _llm
    if _llm is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise ValueError("GEMINI_API_KEY not set in environment")
        _llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=key,
            temperature=0.7
        )
    return _llm


# ─── Helper: parse JSON from LLM text with fallback ──────────────────────────

def _extract_json(text: str) -> dict:
    """Try to extract a JSON object from the LLM response text."""
    # Try direct parse first
    try:
        return json.loads(text.strip())
    except Exception:
        pass
    # Try extracting from markdown code blocks
    match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except Exception:
            pass
    # Try finding first { ... }
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    return {}


# ─── Router ──────────────────────────────────────────────────────────────────

async def router_node(state: AgentState) -> dict:
    try:
        last_msg = state["messages"][-1].content
        current_intent = state.get("intent", "general")
        purchase_plan = state.get("purchase_plan") or []
        current_plan_item = state.get("current_plan_item")
        selected_code = state.get("selected_product_code")

        # If mid-finalization keep going
        if current_intent == "finalizing" and selected_code:
            return {"intent": "finalizing"}

        prompt = f"""Analyze this Harley-Davidson shopping assistant message and classify intent.

Context:
- Active shopping plan: {purchase_plan}
- Currently focused on: {current_plan_item}
- Selected product code: {selected_code}

User message: "{last_msg}"

Classify intent as one of:
- "planning" — user wants to buy MULTIPLE items together (e.g. "full riding gear", "complete kit")
- "searching" — user wants to find a specific product or one type (e.g. "show helmets", "I want a jacket")
- "finalizing" — user is giving size, delivery preference, or confirming to add to cart
- "skip_item" — user explicitly wants to skip the current plan item
- "general" — general chat or questions

Respond with ONLY valid JSON, no extra text:
{{"intent": "<one of the above>", "action_item": "<product type if searching/planning, else empty string>"}}
"""
        resp = await get_llm().ainvoke([HumanMessage(content=prompt)])
        parsed = _extract_json(resp.content)

        intent = parsed.get("intent", "general")
        action_item = parsed.get("action_item", "")

        # Validate intent is one of the known values
        valid_intents = {"planning", "searching", "finalizing", "skip_item", "general"}
        if intent not in valid_intents:
            intent = "searching" if any(w in last_msg.lower() for w in ["helmet", "jacket", "glove", "boot", "gear", "show", "find", "look"]) else "general"

        new_state: dict = {"intent": intent}
        if intent == "searching" and action_item and not current_plan_item:
            new_state["current_plan_item"] = action_item

        return new_state

    except Exception as e:
        print(f"[router_node] error: {e}")
        return {"intent": "general"}


# ─── Planner ─────────────────────────────────────────────────────────────────

async def planner_node(state: AgentState) -> dict:
    try:
        last_msg = state["messages"][-1].content

        prompt = f"""The rider wants to buy a full set of riding gear.

User said: "{last_msg}"

Create a logical, ordered purchase plan and write an engaging response.
Respond with ONLY valid JSON:
{{
  "purchase_plan": ["helmet", "jacket", "gloves", "boots"],
  "response_message": "Your message to the rider confirming the plan and asking a preference question about the first item"
}}

Rules:
- purchase_plan must be a list of simple product category strings
- response_message must be enthusiastic, mention the full plan, and end by asking a preference for the first item
"""
        resp = await get_llm().ainvoke([
            SystemMessage(content=SYSTEM_PERSONA),
            HumanMessage(content=prompt)
        ])
        parsed = _extract_json(resp.content)
        plan = parsed.get("purchase_plan", ["helmet", "jacket", "gloves"])
        response_msg = parsed.get("response_message", f"Great! Let's gear you up. We'll start with a helmet — any color or style preference?")

        return {
            "purchase_plan": plan,
            "current_plan_item": plan[0] if plan else "helmet",
            "messages": [AIMessage(content=response_msg)],
            "intent": "searching",
            "collected_info": {},
            "missing_info": [],
            "selected_product_code": None,
        }

    except Exception as e:
        print(f"[planner_node] error: {e}")
        return {
            "messages": [AIMessage(content="Let's get you kitted out! I'll help you find a complete riding setup — starting with a helmet. What style are you going for?")],
            "purchase_plan": ["helmet", "jacket", "gloves"],
            "current_plan_item": "helmet",
            "intent": "searching",
        }


# ─── Search ───────────────────────────────────────────────────────────────────

async def search_node(state: AgentState) -> dict:
    try:
        current_plan_item = state.get("current_plan_item") or "Harley Davidson gear"
        last_msg = state["messages"][-1].content

        # Build a refined search query
        query_prompt = f"""Generate a concise 2-4 word Harley-Davidson product search query.
Product type: {current_plan_item}
User preferences from message: "{last_msg}"
Incorporate any stated preference (color, style, type). 
Respond with ONLY the query string, nothing else."""

        query_resp = await get_llm().ainvoke([HumanMessage(content=query_prompt)])
        final_query = query_resp.content.strip().strip('"').strip("'")
        if not final_query:
            final_query = f"Harley Davidson {current_plan_item}"

        print(f"[search_node] Searching for: {final_query}")

        data = await search_products(final_query)
        products = data.get("products", [])[:6]

        if not products:
            return {
                "messages": [AIMessage(content=f"I couldn't find great matches for '{current_plan_item}' right now. Could you describe what you're looking for in more detail?")]
            }

        # Write a short intro
        intro_prompt = f"""Write a SHORT 1-2 sentence intro presenting {len(products)} {current_plan_item} recommendation(s).
Be enthusiastic. Tell the rider to pick one or share more preferences. Stay in persona."""

        intro_resp = await get_llm().ainvoke([
            SystemMessage(content=SYSTEM_PERSONA),
            HumanMessage(content=intro_prompt)
        ])

        return {
            "messages": [AIMessage(content=intro_resp.content)],
            "last_products": products,  # store products in state for the response
        }

    except Exception as e:
        print(f"[search_node] error: {e}")
        return {"messages": [AIMessage(content="Let me search that for you — could you tell me a bit more about what you're looking for?")]}


# ─── Finalizer ────────────────────────────────────────────────────────────────

async def finalizer_node(state: AgentState) -> dict:
    try:
        last_msg = state["messages"][-1].content
        product_code = state.get("selected_product_code")
        session_id = state.get("session_id")
        collected = dict(state.get("collected_info") or {})
        missing = list(state.get("missing_info") or ["size", "delivery_option", "confirmation"])
        purchase_plan = list(state.get("purchase_plan") or [])
        current_plan_item = state.get("current_plan_item")

        if not product_code:
            return {
                "messages": [AIMessage(content="Which product would you like? Please hit **Select This** on one of the recommendations above.")],
                "intent": "searching"
            }

        details = await get_product_details(product_code)
        base_product = details.get("baseProduct", {})
        variants = details.get("productsAndPrice", []) or []
        product_name = base_product.get("name", product_code)

        available_sizes = sorted(list({
            v.get("size", "") for v in variants
            if v.get("size") and (v.get("availableQuantity") or 0) > 0
        }))
        has_sizes = len(available_sizes) > 0

        first_variant = variants[0] if variants else {}
        shipping_types = (
            first_variant.get("availableActions", {}).get("shippingMethodTypes")
            or base_product.get("availableActions", {}).get("shippingMethodTypes")
            or []
        )
        shipping_labels = []
        for m in shipping_types:
            if m == "SHIP_TO_DEALER":
                shipping_labels.append("Ship to dealer")
            elif m == "SHIP_TO_HOME":
                shipping_labels.append("Ship to home")
            elif m == "BOPIS":
                shipping_labels.append("Pick up at dealer")
            else:
                shipping_labels.append(m)
        if not shipping_labels:
            shipping_labels = ["Ship to home", "Ship to dealer"]

        # ── Step 1: collect size ─────────────────────────────────────────────
        if has_sizes and "size" not in collected:
            size_prompt = f"""From the user's message, extract a size for a Harley-Davidson {current_plan_item or 'product'}.
Available sizes: {', '.join(available_sizes)}
User message: "{last_msg}"
If a size matches (case-insensitive, e.g. "medium" matches "M", "large" matches "L"), return that exact available size string.
If no size is mentioned, return empty string.
Respond with ONLY the size string or empty string."""
            size_resp = await get_llm().ainvoke([HumanMessage(content=size_prompt)])
            detected = size_resp.content.strip().strip('"').strip("'")
            matched = next((s for s in available_sizes if s.lower() == detected.lower()), None)

            if matched:
                collected["size"] = matched
                return {
                    "messages": [AIMessage(content=(
                        f"Great choice! **{product_name}** in **{matched}** — solid pick! 🏍️\n\n"
                        f"How would you like it delivered?\n"
                        + "\n".join(f"• {s}" for s in shipping_labels)
                    ))],
                    "collected_info": collected,
                    "missing_info": ["delivery_option", "confirmation"],
                }
            else:
                return {
                    "messages": [AIMessage(content=(
                        f"Found the **{product_name}**! What size do you need?\n"
                        f"Available: {', '.join(available_sizes)}"
                    ))],
                    "missing_info": list(missing),
                }

        # ── Step 2: collect delivery option ──────────────────────────────────
        if "delivery_option" not in collected:
            delivery_prompt = f"""The user is choosing a delivery method.
Available options: {', '.join(shipping_labels)}
User message: "{last_msg}"
If the user's message matches one of the options (fuzzy), return the exact label.
Respond with ONLY the matched label or empty string."""
            delivery_resp = await get_llm().ainvoke([HumanMessage(content=delivery_prompt)])
            detected_d = delivery_resp.content.strip().strip('"').strip("'")
            matched_d = next(
                (s for s in shipping_labels if s.lower() in detected_d.lower() or detected_d.lower() in s.lower()),
                None
            )
            if matched_d:
                collected["delivery_option"] = matched_d
                size_str = f" in size **{collected['size']}**" if collected.get("size") else ""
                return {
                    "messages": [AIMessage(content=(
                        f"Perfect! Here's your order summary:\n\n"
                        f"📦 **{product_name}**{size_str}\n"
                        f"🚚 **Delivery:** {matched_d}\n\n"
                        f"Shall I add this to your cart? Say **\"Yes, add it!\"** to confirm."
                    ))],
                    "collected_info": collected,
                    "missing_info": ["confirmation"],
                }
            else:
                return {
                    "messages": [AIMessage(content=(
                        f"How would you like your **{product_name}** delivered?\n"
                        + "\n".join(f"• {s}" for s in shipping_labels)
                    ))],
                    "missing_info": list(missing),
                }

        # ── Step 3: confirmation ─────────────────────────────────────────────
        if "confirmation" in missing:
            confirm_prompt = f"""Did the user confirm adding a product to their cart?
User said: "{last_msg}"
Respond with ONLY "YES" or "NO"."""
            confirm_resp = await get_llm().ainvoke([HumanMessage(content=confirm_prompt)])
            confirmed = "yes" in confirm_resp.content.lower()

            if confirmed:
                if session_id:
                    if session_id not in carts:
                        carts[session_id] = []
                    size_to_use = collected.get("size", "N/A")
                    variant = next((v for v in variants if v.get("size") == size_to_use), first_variant)
                    img = variant.get("thumbnailUrl", "") or ""
                    if img.startswith("//"):
                        img = f"https:{img}"
                    elif img.startswith("/"):
                        img = f"https://www.harley-davidson.com{img}"

                    carts[session_id].append(CartItem(
                        id=str(uuid.uuid4()),
                        product_code=product_code,
                        name=product_name,
                        size=collected.get("size", "N/A"),
                        delivery_option=collected.get("delivery_option", "Ship to home"),
                        price_formatted=base_product.get("priceFormatted", ""),
                        image_url=img or None
                    ))

                remaining = purchase_plan[1:] if purchase_plan else []
                next_item = remaining[0] if remaining else None

                if next_item:
                    msg = f"✅ **{product_name}** added to your cart!\n\nNow let's find you a great **{next_item}**. Any preferences?"
                else:
                    msg = f"✅ **{product_name}** is in your cart — you're all set! 🏍️\n\nAnything else I can help you find?"

                return {
                    "messages": [AIMessage(content=msg, additional_kwargs={"cart_updated": True})],
                    "purchase_plan": remaining,
                    "current_plan_item": next_item,
                    "selected_product_code": None,
                    "missing_info": [],
                    "collected_info": {},
                    "intent": "searching" if next_item else "general",
                }
            else:
                return {
                    "messages": [AIMessage(content="No problem! Let me know if you'd like different options or want to change size/delivery.")],
                    "selected_product_code": None,
                    "missing_info": [],
                    "collected_info": {},
                    "intent": "searching",
                }

        return {"messages": [AIMessage(content="Let me know how I can help!")]}

    except Exception as e:
        print(f"[finalizer_node] error: {e}")
        import traceback
        traceback.print_exc()
        return {"messages": [AIMessage(content="I had a hiccup fetching product details. Could you try selecting the product again?")]}


# ─── Skip Item ────────────────────────────────────────────────────────────────

async def skip_item_node(state: AgentState) -> dict:
    try:
        purchase_plan = list(state.get("purchase_plan") or [])
        current_item = state.get("current_plan_item")

        remaining = purchase_plan[1:] if purchase_plan else []
        next_item = remaining[0] if remaining else None

        if next_item:
            msg = f"No problem, skipping **{current_item}**! Let's move on to **{next_item}**. Any style or preference?"
        else:
            msg = f"Got it, skipping **{current_item}**! We've covered your full list. Anything else I can help with?"

        return {
            "messages": [AIMessage(content=msg)],
            "purchase_plan": remaining,
            "current_plan_item": next_item,
            "selected_product_code": None,
            "intent": "searching" if next_item else "general",
            "collected_info": {},
            "missing_info": [],
        }
    except Exception as e:
        print(f"[skip_item_node] error: {e}")
        return {"messages": [AIMessage(content="What would you like to look for next?")]}


# ─── General Chat ─────────────────────────────────────────────────────────────

async def general_node(state: AgentState) -> dict:
    try:
        llm = get_llm()
        messages_with_system = [SystemMessage(content=SYSTEM_PERSONA)] + list(state["messages"])
        resp = await llm.ainvoke(messages_with_system)
        return {"messages": [resp]}
    except Exception as e:
        print(f"[general_node] error: {e}")
        return {"messages": [AIMessage(content="Hey there! I'm Dakota, your H-D gear expert. What can I help you find today?")]}
