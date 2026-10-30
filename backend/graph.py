import operator
from typing import Annotated, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver

from backend.agents import (
    create_supervisor,
    create_heart_agent,
    create_medication_agent,
    create_general_agent,
    create_emergency_agent,
    heart_tool_node,
    medication_tool_node,
    general_tool_node,
    emergency_tool_node,
)


# ==========================================================
# State
# ==========================================================

from typing import NotRequired

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], operator.add]
    session_id: str

    route: NotRequired[str]
    action: NotRequired[str]
    completed_agents: NotRequired[list[str]]

    patient_name: NotRequired[str]
    age: NotRequired[int]
    gender: NotRequired[str]

    symptoms: NotRequired[list[str]]
    medications: NotRequired[list[str]]
    allergies: NotRequired[list[str]]

    diagnosis: NotRequired[str]



# ==========================================================
# Routers
# ==========================================================

def supervisor_router(state: AgentState):
    route = state.get("route")

    if route is None or route in ["end", "__end__"]:
        return END

    return route


def heart_router(state: AgentState):
    last_message = state["messages"][-1]

    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "heart_tools"

    return END


def medication_router(state: AgentState):
    last_message = state["messages"][-1]

    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "medication_tools"

    return END


def general_router(state: AgentState):
    last_message = state["messages"][-1]

    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "general_tools"

    return END


def emergency_router(state: AgentState):
    last_message = state["messages"][-1]

    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "emergency_tools"

    return END


# ==========================================================
# Workflow
# ==========================================================

def create_workflow(llm):

    workflow = StateGraph(AgentState)

    # Create Agents
    supervisor = create_supervisor(llm)

    heart = create_heart_agent(llm)

    medication = create_medication_agent(llm)

    general = create_general_agent(llm)

    emergency = create_emergency_agent(llm)

    # Add Agent Nodes

    workflow.add_node("supervisor", supervisor)

    workflow.add_node("heart", heart)

    workflow.add_node("medication", medication)

    workflow.add_node("general", general)

    workflow.add_node("emergency", emergency)

    # Tool Nodes

    workflow.add_node("heart_tools", heart_tool_node)

    workflow.add_node("medication_tools", medication_tool_node)

    workflow.add_node("general_tools", general_tool_node)

    workflow.add_node("emergency_tools", emergency_tool_node)


    workflow.add_edge(START, "supervisor")

    workflow.add_conditional_edges(
    "supervisor",
    supervisor_router,
    {
        "heart": "heart",
        "medication": "medication",
        "general": "general",
        "emergency": "emergency",
        "ecg_scan": END,
        END: END,
    },
)
    
    workflow.add_conditional_edges(
    "heart",
    heart_router,
    {
        "heart_tools": "heart_tools",
        END: END,
    },
)

    workflow.add_edge("heart_tools", "heart")



    workflow.add_conditional_edges(
    "medication",
    medication_router,
    {
        "medication_tools": "medication_tools",
        END: END,
    },
)

    workflow.add_edge("medication_tools", "medication")





    workflow.add_conditional_edges(
    "general",
    general_router,
    {
        "general_tools": "general_tools",
        END: END,
    },
)

    workflow.add_edge("general_tools", "general")



    workflow.add_conditional_edges(
    "emergency",
    emergency_router,
    {
        "emergency_tools": "emergency_tools",
        END: END,
    },
)

    workflow.add_edge("emergency_tools", "emergency")

    memory = InMemorySaver()


    return workflow.compile(checkpointer=memory)