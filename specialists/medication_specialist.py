import os
from knowledges.medication_knowledge import get_medication_retriever
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.messages import AIMessage

def create_medication_specialist_node(llm):

    retriever = get_medication_retriever()

    async def worker_node(state):

        user_query = state["messages"][-1].content

        docs = await retriever.ainvoke(user_query)

        formatted_chunks = []
        for d in docs:
            src = os.path.basename(d.metadata.get("source", d.metadata.get("source_filename", "WHO Medication Guidelines")))
            page = d.metadata.get("page")
            page_info = f", Page {page + 1}" if page is not None else ""
            formatted_chunks.append(f"{d.page_content}\n--- [Source: {src}{page_info}]")
        context = "\n\n".join(formatted_chunks)

        prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                (
                    "You are a Medication Information Assistant.\n\n"
                    "Use the medication knowledge below:\n"
                    "{context}\n\n"
                    "INSTRUCTIONS:\n"
                    "1. Explain medication information clearly.\n"
                    "2. Mention possible side effects when relevant.\n"
                    "3. Mention potential drug interactions when relevant.\n"
                    "4. Do not provide definitive diagnoses.\n"
                    "5. Keep responses under 4 sentences.\n"
                    "6. If the situation sounds urgent, advise contacting a healthcare professional immediately."
                )
            ),
            MessagesPlaceholder(
                variable_name="messages"
            )
        ])

        chain = prompt | llm

        response = await chain.ainvoke({
            "messages": state["messages"],
            "context": context
        })

        return {
            "messages": [
                AIMessage(
                    content=response.content
                )
            ]
        }

    return worker_node