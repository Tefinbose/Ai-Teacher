"""Qwen-powered document analysis and strictly grounded Q&A with hallucination prevention."""

import json
import logging
import os
import re
from typing import Any

from django.db.models import F
from django.utils import timezone

from ai_services.models import AIModel
from common.http import http_json
from common.models import ServiceStatus

from .models import Document, DocumentChunk

logger = logging.getLogger(__name__)

MAX_CONTEXT_CHARS = 12_000

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could", "did", "do", "does",
    "for", "from", "give", "had", "has", "have", "how", "i", "in", "is", "it", "its", "me",
    "my", "of", "on", "or", "please", "so", "tell", "that", "the", "their", "them", "there",
    "these", "they", "this", "to", "us", "was", "we", "were", "what", "when", "where",
    "which", "who", "whom", "why", "will", "with", "would", "you", "your",
}

VAGUE_SINGLE_WORDS = {
    "explain", "elaborate", "details", "more", "help", "clarify", "info", "information",
    "meaning", "define", "example", "examples", "it", "this", "that", "they", "why", "how", "what",
}

DOC_LEVEL_TERMS = {
    "document", "file", "notes", "module", "chapter", "lesson", "summary", "summarize",
    "summarise", "overview", "topics", "main", "about", "cover", "covered",
}


# ---------- Qwen Model Resolution & Calling ----------
def _extract_model_ids(data: Any) -> list[str]:
    if not isinstance(data, dict):
        return []
    items = data.get("data")
    if not isinstance(items, list):
        return []
    return [str(item.get("id", "")).strip() for item in items if isinstance(item, dict) and item.get("id")]


def resolve_qwen_target() -> tuple[AIModel | None, str, str]:
    """Return (AIModel | None, endpoint, model_id) for Qwen.

    1. Checks QWEN_ENDPOINT / QWEN_MODEL env vars if set.
    2. Checks the 'qwen' AIModel record in DB (verifying the model exists in /models when listed).
    3. Probes local Ollama (http://localhost:11434/v1) — prefers any installed qwen* model,
       and falls back to any installed local Ollama model if Qwen is still being pulled.
    """
    db_model = (
        AIModel.objects.filter(slug__iexact="qwen", is_active=True).first()
        or AIModel.objects.filter(name__icontains="qwen", is_active=True).first()
    )

    env_endpoint = os.getenv("QWEN_ENDPOINT", "").strip()
    env_model_id = os.getenv("QWEN_MODEL", "").strip()
    if env_endpoint:
        return db_model, env_endpoint.rstrip("/"), env_model_id or (db_model.model_id if db_model else "qwen2.5:3b")

    if db_model:
        ep = db_model.endpoint.rstrip("/")
        probe = http_json(f"{ep}/models", timeout=2.5)
        if probe.ok:
            ids = _extract_model_ids(probe.data)
            if not ids or db_model.model_id in ids:
                return db_model, ep, db_model.model_id
            for mid in ids:
                if "qwen" in mid.lower():
                    return db_model, ep, mid

    # Probe local Ollama OpenAI-compatible server
    ollama_base = os.getenv("OLLAMA_URL", "http://localhost:11434/v1").rstrip("/")
    probe = http_json(f"{ollama_base}/models", timeout=2.5)
    if probe.ok:
        ids = _extract_model_ids(probe.data)
        for mid in ids:
            if "qwen" in mid.lower():
                return db_model, ollama_base, mid
        if ids:
            return db_model, ollama_base, ids[0]

    if db_model:
        return db_model, db_model.endpoint.rstrip("/"), db_model.model_id
    return None, ollama_base, "qwen2.5:3b"


def call_qwen_chat(messages: list[dict[str, str]], max_tokens: int = 600, temperature: float = 0.0) -> dict[str, Any]:
    """Send a chat completion request to Qwen at temperature=0 by default."""
    db_model, endpoint, model_id = resolve_qwen_target()
    headers = {}
    api_key = os.getenv("QWEN_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    result = http_json(
        f"{endpoint}/chat/completions",
        method="POST",
        payload={
            "model": model_id,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        },
        headers=headers,
        timeout=180,
    )

    now = timezone.now()
    if not result.ok:
        if db_model:
            AIModel.objects.filter(pk=db_model.pk).update(
                status=ServiceStatus.OFFLINE,
                latency_ms=0,
                last_error=result.error[:500],
                last_checked=now,
            )
        return {
            "ok": False,
            "error": f"Qwen model ({model_id} at {endpoint}) is unreachable: {result.error}",
            "model": model_id,
            "endpoint": endpoint,
        }

    try:
        content = result.data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return {"ok": False, "error": "Unexpected response format from Qwen.", "model": model_id}

    if db_model:
        AIModel.objects.filter(pk=db_model.pk).update(
            status=ServiceStatus.ONLINE,
            latency_ms=result.latency_ms,
            last_error="",
            last_checked=now,
            requests_today=F("requests_today") + 1,
        )

    return {
        "ok": True,
        "content": content,
        "latency_ms": result.latency_ms,
        "model": model_id,
    }


def _parse_json_object(raw: str) -> dict[str, Any] | None:
    """Extract a JSON object from LLM output, stripping <think> tags or markdown code fences."""
    cleaned = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL).strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, flags=re.DOTALL)
    if fence:
        cleaned = fence.group(1)
    else:
        brace = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if brace:
            cleaned = brace.group(0)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except ValueError:
        return None


# ---------- Document Analysis ----------
def _extractive_preview(doc: Document, chunks: list[DocumentChunk]) -> dict[str, Any]:
    """Deterministic, zero-hallucination preview extracted directly from document text."""
    full_text = "\n".join(c.text for c in chunks)
    lines = [ln.strip(" #*-•\t") for ln in full_text.splitlines() if ln.strip()]

    topics: list[str] = []
    for ln in lines:
        if 4 <= len(ln) <= 65 and not ln.endswith(".") and len(ln.split()) <= 8:
            if ln not in topics:
                topics.append(ln)
        if len(topics) >= 5:
            break

    if not topics:
        words = re.findall(r"\b[A-Z][a-zA-Z]{3,}(?:\s+[A-Z][a-zA-Z]{3,})?\b", full_text)
        for w in words:
            if w.lower() not in STOPWORDS and w not in topics:
                topics.append(w)
            if len(topics) >= 5:
                break

    first_text = re.sub(r"\s+", " ", chunks[0].text).strip()
    summary = first_text[:320] + ("…" if len(first_text) > 320 else "")
    questions = [f"What does this document say about {t}?" for t in topics[:3]]
    if not questions:
        questions = [f'What are the main points covered in "{doc.title}"?']

    return {"summary": summary, "key_topics": topics, "suggested_questions": questions}


def analyze_document(doc: Document) -> Document:
    """Analyse the uploaded document with Qwen and persist summary, topics, and sample questions."""
    chunks = list(doc.chunks.all().order_by("index"))
    if not chunks:
        return doc

    preview = _extractive_preview(doc, chunks)

    excerpt_parts: list[str] = []
    used = 0
    for c in chunks:
        block = f"[Chunk {c.index + 1}]\n{c.text}"
        if used + len(block) > MAX_CONTEXT_CHARS:
            break
        excerpt_parts.append(block)
        used += len(block)

    system_prompt = (
        "You are Qwen, an educational document analysis engine for the AI Teacher platform.\n"
        "Analyse ONLY the text inside <DOCUMENT_CONTENT>. Do NOT use any external knowledge or assumptions.\n"
        "Return ONLY valid JSON with exact keys:\n"
        '{\n'
        '  "summary": "2-4 sentence summary strictly describing what is in the document",\n'
        '  "key_topics": ["topic 1", "topic 2", "topic 3"],\n'
        '  "suggested_questions": ["question 1?", "question 2?", "question 3?"]\n'
        "}\n"
        "Every topic and suggested question MUST be directly answerable from <DOCUMENT_CONTENT>."
    )
    user_prompt = (
        f"Document Title: {doc.title}\n"
        f"Subject: {doc.subject.name}\n"
        f"Module: {doc.module_name or 'General'}\n\n"
        f"<DOCUMENT_CONTENT>\n{chr(10).join(excerpt_parts)}\n</DOCUMENT_CONTENT>"
    )

    res = call_qwen_chat(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        max_tokens=500,
        temperature=0.1,
    )

    if res["ok"]:
        parsed = _parse_json_object(res["content"])
        if parsed and isinstance(parsed.get("summary"), str) and parsed["summary"].strip():
            topics = [str(t).strip() for t in (parsed.get("key_topics") or []) if str(t).strip()][:6]
            questions = [str(q).strip() for q in (parsed.get("suggested_questions") or []) if str(q).strip()][:4]
            doc.summary = parsed["summary"].strip()
            doc.key_topics = topics or preview["key_topics"]
            doc.suggested_questions = questions or preview["suggested_questions"]
            doc.analyzed_at = timezone.now()
            doc.analyzed_by = str(res["model"])[:100]
            doc.save(
                update_fields=[
                    "summary", "key_topics", "suggested_questions", "analyzed_at", "analyzed_by", "updated_at"
                ]
            )
            return doc

    # Qwen offline or unparseable -> save strictly extractive preview without marking analyzed_at
    if not doc.summary:
        doc.summary = preview["summary"]
        doc.key_topics = preview["key_topics"]
        doc.suggested_questions = preview["suggested_questions"]
        doc.analyzed_by = "extractive-preview"
        doc.save(update_fields=["summary", "key_topics", "suggested_questions", "analyzed_by", "updated_at"])
    return doc


# ---------- Grounded Question Answering & Guardrails ----------
def _content_tokens(text: str) -> list[str]:
    return [
        w
        for w in re.findall(r"[a-z0-9]{2,}", text.lower())
        if w not in STOPWORDS
    ]


def _topics_hint(doc: Document) -> str:
    topics = [t for t in (doc.key_topics or []) if isinstance(t, str) and t.strip()]
    if topics:
        return ", ".join(f'"{t}"' for t in topics[:4])
    return f'specific sections or terms in "{doc.title}"'


def is_underspecified_question(question: str, history: list[dict[str, str]] | None = None) -> bool:
    """Detect questions that are too vague or lack context when there is no prior conversation turn."""
    stripped = question.strip()
    if len(stripped) < 3:
        return True

    tokens = _content_tokens(stripped)
    if any(t in DOC_LEVEL_TERMS for t in tokens):
        return False

    has_prior_turns = bool(history and any(m.get("role") == "user" for m in history))
    if not tokens:
        return not has_prior_turns

    if not has_prior_turns and len(tokens) == 1 and tokens[0] in VAGUE_SINGLE_WORDS:
        return True

    # Pronoun-only / referent-missing questions with no conversation history
    lowered = re.sub(r"[^\w\s]", "", stripped.lower()).strip()
    if not has_prior_turns and lowered in {
        "explain it", "explain this", "explain that", "what is it", "what about it",
        "tell me more", "more details", "give example", "give an example", "how does it work",
    }:
        return True

    return False


def select_relevant_chunks(
    chunks: list[DocumentChunk],
    question: str,
    history: list[dict[str, str]] | None = None,
) -> tuple[list[DocumentChunk], int]:
    """Select relevant chunks and return (selected_chunks_in_order, best_overlap_score)."""
    prior_user_text = " ".join(
        m.get("content", "") for m in (history or [])[-4:] if m.get("role") == "user"
    )
    query_tokens = set(_content_tokens(f"{question} {prior_user_text}"))

    scored: list[tuple[int, DocumentChunk]] = []
    for chunk in chunks:
        c_lower = chunk.text.lower()
        c_tokens = set(_content_tokens(chunk.text))
        overlap = len(query_tokens & c_tokens)
        # Bonus for exact multi-word phrase match
        q_clean = question.strip().lower().rstrip("?.!")
        if len(q_clean) > 5 and q_clean in c_lower:
            overlap += 3
        scored.append((overlap, chunk))

    best_score = max((s for s, _ in scored), default=0)

    total_chars = sum(len(c.text) for c in chunks)
    if total_chars <= MAX_CONTEXT_CHARS:
        return chunks, best_score

    scored.sort(key=lambda pair: (-pair[0], pair[1].index))
    chosen: list[DocumentChunk] = []
    used = 0
    for _, chunk in scored:
        if used + len(chunk.text) > MAX_CONTEXT_CHARS and chosen:
            break
        chosen.append(chunk)
        used += len(chunk.text)
        if len(chosen) >= 10:
            break

    chosen.sort(key=lambda c: c.index)
    return chosen, best_score


def _verify_grounding(reply: str, evidence: str, citations: list[int], chunks: list[DocumentChunk]) -> bool:
    """Verify that a claimed verified_answer is genuinely anchored in the document's text."""
    full_norm = re.sub(r"\s+", " ", " ".join(c.text for c in chunks)).lower()

    if evidence and len(evidence.strip()) >= 12:
        ev_norm = re.sub(r"\s+", " ", evidence.strip()).lower()
        if ev_norm in full_norm:
            return True
        ev_tokens = set(_content_tokens(ev_norm))
        doc_tokens = set(_content_tokens(full_norm))
        if ev_tokens and len(ev_tokens & doc_tokens) / len(ev_tokens) >= 0.7:
            return True

    reply_tokens = set(_content_tokens(reply))
    doc_tokens = set(_content_tokens(full_norm))
    if not reply_tokens:
        return False

    overlap_ratio = len(reply_tokens & doc_tokens) / len(reply_tokens)
    valid_citations = [c for c in citations if 1 <= c <= len(chunks)]
    return bool(valid_citations and overlap_ratio >= 0.35) or overlap_ratio >= 0.5


def answer_document_question(
    doc: Document,
    question: str,
    history: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    """Answer a user question strictly from `doc` using Qwen, or ask for clarification."""
    chunks = list(doc.chunks.all().order_by("index"))
    if not chunks:
        return {
            "ok": True,
            "response_type": "clarification",
            "verified": False,
            "reply": (
                f'"{doc.title}" does not have readable text content yet (status: {doc.status}). '
                "Could you upload a text-based PDF, DOCX, PPTX, or TXT document, or clarify what you would like to review?"
            ),
            "citations": [],
            "evidence": "",
            "model": "guardrail",
        }

    if is_underspecified_question(question, history):
        return {
            "ok": True,
            "response_type": "clarification",
            "verified": False,
            "reply": (
                f'Your question is a little broad. Which specific topic or section in "{doc.title}" '
                f"would you like me to focus on — for example, {_topics_hint(doc)}?"
            ),
            "citations": [],
            "evidence": "",
            "model": "guardrail",
        }

    selected_chunks, _ = select_relevant_chunks(chunks, question, history)
    formatted_chunks = "\n\n".join(f"[Chunk {c.index + 1}]\n{c.text}" for c in selected_chunks)

    system_prompt = (
        "You are Qwen, a strict document-grounded AI Teacher assistant.\n"
        f'You are answering questions ONLY about the uploaded document "{doc.title}".\n\n'
        "STRICT RULES (MUST FOLLOW):\n"
        "1. STRICT DOCUMENT GROUNDING: Use ONLY facts explicitly written inside <DOCUMENT_CONTENT>. "
        "NEVER use external world knowledge, prior training knowledge, assumptions, or guesses.\n"
        "2. CONTEXTUAL CLARIFICATION: If the user's question is unclear, ambiguous, incomplete, or could "
        'refer to multiple parts of the document, DO NOT guess. Set "response_type" to "clarification" and '
        "ask a short, helpful clarification question.\n"
        "3. HALLUCINATION PREVENTION (MISSING INFO): If the requested information is NOT present in "
        '<DOCUMENT_CONTENT>, NEVER invent an answer or answer from general knowledge. Set "response_type" '
        'to "not_in_document" and write "reply" stating clearly that this detail is not in the uploaded '
        "document, followed by a relevant clarification question offering related topics that ARE in the document.\n"
        "4. VERIFIED ANSWER: Only when <DOCUMENT_CONTENT> directly answers a clear question, set "
        '"response_type" to "verified_answer", list the 1-based chunk numbers used in "citations", copy a '
        'short verbatim supporting quote from <DOCUMENT_CONTENT> into "evidence", and write a clear, natural '
        '"reply" suitable for text-to-speech playback (plain prose, no markdown tables or code blocks).\n\n'
        "Respond with ONLY valid JSON in this exact schema:\n"
        "{\n"
        '  "response_type": "verified_answer" | "clarification" | "not_in_document",\n'
        '  "reply": "string",\n'
        '  "citations": [1],\n'
        '  "evidence": "short exact quote from <DOCUMENT_CONTENT> or empty string"\n'
        "}"
    )

    messages: list[dict[str, str]] = [{"role": "system", "content": system_prompt}]
    for turn in (history or [])[-6:]:
        role = turn.get("role")
        content = (turn.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            messages.append({"role": role, "content": content[:1500]})

    messages.append(
        {
            "role": "user",
            "content": (
                f"Document Title: {doc.title}\n"
                f"Known Document Topics: {_topics_hint(doc)}\n\n"
                f"<DOCUMENT_CONTENT>\n{formatted_chunks}\n</DOCUMENT_CONTENT>\n\n"
                f"User Question: {question.strip()}"
            ),
        }
    )

    qwen_res = call_qwen_chat(messages, max_tokens=600, temperature=0.0)
    if not qwen_res["ok"]:
        return {
            "ok": False,
            "response_type": "error",
            "verified": False,
            "error": qwen_res["error"],
            "model": qwen_res.get("model", "qwen"),
        }

    parsed = _parse_json_object(qwen_res["content"])
    if not parsed or not isinstance(parsed.get("reply"), str) or not parsed["reply"].strip():
        return {
            "ok": True,
            "response_type": "clarification",
            "verified": False,
            "reply": (
                f'Could you rephrase or narrow your question about "{doc.title}" '
                f"(for example around {_topics_hint(doc)}) so I can give you a verified answer from the text?"
            ),
            "citations": [],
            "evidence": "",
            "model": qwen_res["model"],
            "latency_ms": qwen_res.get("latency_ms", 0),
        }

    resp_type = str(parsed.get("response_type", "")).strip().lower()
    if resp_type not in {"verified_answer", "clarification", "not_in_document"}:
        resp_type = "clarification"

    reply = parsed["reply"].strip()
    raw_citations = parsed.get("citations") if isinstance(parsed.get("citations"), list) else []
    citations: list[int] = []
    for item in raw_citations:
        try:
            idx = int(item)
            if 1 <= idx <= len(chunks) and idx not in citations:
                citations.append(idx)
        except (TypeError, ValueError):
            continue
    evidence = str(parsed.get("evidence") or "").strip()

    if resp_type == "verified_answer":
        if not _verify_grounding(reply, evidence, citations, selected_chunks):
            resp_type = "not_in_document"
            citations = []
            evidence = ""
            reply = (
                f'I could not verify that detail directly in "{doc.title}". '
                f"Could you clarify which part of the document you mean, such as {_topics_hint(doc)}?"
            )

    verified = resp_type == "verified_answer"
    return {
        "ok": True,
        "response_type": resp_type,
        "verified": verified,
        "reply": reply,
        "citations": citations,
        "evidence": evidence if verified else "",
        "model": qwen_res["model"],
        "latency_ms": qwen_res.get("latency_ms", 0),
    }

