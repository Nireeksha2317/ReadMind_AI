
from app.services.annotation_provider import annotation_provider
from app.services.llm_service import generate_answer

from app.readmind_agents.personal_knowledge.categorizer import (
    knowledge_categorizer
)

from app.readmind_agents.personal_knowledge.knowledge_graph import (
    knowledge_graph
)

from app.readmind_agents.personal_knowledge.summarizer import (
    knowledge_summarizer
)

from app.readmind_agents.personal_knowledge.memory_retriever import (
    memory_retriever
)


class PersonalKnowledgeAgent:
    """
    Central orchestrator for the Personal Knowledge Intelligence Agent.

    Supported actions:
    - categorize
    - knowledge_graph
    - summarize
    - memory
    - ask
    - overview
    """

    def process_request(
        self,
        user_id: str,
        action: str,
        book_id: str | None = None,
        question: str | None = None
    ) -> dict:

        if not user_id:
            raise ValueError("user_id is required")

        if not action:
            raise ValueError("action is required")

        action = action.strip().lower()

        # 1. Automatic topic categorization.
        if action == "categorize":

            results = knowledge_categorizer.categorize_user_annotations(
                user_id=user_id,
                book_id=book_id
            )

            return {
                "agent": "Personal Knowledge Intelligence Agent",
                "action": action,
                "result": results,
                "status": "success"
            }

        # 2. Build the user's knowledge graph.
        if action == "knowledge_graph":

            result = knowledge_graph.build_user_graph(
                user_id=user_id,
                book_id=book_id
            )

            return {
                "agent": "Personal Knowledge Intelligence Agent",
                "action": action,
                "result": result,
                "status": "success"
            }

        # 3. Generate a personal knowledge summary.
        if action == "summarize":

            result = knowledge_summarizer.generate_summary(
                user_id=user_id,
                book_id=book_id
            )

            return {
                "agent": "Personal Knowledge Intelligence Agent",
                "action": action,
                "result": result,
                "status": "success"
            }

        # 4. Identify knowledge that needs revision.
        if action == "memory":

            result = memory_retriever.analyze_user_memory(
                user_id=user_id,
                book_id=book_id
            )

            return {
                "agent": "Personal Knowledge Intelligence Agent",
                "action": action,
                "result": result,
                "status": "success"
            }

        # 5. Answer questions using the user's saved knowledge.
        if action == "ask":

            if not question or not question.strip():
                raise ValueError(
                    "A question is required for the ask action"
                )

            annotations = annotation_provider.get_annotations(
                user_id=user_id,
                book_id=book_id
            )

            if not annotations:
                return {
                    "agent": "Personal Knowledge Intelligence Agent",
                    "action": action,
                    "question": question,
                    "answer": (
                        "You haven't saved any highlights or notes yet. "
                        "Save some important concepts while reading "
                        "so I can answer using your personal knowledge."
                    ),
                    "citations": [],
                    "sufficient_context": False,
                    "status": "empty"
                }

            context_parts = []

            for annotation in annotations:

                context_parts.append(
                    f"""
Book ID: {annotation['book_id']}
Annotation type: {annotation['annotation_type']}
Page: {annotation['page_number']}
Saved content: {annotation['content']}
"""
                )

            context = "\n".join(context_parts)

            prompt = f"""
You are the Personal Knowledge Intelligence Assistant
inside ReadMind-AI.

Answer the user's question using ONLY their saved highlights
and notes provided below.

User question:
{question}

User's saved knowledge:
{context}

Instructions:
1. Base your answer only on the supplied annotations.
2. Explain relationships between relevant concepts when supported.
3. Do not invent facts or assume the user knows something
   that their annotations do not demonstrate.
4. If the saved knowledge does not contain enough information,
   clearly say so.
5. Keep the answer clear and useful.
6. Provide source references using the supplied annotation
   evidence and page numbers.
"""

            llm_result = generate_answer(
                question=prompt,
                context=context
            )

            if isinstance(llm_result, dict):

                answer = llm_result.get("answer", "")

                citations = llm_result.get("citations", [])

                sufficient_context = llm_result.get(
                    "sufficient_context",
                    False
                )

            else:
                answer = str(llm_result)
                citations = []
                sufficient_context = False

            return {
                "agent": "Personal Knowledge Intelligence Agent",
                "action": action,
                "question": question,
                "answer": answer,
                "citations": citations,
                "sufficient_context": sufficient_context,
                "status": "success"
            }

        # 6. Return an overview of all knowledge components.
        if action == "overview":

            annotations = annotation_provider.get_annotations(
                user_id=user_id,
                book_id=book_id
            )

            summary = knowledge_summarizer.generate_summary(
                user_id=user_id,
                book_id=book_id
            )

            graph = knowledge_graph.build_user_graph(
                user_id=user_id,
                book_id=book_id
            )

            memory = memory_retriever.analyze_user_memory(
                user_id=user_id,
                book_id=book_id
            )

            return {
                "agent": "Personal Knowledge Intelligence Agent",
                "action": action,
                "total_annotations": len(annotations),
                "knowledge_summary": summary,
                "knowledge_graph": graph,
                "memory_analysis": memory,
                "status": "success"
            }

        raise ValueError(
            f"Unsupported action: {action}. "
            "Supported actions: categorize, knowledge_graph, "
            "summarize, memory, ask, overview."
        )


personal_knowledge_agent = PersonalKnowledgeAgent()
