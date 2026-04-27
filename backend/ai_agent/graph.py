from langgraph.graph import StateGraph, END
from .state import AgentState
from .nodes import router_node, planner_node, search_node, finalizer_node, general_node, skip_item_node
from langgraph.checkpoint.memory import MemorySaver

def route_next(state: AgentState) -> str:
    intent = state.get("intent", "general")
    if intent == "planning":
        return "planner"
    elif intent == "searching":
        return "search"
    elif intent == "finalizing":
        return "finalizer"
    elif intent == "skip_item":
        return "skip_item"
    else:
        return "general"

workflow = StateGraph(AgentState)

# Add nodes
workflow.add_node("router", router_node)
workflow.add_node("planner", planner_node)
workflow.add_node("search", search_node)
workflow.add_node("finalizer", finalizer_node)
workflow.add_node("skip_item", skip_item_node)
workflow.add_node("general", general_node)

# Entry point
workflow.set_entry_point("router")

# Conditional routing from router
workflow.add_conditional_edges(
    "router",
    route_next,
    {
        "planner": "planner",
        "search": "search",
        "finalizer": "finalizer",
        "skip_item": "skip_item",
        "general": "general"
    }
)

# All nodes lead to END
workflow.add_edge("planner", END)
workflow.add_edge("search", END)
workflow.add_edge("finalizer", END)
workflow.add_edge("skip_item", END)
workflow.add_edge("general", END)

# Compile with in-memory persistence (thread_id = session_id)
memory = MemorySaver()
app = workflow.compile(checkpointer=memory)
