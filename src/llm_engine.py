import os
import re
import hashlib
import logging
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

try:
    from google import genai
    from google.genai import errors as genai_errors
except ImportError:
    genai = None
    genai_errors = None


class LLMEngine:
    """
    Interfaces with Google Gemini API securely for CHRIST (Deemed to be University) regulations.
    Uses the modern Google GenAI SDK (google-genai).
    Enforces:
      1. Dynamic model selection & verification against supported models (cached per key hash).
      2. Priority order: 'gemini-2.5-flash-lite', 'gemini-2.5-flash', 'gemini-2.0-flash', 'gemini-2.0-flash-lite', 'gemini-1.5-flash'.
      3. API key validation without printing/exposing keys or mutating global env.
      4. Grounded regulation answers with document, page, and clause citations.
    """

    # Cache resolved model per (api_key_sha256, configured_model) to avoid calling models.list() on every query
    _MODEL_CACHE: Dict[Tuple[str, str], str] = {}

    # Priority list of models to probe/use
    CANDIDATE_MODELS = [
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
        "gemini-1.5-flash"
    ]
    DEFAULT_MODEL = "gemini-2.0-flash"

    PLACEHOLDER_KEYS = [
        "your_gemini_api_key_here",
        "your_actual_gemini_api_key_here",
        "your_api_key_here",
        ""
    ]

    def __init__(self, api_key: Optional[str] = None, model_name: Optional[str] = None):
        raw_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.api_key = raw_key.strip() if raw_key else ""
        self.configured_model = model_name or os.getenv("GEMINI_MODEL", "")
        self.model_name = self.configured_model or self.DEFAULT_MODEL
        self.client = None

        if self.is_key_syntactically_valid() and genai is not None:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception:
                self.client = None

    def is_key_syntactically_valid(self) -> bool:
        if not self.api_key:
            return False
        if self.api_key.lower() in [p.lower() for p in self.PLACEHOLDER_KEYS]:
            return False
        return len(self.api_key) >= 15 and " " not in self.api_key

    def get_available_models(self) -> List[str]:
        """
        Queries the Gemini API for models available to this specific API key
        that support content generation.
        """
        if not self.is_key_syntactically_valid() or genai is None:
            return []

        try:
            client = self.client or genai.Client(api_key=self.api_key)
            models = []
            for m in client.models.list():
                m_name = getattr(m, "name", "")
                if m_name.startswith("models/"):
                    m_name = m_name[len("models/"):]
                models.append(m_name)
            return models
        except Exception:
            return []

    def _cache_key(self) -> Tuple[str, str]:
        key_hash = hashlib.sha256(self.api_key.encode("utf-8")).hexdigest()[:16] if self.api_key else "none"
        return (key_hash, self.configured_model or "auto")

    def resolve_working_model(self) -> str:
        """
        Determines the optimal available model (cached per API key hash):
        1. If user explicitly set GEMINI_MODEL / model_name, use that.
        2. Check in-memory cache to avoid calling models.list() on every query.
        3. Inspect models.list() to find the best match preferring flash variants.
        4. Fallback to DEFAULT_MODEL ('gemini-2.0-flash').
        """
        if self.configured_model:
            return self.configured_model

        ck = self._cache_key()
        if ck in self._MODEL_CACHE:
            return self._MODEL_CACHE[ck]

        available = self.get_available_models()
        if available:
            for preferred in self.CANDIDATE_MODELS:
                for live_m in available:
                    if preferred in live_m:
                        self._MODEL_CACHE[ck] = live_m
                        return live_m
            for live_m in available:
                if "flash" in live_m:
                    self._MODEL_CACHE[ck] = live_m
                    return live_m
            if available:
                self._MODEL_CACHE[ck] = available[0]
                return available[0]

        return self.DEFAULT_MODEL

    def test_connection(self) -> Dict[str, Any]:
        """
        Tests the connection to the Gemini API using the selected model.
        Returns a dict: {"success": bool, "message": str, "model": str}
        """
        if genai is None:
            return {
                "success": False,
                "message": "The `google-genai` Python library is not installed. Run: pip install google-genai",
                "model": self.model_name
            }

        if not self.is_key_syntactically_valid():
            return {
                "success": False,
                "message": "GEMINI_API_KEY is missing or invalid. Please configure your key in `.env`.",
                "model": self.model_name
            }

        # Dynamically resolve model based on key's available models
        target_model = self.resolve_working_model()
        self.model_name = target_model

        try:
            client = genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=target_model,
                contents="Ping. Respond with 'PONG'."
            )
            if response and response.text:
                return {
                    "success": True,
                    "message": f"Successfully connected to Google Gemini API using model '{target_model}'!",
                    "model": target_model
                }
            else:
                return {
                    "success": False,
                    "message": f"Received empty response from Gemini API model '{target_model}'.",
                    "model": target_model
                }
        except Exception as e:
            err_str = str(e)
            if "NOT_FOUND" in err_str or "not found" in err_str:
                # Try fallback candidate list
                for fallback in self.CANDIDATE_MODELS:
                    if fallback == target_model:
                        continue
                    try:
                        resp = client.models.generate_content(
                            model=fallback,
                            contents="Ping. Respond with 'PONG'."
                        )
                        if resp and resp.text:
                            self.model_name = fallback
                            self._MODEL_CACHE[self._cache_key()] = fallback
                            return {
                                "success": True,
                                "message": f"Connected to Google Gemini API using model '{fallback}' (auto-selected over {target_model})!",
                                "model": fallback
                            }
                    except Exception:
                        continue

            logger.debug("Gemini connection error on model %s: %s", target_model, err_str)
            return {
                "success": False,
                "message": "Unable to connect to the Gemini API. Please verify your API key, quota, and selected model.",
                "model": target_model
            }

    def generate_answer(
        self,
        query: str,
        context_chunks: List[Dict[str, Any]],
        target_batch: str = "2027 Batch (School of Engineering and Technology)",
        chat_history: Optional[List[Dict[str, str]]] = None
    ) -> Dict[str, Any]:
        """
        Generates grounded answers from CHRIST University regulations.
        Optionally incorporates recent conversation context for follow-up questions
        while strictly prioritizing official retrieved regulations.
        """
        if not context_chunks:
            return {
                "answer": (
                    "No relevant CHRIST (Deemed to be University) official documents or clauses were found for this query. "
                    "Please verify your query."
                ),
                "citations": [],
                "status": "NO_CONTEXT"
            }

        context_blocks = []
        citations = []

        for idx, chunk in enumerate(context_chunks, 1):
            doc = chunk.get("doc_name", "Unknown Document")
            title = chunk.get("title", doc)
            doc_type = chunk.get("doc_type", "btech_regulation")
            batch = chunk.get("applicable_batch", "2027 Batch")
            ay = chunk.get("academic_year", "N/A")
            page = chunk.get("page_number", "N/A")
            clause = chunk.get("clause", "General Clause")
            ver = chunk.get("version", "N/A")
            eff = chunk.get("effective_date", "N/A")
            status = chunk.get("verification_status", "Verified Official")
            text = chunk.get("text", "")

            block = (
                f"[Source {idx}]\n"
                f"Official Title: {title}\n"
                f"Filename: {doc}\n"
                f"Document Type: {doc_type}\n"
                f"School / Programme: School of Engineering and Technology | BTech\n"
                f"Applicable Batch: {batch} | Academic Year: {ay}\n"
                f"Version: {ver} | Effective Date: {eff} | Status: {status}\n"
                f"Page: {page} | Clause: {clause}\n"
                f"Content:\n{text}\n"
            )
            context_blocks.append(block)

            citations.append({
                "source_id": idx,
                "title": title,
                "document": doc,
                "doc_type": doc_type,
                "batch": batch,
                "academic_year": ay,
                "page": page,
                "clause": clause,
                "version": ver,
                "effective_date": eff,
                "verification_status": status,
                "text_snippet": text[:200] + "..." if len(text) > 200 else text
            })

        formatted_context = "\n---\n".join(context_blocks)

        if not self.is_key_syntactically_valid():
            guidance = (
                "> ⚠️ **Gemini API Key Required for AI Summarization**\n"
                "> \n"
                "> Set your `GEMINI_API_KEY` in `.env` to enable full LLM answering.\n\n"
                "**Here are the verified regulation clauses retrieved from the official handbook:**\n\n"
            )
            excerpts = "\n\n".join([
                f"**Source {c['source_id']} — {c['title']} (Page {c['page']} | {c['clause']}):**\n\n{c['text_snippet']}"
                for c in citations
            ])
            return {
                "answer": guidance + excerpts,
                "citations": citations,
                "status": "FALLBACK_KEY_MISSING"
            }

        # Resolve active model
        active_model = self.resolve_working_model()
        self.model_name = active_model

        system_instruction = (
            "You are the Official Academic Regulations Advisor for CHRIST (Deemed to be University), "
            "specifically for BTech students of the School of Engineering and Technology (Target: 2027 Batch).\n\n"
            "STRICT RULES:\n"
            "1. Base your answer EXCLUSIVELY on the provided CHRIST (Deemed to be University) official excerpts.\n"
            "2. Never extrapolate or cite VTU, AICTE general templates, or unverified rules.\n"
            "3. Document Hierarchy: Programme-specific BTech regulations (SOET) take precedence over the general university handbook.\n"
            "4. If the provided excerpts do not contain the answer, state: "
            "'The official CHRIST University documents do not contain information regarding this inquiry.'\n"
            "5. In your answer, cite the exact document title, page number, and clause for every fact mentioned.\n"
            "6. Use clear, structured Markdown: headings, bullet points, numbered steps, and highlight important criteria.\n"
            "7. If conversation history is provided, use it to understand follow-up references (like 'what about my attendance for that?'), but always anchor academic rules strictly in the official excerpts."
        )

        history_context = ""
        if chat_history:
            recent_turns = chat_history[-4:]
            formatted_history = []
            for h in recent_turns:
                role = "Student" if h.get("role") == "user" else "Advisor"
                snippet = h.get("content", "")[:300]
                formatted_history.append(f"{role}: {snippet}")
            if formatted_history:
                history_context = "Recent Conversation Context (for reference):\n" + "\n".join(formatted_history) + "\n\n"

        user_prompt = (
            f"Official CHRIST University Excerpts:\n{formatted_context}\n\n"
            f"{history_context}"
            f"Target Student Group: {target_batch}\n"
            f"Student Question: {query}\n\n"
            f"Provide an authoritative, well-structured answer with exact document references and page citations:"
        )

        try:
            client = self.client or genai.Client(api_key=self.api_key)
            response = client.models.generate_content(
                model=active_model,
                contents=user_prompt,
                config={"system_instruction": system_instruction}
            )
            return {
                "answer": response.text,
                "citations": citations,
                "status": "SUCCESS",
                "model_used": active_model
            }
        except Exception as e:
            err_str = str(e)
            # If 404 on model, attempt fallback to next models
            if "NOT_FOUND" in err_str or "not found" in err_str:
                for fallback in self.CANDIDATE_MODELS:
                    if fallback == active_model:
                        continue
                    try:
                        resp = client.models.generate_content(
                            model=fallback,
                            contents=user_prompt,
                            config={"system_instruction": system_instruction}
                        )
                        self._MODEL_CACHE[self._cache_key()] = fallback
                        return {
                            "answer": resp.text,
                            "citations": citations,
                            "status": "SUCCESS",
                            "model_used": fallback
                        }
                    except Exception:
                        continue

            logger.debug("Gemini generation error on model %s: %s", active_model, err_str)
            err_message = (
                "⚠️ **Unable to generate an AI summary right now.** Please check your API key or try again shortly.\n\n"
                "Showing retrieved clauses from vector search:\n\n"
                + "\n\n".join([
                    f"**Source {c['source_id']} — {c['title']} (Page {c['page']} | {c['clause']}):**\n\n{c['text_snippet']}"
                    for c in citations
                ])
            )
            return {
                "answer": err_message,
                "citations": citations,
                "status": "ERROR"
            }
