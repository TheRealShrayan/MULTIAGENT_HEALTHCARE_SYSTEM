from typing import List
from langchain_core.messages import BaseMessage, SystemMessage, HumanMessage, AIMessage, ToolMessage

def estimate_message_tokens(message: BaseMessage) -> int:
    """
    Roughly estimate token count based on character length (approx 4 chars per token).
    """
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return max(1, len(content) // 4)
    return 10


import re

def sanitize_chat_messages(messages: List[BaseMessage]) -> List[BaseMessage]:
    """
    Sanitize chat history to ensure Groq/OpenAI APIs receive valid tool_call pairs.
    Strips raw string '<function=...>' tags from AIMessage content to prevent pattern copying.
    """
    valid_msgs = []
    tool_call_ids = set()

    for msg in messages:
        if isinstance(msg, AIMessage):
            # Clean raw string tool tags like <function=...> from content
            if isinstance(msg.content, str) and "<function=" in msg.content:
                clean_content = re.sub(r'<function=.*?>.*?</function>', '', msg.content, flags=re.DOTALL)
                clean_content = re.sub(r'<function=.*?>', '', clean_content, flags=re.DOTALL).strip()
                msg = AIMessage(content=clean_content, tool_calls=getattr(msg, "tool_calls", []))

            if hasattr(msg, "tool_calls") and msg.tool_calls:
                for tc in msg.tool_calls:
                    if isinstance(tc, dict) and "id" in tc:
                        tool_call_ids.add(tc["id"])
            valid_msgs.append(msg)
        elif isinstance(msg, ToolMessage):
            tool_call_id = getattr(msg, "tool_call_id", None)
            if tool_call_id in tool_call_ids or not tool_call_id:
                valid_msgs.append(msg)
        else:
            valid_msgs.append(msg)

    return valid_msgs


def trim_conversation_messages(
    messages: List[BaseMessage],
    max_tokens: int = 2500,
    max_messages: int = 10,
) -> List[BaseMessage]:
    """
    Trim conversation history to prevent LLM context window/token limit overflow.
    """
    if not messages:
        return []

    system_msgs = [msg for msg in messages if isinstance(msg, SystemMessage)]
    chat_msgs = [msg for msg in messages if not isinstance(msg, SystemMessage)]

    if not chat_msgs:
        return system_msgs

    trimmed = chat_msgs[-max_messages:]
    trimmed = sanitize_chat_messages(trimmed)

    total_tokens = sum(estimate_message_tokens(m) for m in system_msgs) + sum(
        estimate_message_tokens(m) for m in trimmed
    )

    while len(trimmed) > 1 and total_tokens > max_tokens:
        popped = trimmed.pop(0)
        total_tokens -= estimate_message_tokens(popped)

    return system_msgs + sanitize_chat_messages(trimmed)
