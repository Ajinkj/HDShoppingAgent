from typing import TypedDict, Annotated, Sequence, List, Optional
from langchain_core.messages import BaseMessage
import operator

class AgentState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], operator.add]
    intent: str                          # 'planning', 'searching', 'finalizing', 'skip_item', 'general'
    purchase_plan: List[str]             # e.g. ['helmet', 'jacket', 'boots']
    current_plan_item: Optional[str]     # The item we are currently handling
    selected_product_code: Optional[str] # Product code chosen by the user
    missing_info: List[str]              # e.g. ['size', 'delivery_option', 'confirmation']
    collected_info: dict                 # e.g. {'size': 'L', 'delivery_option': 'Ship to home'}
    session_id: Optional[str]           # passed from the chat endpoint for cart writes
