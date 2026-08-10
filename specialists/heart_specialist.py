import os
from knowledges.heart_knowledge import get_heart_retriever
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage

def create_heart_specialist_node(llm):
    retriever = get_heart_retriever()
    
    async def worker_node(state):
        # 1. Get the latest user input
        user_query = state["messages"][-1].content
        
        # 2. Retrieve context from FAISS with source citations
        docs = await retriever.ainvoke(user_query)
        formatted_chunks = []
        for d in docs:
            src = os.path.basename(d.metadata.get("source", d.metadata.get("source_filename", "AHA Cardiac Guidelines")))
            page = d.metadata.get("page")
            page_info = f", Page {page + 1}" if page is not None else ""
            formatted_chunks.append(f"{d.page_content}\n--- [Source: {src}{page_info}]")
        context = "\n\n".join(formatted_chunks)
        
        # 3. Create a strict prompt
        # We include the context and the message history separately
        prompt = ChatPromptTemplate.from_messages([
            ("system", (
                "You are a Clinical Cardiac Triage Assistant. \n"
                "Use these AHA guidelines to inform your advice: \n{context}\n\n"
                "INSTRUCTIONS:\n"
                "1. If symptoms are high-risk (e.g., chest pain, difficulty breathing), "
                "you MUST recommend calling emergency services immediately.\n"
                "2. Keep responses professional, empathetic, and under 3 sentences.\n"
                "3. Do not repeat previous advice already given in the conversation history.\n"
                "4. Be direct and concise."
            )),
            MessagesPlaceholder(variable_name="messages")
        ])
        
        # 4. Invoke the chain
        # We pass 'context' to the system prompt and 'messages' to the placeholder
        chain = prompt | llm
        
        response = await chain.ainvoke({
            "messages": state["messages"],
            "context": context
        })
        
        # 5. Return only the new message
        return {"messages": [AIMessage(content=response.content)]}
    
    return worker_node