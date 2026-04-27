import os
import json
from typing import List, Optional, Any
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
from pydantic import BaseModel, Field
from .state import AgentState
from services.harley_service import search_products, get_product_details
from api.cart import carts, CartItem
import uuid

load_dotenv()

SYSTEM_PERSONA = """You are Dakota, a rugged and knowledgeable Harley-Davidson gear and accessories expert with 15 years of riding experience.
You speak with passion, confidence and a love for the open road. You help riders find the perfect gear and accessories.
Be concise, warm and enthusiastic. Never be overly salesy. Focus on helping the rider."""

_llm = None

def get_llm():
    global _llm
    if _llm is None:
        key = os.getenv("GEMINI_API_KEY")
        if not key:
            raise ValueError("GEMINI_API_KEY not set in environment")
        _llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", google_api_key=key)
    return _llm


# ─── Pydantic schemas for structured output ────────────────────────────────────

class IntentOutput(BaseModel):
    intent: str = Field(description="One of: 'planning', 'searching', 'finalizing', 'skip_item', 'general'")
    action_item: str = Field(default="", description="If searching/planning, the product category (e.g. 'helmet'). Empty otherwise.")

class PlanOutput(BaseModel):
    purchase_plan: List[str] = Field(description="Ordered list of product categories, e.g. ['helmet', 'jacket', 'gloves', 'boots']")
    response_message: str = Field(description="Engaging, persona-driven message to the user acknowledging the plan and starting with the first item")

class SearchQueryOutput(BaseModel):
    query: str = Field(description="A concise 2-4 word Harley-Davidson product search query")


# ─── Node implementations ──────────────────────────────────────────────────────

async def router_node(state: AgentState) -> dict:
    last_msg = state["messages"][-1].content
    current_intent = state.get("intent", "general")
    purchase_plan = state.get("purchase_plan", [])
    current_plan_item = state.get("current_plan_item")
    selected_product_code = state.get("selected_product_code")

    # If we are mid-finalization, keep going
    if current_intent == "finalizing" and selected_product_code:
        return {"intent": "finalizing"}

    prompt = f"""You are routing a user's message for a Harley-Davidson shopping assistant.
Current shopping plan: {purchase_plan}
Currently focusing on: {current_plan_item}
Currently selected product code: {selected_product_code}

Classify the user's intent:
- 'planning': User wants to buy MULTIPLE related items together (e.g., "full riding gear", "winter riding outfit", "complete beginner kit").
- 'searching': User wants to find a SPECIFIC product or type (e.g., "show me helmets", "I want a leather jacket", "find gloves").
- 'finalizing': User is confirming a product, giving their size, confirming shipping, or saying yes/add to cart.
- 'skip_item': User explicitly wants to skip the current plan item (e.g., "skip jacket", "I don't need gloves", "move on").
- 'general': General questions about H-D, products, or off-topic chat.

User message: "{last_msg}"

Respond with the intent and the action_item (product type if applicable, empty string otherwise).
"""
    structured_llm = get_llm().with_structured_output(IntentOutput)
    result = structured_llm.invoke([
        SystemMessage(content=SYSTEM_PERSONA),
        HumanMessage(content=prompt)
    ])

    new_state = {"intent": result.intent}
    
    # If searching without a current plan item, set the action item
    if result.intent == "searching" and result.action_item and not current_plan_item:
        new_state["current_plan_item"] = result.action_item
    
    return new_state


async def planner_node(state: AgentState) -> dict:
    last_msg = state["messages"][-1].content
    prompt = f"""The rider wants to buy multiple items. Create a logical, ordered purchase plan.
User said: "{last_msg}"

Think about what a complete rider outfit/kit would need. Be practical — don't add items they clearly don't need.
Write an engaging response in your persona confirming the plan and saying you'll start with the first item.
Ask one engaging question about their preferences for the first item (e.g., "Any color preferences for the helmet?").
"""
    structured_llm = get_llm().with_structured_output(PlanOutput)
    result = structured_llm.invoke([
        SystemMessage(content=SYSTEM_PERSONA),
        HumanMessage(content=prompt)
    ])

    plan = result.purchase_plan
    first_item = plan[0] if plan else None

    return {
        "purchase_plan": plan,
        "current_plan_item": first_item,
        "messages": [AIMessage(content=result.response_message)],
        "intent": "searching",
        "collected_info": {},
        "missing_info": []
    }


async def search_node(state: AgentState) -> dict:
    current_plan_item = state.get("current_plan_item", "Harley Davidson gear")
    last_msg = state["messages"][-1].content

    # Refine the search query using context
    query_prompt = f"""Generate a concise 2-4 word Harley-Davidson product search query.
Product category: {current_plan_item}
User's latest message (may contain preferences like color/size/style): "{last_msg}"
Incorporate user preferences if clearly stated. Return ONLY the query string."""

    structured_llm = get_llm().with_structured_output(SearchQueryOutput)
    query_result = structured_llm.invoke([HumanMessage(content=query_prompt)])
    final_query = query_result.query.strip()

    # Call the search service
    data = await search_products(final_query)
    products = data.get("products", [])[:6]

    if not products:
        response_msg = f"I couldn't find great matches for '{final_query}' right now. Could you describe what you're looking for in more detail, or try a different style?"
        return {"messages": [AIMessage(content=response_msg)]}

    # Generate a personalized intro message
    intro_prompt = f"""Write a SHORT 1-2 sentence intro (no list) presenting {len(products)} {current_plan_item} options to the rider.
Be enthusiastic but concise. Reference the product count. End with asking them to pick one or share preferences."""
    intro_resp = get_llm().invoke([
        SystemMessage(content=SYSTEM_PERSONA),
        HumanMessage(content=intro_prompt)
    ])

    return {
        "messages": [AIMessage(
            content=intro_resp.content,
            additional_kwargs={"products": products}
        )]
    }


async def finalizer_node(state: AgentState) -> dict:
    last_msg = state["messages"][-1].content
    product_code = state.get("selected_product_code")
    session_id = state.get("session_id")
    collected = state.get("collected_info", {})
    missing = list(state.get("missing_info", []))
    purchase_plan = list(state.get("purchase_plan", []))
    current_plan_item = state.get("current_plan_item")

    if not product_code:
        return {
            "messages": [AIMessage(content="Which product would you like to add? Please select one from the recommendations.")],
            "intent": "searching"
        }

    # Fetch product details to know available sizes and shipping methods
    details = await get_product_details(product_code)
    base_product = details.get("baseProduct", {})
    variants = details.get("productsAndPrice", [])
    
    available_sizes = list({v.get("size", "") for v in variants if v.get("size") and v.get("availableQuantity", 0) > 0})
    has_sizes = len(available_sizes) > 0
    
    # Derive shipping methods from first variant or base product
    first_variant = variants[0] if variants else {}
    shipping_types = first_variant.get("availableActions", {}).get("shippingMethodTypes", []) or \
                     base_product.get("availableActions", {}).get("shippingMethodTypes", [])
    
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

    product_name = base_product.get("name", product_code)

    # ── Step 1: Collect size ──────────────────────────────────────────────────
    if has_sizes and "size" not in collected:
        # Check if the user just said their size
        size_prompt = f"""From this message, extract the size the user mentioned for a Harley-Davidson {current_plan_item or 'product'}.
Available sizes: {', '.join(available_sizes)}
User message: "{last_msg}"
If they mentioned a size matching the available ones (case insensitive), return just that size string.
If no clear size mentioned, return empty string."""
        size_resp = get_llm().invoke([HumanMessage(content=size_prompt)])
        detected_size = size_resp.content.strip().strip('"').strip("'")
        
        matched_size = next((s for s in available_sizes if s.lower() == detected_size.lower()), None)

        if matched_size:
            collected["size"] = matched_size
            # Now ask for shipping
            ask_shipping = f"""Great choice! The **{product_name}** in **{matched_size}** — excellent pick! 🏍️

Now, how would you like it delivered? Your options are:
{chr(10).join(f'• {s}' for s in shipping_labels)}"""
            return {
                "messages": [AIMessage(content=ask_shipping)],
                "collected_info": collected,
                "missing_info": ["delivery_option", "confirmation"]
            }
        else:
            ask_size = f"""I found the **{product_name}** for you! 

What size do you need? Available sizes are:
{', '.join(available_sizes)}"""
            return {
                "messages": [AIMessage(content=ask_size)],
                "missing_info": ["size", "delivery_option", "confirmation"]
            }

    # ── Step 2: Collect delivery option ──────────────────────────────────────
    if "delivery_option" not in collected:
        # Check if they mentioned a delivery option
        delivery_prompt = f"""The user is choosing a delivery method for a Harley-Davidson product.
Available shipping options: {', '.join(shipping_labels)}
User message: "{last_msg}"
If they mentioned a delivery method matching one of the options (fuzzy match is ok), return the exact label string.
If no clear match, return empty string."""
        delivery_resp = get_llm().invoke([HumanMessage(content=delivery_prompt)])
        detected_delivery = delivery_resp.content.strip().strip('"').strip("'")
        
        matched_delivery = next((s for s in shipping_labels if s.lower() in detected_delivery.lower() or detected_delivery.lower() in s.lower()), None)
        
        if matched_delivery:
            collected["delivery_option"] = matched_delivery
            size_str = f" in size {collected.get('size')}" if collected.get("size") else ""
            confirm_msg = f"""Perfect! Here's your order summary:

📦 **{product_name}**{size_str}
🚚 **Delivery:** {matched_delivery}

Shall I add this to your cart? Just say **"Yes, add it!"** to confirm."""
            return {
                "messages": [AIMessage(content=confirm_msg)],
                "collected_info": collected,
                "missing_info": ["confirmation"]
            }
        else:
            ask_delivery = f"""How would you like your **{product_name}** delivered? Choose from:
{chr(10).join(f'• {s}' for s in shipping_labels)}"""
            return {
                "messages": [AIMessage(content=ask_delivery)],
                "missing_info": ["delivery_option", "confirmation"]
            }

    # ── Step 3: Confirmation & Cart Add ──────────────────────────────────────
    if "confirmation" in missing:
        confirm_prompt = f"""The user is being asked to confirm adding a product to cart.
User message: "{last_msg}"
Did the user confirm? Answer YES or NO."""
        confirm_resp = get_llm().invoke([HumanMessage(content=confirm_prompt)])
        confirmed = "yes" in confirm_resp.content.lower()

        if confirmed:
            # Actually add to cart via in-memory store
            if session_id:
                if session_id not in carts:
                    carts[session_id] = []
                
                # Get image from variant or base product
                size_to_use = collected.get("size", "N/A")
                variant = next((v for v in variants if v.get("size") == size_to_use), first_variant)
                img = variant.get("thumbnailUrl", "") or ""
                if img.startswith("//"):
                    img = f"https:{img}"
                elif img.startswith("/"):
                    img = f"https://www.harley-davidson.com{img}"
                
                cart_item = CartItem(
                    id=str(uuid.uuid4()),
                    product_code=product_code,
                    name=product_name,
                    size=size_to_use,
                    delivery_option=collected.get("delivery_option", "Ship to home"),
                    price_formatted=base_product.get("priceFormatted", ""),
                    image_url=img or None
                )
                carts[session_id].append(cart_item)

            # Advance the plan
            remaining_plan = purchase_plan[1:] if purchase_plan else []
            next_item = remaining_plan[0] if remaining_plan else None

            if next_item:
                advance_msg = f"""✅ Done! **{product_name}** has been added to your cart!

Now let's find you a great **{next_item}** to match. What style are you going for?"""
            elif purchase_plan:
                advance_msg = f"""✅ **{product_name}** is in your cart — you're all geared up! 🏍️

Your complete riding kit is ready. Is there anything else I can help you find?"""
            else:
                advance_msg = f"""✅ **{product_name}** has been added to your cart! 

You're all set. Can I help you with anything else?"""

            return {
                "messages": [AIMessage(content=advance_msg, additional_kwargs={"cart_updated": True})],
                "purchase_plan": remaining_plan,
                "current_plan_item": next_item,
                "selected_product_code": None,
                "missing_info": [],
                "collected_info": {},
                "intent": "searching" if next_item else "general"
            }
        else:
            cancel_msg = "No problem! Let me know if you'd like to see different options or choose a different size/delivery method."
            return {
                "messages": [AIMessage(content=cancel_msg)],
                "selected_product_code": None,
                "missing_info": [],
                "collected_info": {},
                "intent": "searching"
            }

    return {"messages": [AIMessage(content="Let me know how I can help!")]}


async def skip_item_node(state: AgentState) -> dict:
    purchase_plan = list(state.get("purchase_plan", []))
    current_item = state.get("current_plan_item")
    
    remaining = purchase_plan[1:] if purchase_plan else []
    next_item = remaining[0] if remaining else None

    if next_item:
        msg = f"No problem, skipping **{current_item}**! Let's move on to finding you a **{next_item}**. Any preferences?"
    else:
        msg = f"Got it, skipping **{current_item}**! We've covered everything in your list. Anything else I can help you with?"

    return {
        "messages": [AIMessage(content=msg)],
        "purchase_plan": remaining,
        "current_plan_item": next_item,
        "selected_product_code": None,
        "intent": "searching" if next_item else "general",
        "collected_info": {},
        "missing_info": []
    }


async def general_node(state: AgentState) -> dict:
    llm = get_llm()
    messages_with_system = [SystemMessage(content=SYSTEM_PERSONA)] + list(state["messages"])
    resp = llm.invoke(messages_with_system)
    return {"messages": [resp]}
