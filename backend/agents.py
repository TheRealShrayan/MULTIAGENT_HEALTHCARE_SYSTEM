from langchain_core.messages import SystemMessage, HumanMessage, AIMessage
from langgraph.prebuilt import ToolNode
import time
import json

from backend.prompts import (
    SUPERVISOR_PROMPT,
    HEART_PROMPT,
    MEDICATION_PROMPT,
    GENERAL_PROMPT,
    EMERGENCY_PROMPT,
)

from backend.tools import (
    heart_tools,
    medication_tools,
    general_tools,
    emergency_tools,
)

from backend.token_manager import trim_conversation_messages
from backend.memory import Database








def _get_patient_context_header(session_id: str) -> str:
    """
    Construct a concise structured Patient Context Header from PostgreSQL state.
    """
    if not session_id:
        return "[PATIENT PROFILE CONTEXT]\n- Name: Unknown\n- Age: Unknown\n- Gender: Unknown\n- Chief Complaint: Unknown\n- Symptoms: None\n"

    try:
        db = Database()
        user_info = db.get_user_by_session(session_id) or {}
        raw_state = db.get_patient_state(session_id) or {}
        ecg_analysis = db.get_latest_ecg_analysis(session_id)  # ← NEW: fetch latest ECG result
        db.close()

        name = user_info.get("name", "Unknown")
        age = user_info.get("age", "Unknown")
        gender = user_info.get("gender", "Unknown")

        if isinstance(raw_state, str):
            try:
                state_dict = json.loads(raw_state)
            except Exception:
                state_dict = {}
        else:
            state_dict = raw_state or {}

        complaint = state_dict.get("chief_complaint") or "Not recorded yet"
        symptoms = ", ".join(state_dict.get("symptoms", [])) or "None recorded yet"
        meds = ", ".join(state_dict.get("current_medications", [])) or "None recorded yet"

        # ← NEW: format ECG line only when an analysis exists for this session
        if ecg_analysis:
            confidence_pct = round(ecg_analysis.get("model_score", 0) * 100, 1)
            ecg_line = (
                f"- Latest ECG Analysis: {ecg_analysis['predicted_class']} "
                f"(confidence {confidence_pct}%, "
                f"model: {ecg_analysis.get('model_version', 'unknown')}, "
                f"recorded: {ecg_analysis.get('created_at', 'unknown')})\n"
            )
        else:
            ecg_line = "- Latest ECG Analysis: None on file\n"

        return (
            f"[PATIENT PROFILE CONTEXT]\n"
            f"- Name: {name}\n"
            f"- Age: {age}\n"
            f"- Gender: {gender}\n"
            f"- Chief Complaint: {complaint}\n"
            f"- Recorded Symptoms: {symptoms}\n"
            f"- Known Medications: {meds}\n"
            f"{ecg_line}"                          # ← NEW line appended
        )
    except Exception as e:
        return f"[PATIENT PROFILE CONTEXT]\n- Profile Info: Unavailable ({e})\n"


# ---------------------------------------------------------
# Supervisor
# ---------------------------------------------------------
def create_supervisor(llm):

    model = llm

    def supervisor(state):
        start = time.time()

        session_id = state.get("session_id")
        

        patient_header = _get_patient_context_header(session_id)
        # Trim conversation history to pass only necessary context to LLM
        trimmed_history = trim_conversation_messages(state.get("messages", []), max_tokens=2500, max_messages=10)

        messages = [
            SystemMessage(content=f"{SUPERVISOR_PROMPT}\n\n{patient_header}")
        ] + trimmed_history

        response = model.invoke(messages)
        print(f"Supervisor took: {time.time() - start:.2f} seconds")

        route = response.content.strip().lower()

        if route not in [
            "heart",
            "medication",
            "general",
            "emergency",
            "ecg_scan",
            "end",
        ]:
            route = "general"

        return {
            "route": route
        }

    return supervisor


import re

def _clean_response_message(response: AIMessage) -> AIMessage:
    """
    Clean raw string <function=...> tags from AIMessage content if model outputs mixed text + function tags.
    """
    if not isinstance(response, AIMessage):
        return response

    content = getattr(response, "content", "")
    if isinstance(content, str) and "<function=" in content:
        clean_content = re.sub(r'<function=.*?>.*?</function>', '', content, flags=re.DOTALL)
        clean_content = re.sub(r'<function=.*?>', '', clean_content, flags=re.DOTALL).strip()
        return AIMessage(content=clean_content, tool_calls=getattr(response, "tool_calls", []))

    return response


# ---------------------------------------------------------
# Heart Agent
# ---------------------------------------------------------
def create_heart_agent(llm):
    model = llm.bind_tools(heart_tools, tool_choice="auto")

    def heart_agent(state):
        start = time.time()
        session_id = state.get("session_id")
        

        patient_header = _get_patient_context_header(session_id)
        trimmed_history = trim_conversation_messages(state.get("messages", []), max_tokens=2500, max_messages=10)

        messages = [
            SystemMessage(content=f"{HEART_PROMPT}\n\n{patient_header}")
        ] + trimmed_history

        response = model.invoke(messages)
        response = _clean_response_message(response)
        print(f"Heart Agent took: {time.time() - start:.2f} seconds")

       

        return {
            "messages": [response]
        }

    return heart_agent


# ---------------------------------------------------------
# Medication Agent
# ---------------------------------------------------------
def create_medication_agent(llm):
    model = llm.bind_tools(medication_tools, tool_choice="auto")

    def medication_agent(state):
        session_id = state.get("session_id")
        

        patient_header = _get_patient_context_header(session_id)
        trimmed_history = trim_conversation_messages(state.get("messages", []), max_tokens=2500, max_messages=10)

        messages = [
            SystemMessage(content=f"{MEDICATION_PROMPT}\n\n{patient_header}")
        ] + trimmed_history

        response = model.invoke(messages)
        response = _clean_response_message(response)

        

        return {
            "messages": [response]
        }

    return medication_agent


# ---------------------------------------------------------
# General Agent
# ---------------------------------------------------------
def create_general_agent(llm):
    model = llm.bind_tools(general_tools, tool_choice="auto")

    def general_agent(state):
        session_id = state.get("session_id")
        

        patient_header = _get_patient_context_header(session_id)
        trimmed_history = trim_conversation_messages(state.get("messages", []), max_tokens=2500, max_messages=10)

        messages = [
            SystemMessage(content=f"{GENERAL_PROMPT}\n\n{patient_header}")
        ] + trimmed_history

        response = model.invoke(messages)
        response = _clean_response_message(response)

        

        return {
            "messages": [response]
        }

    return general_agent


# ---------------------------------------------------------
# Emergency Agent
# ---------------------------------------------------------
def create_emergency_agent(llm):
    model = llm.bind_tools(emergency_tools, tool_choice="auto")

    def emergency_agent(state):
        session_id = state.get("session_id")
       

        patient_header = _get_patient_context_header(session_id)
        trimmed_history = trim_conversation_messages(state.get("messages", []), max_tokens=2500, max_messages=10)

        messages = [
            SystemMessage(content=f"{EMERGENCY_PROMPT}\n\n{patient_header}")
        ] + trimmed_history

        response = model.invoke(messages)
        response = _clean_response_message(response)

        

        return {
            "messages": [response]
        }

    return emergency_agent


# ---------------------------------------------------------
# Tool Nodes
# ---------------------------------------------------------

heart_tool_node = ToolNode(heart_tools)

medication_tool_node = ToolNode(medication_tools)

general_tool_node = ToolNode(general_tools)

emergency_tool_node = ToolNode(emergency_tools)