"""Upload processing pipeline for lesson materials.

    upload -> validate -> save file -> extract text -> chunk -> (embed + upsert to Qdrant)

Processing currently runs synchronously in the request. For large files move
`process_document` into a background worker (Celery / RQ / Django tasks).
"""

import logging
import re
import uuid
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from common.http import http_json

from .models import Document, DocumentChunk, QdrantCollection

logger = logging.getLogger(__name__)

EXTENSION_TYPES = {
    ".pdf": Document.FileType.PDF,
    ".docx": Document.FileType.DOCX,
    ".txt": Document.FileType.TEXT,
    ".md": Document.FileType.TEXT,
    ".csv": Document.FileType.TEXT,
    ".json": Document.FileType.TEXT,
    ".pptx": Document.FileType.PPTX,
    ".mp4": Document.FileType.VIDEO,
    ".mov": Document.FileType.VIDEO,
    ".webm": Document.FileType.VIDEO,
    ".mp3": Document.FileType.AUDIO,
    ".wav": Document.FileType.AUDIO,
    ".m4a": Document.FileType.AUDIO,
}
TEXT_TYPES = {
    Document.FileType.PDF,
    Document.FileType.DOCX,
    Document.FileType.TEXT,
    Document.FileType.PPTX,
}

CHUNK_SIZE = 1000  # characters
CHUNK_OVERLAP = 150


# ---------- Upload ----------
def detect_file_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    if ext not in EXTENSION_TYPES:
        allowed = ", ".join(sorted(EXTENSION_TYPES))
        raise ValidationError({"files": f"'{filename}': unsupported file type. Allowed: {allowed}"})
    return EXTENSION_TYPES[ext]


def create_documents(files, subject, lesson=None, school=None, curriculum="SCERT", user=None, module_name="", title="") -> list[Document]:
    """Validate, store and process uploaded files for a subject (and optional lesson/module)."""
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    file_types = []
    for f in files:
        file_types.append(detect_file_type(f.name))
        if f.size > max_bytes:
            raise ValidationError({"files": f"'{f.name}' is larger than {settings.MAX_UPLOAD_MB} MB."})

    uploader = user if user is not None and user.is_authenticated else None
    label = (title or "").strip()
    module = (module_name or "").strip()
    docs = []
    for f, file_type in zip(files, file_types):
        stem = Path(f.name).stem.replace("_", " ").strip() or f.name
        doc_title = label if label and len(files) == 1 else (f"{label} — {stem}" if label else stem)
        doc = Document.objects.create(
            title=doc_title[:255],
            file=f,
            file_type=file_type,
            size_bytes=f.size,
            subject=subject,
            school=None,
            curriculum=curriculum or Document.Curriculum.SCERT,
            module_name=module,
            lesson=lesson,
            collection=subject.qdrant_collection,
            uploaded_by=uploader,
        )
        process_document(doc)
        docs.append(doc)
    return docs


# ---------- Processing ----------
def process_document(doc: Document) -> Document:
    """Extract text, store chunks and try to index. Never raises; sets doc.status instead."""
    doc.status = Document.ProcessingStatus.PROCESSING
    doc.error = ""
    doc.save(update_fields=["status", "error", "updated_at"])

    try:
        if doc.file_type not in TEXT_TYPES:
            # Video/audio need transcription (e.g. Whisper) and PPTX needs python-pptx — later.
            doc.status = Document.ProcessingStatus.STORED
            doc.save(update_fields=["status", "updated_at"])
            return doc

        text = extract_text(doc)
        if not text.strip():
            raise ValueError("No text found in file (scanned PDF? OCR is not set up yet).")

        chunks = chunk_text(text)
        with transaction.atomic():
            doc.chunks.all().delete()
            DocumentChunk.objects.bulk_create(
                DocumentChunk(document=doc, index=i, text=chunk) for i, chunk in enumerate(chunks)
            )
            doc.chunk_count = len(chunks)
            doc.status = Document.ProcessingStatus.READY
            doc.save(update_fields=["chunk_count", "status", "updated_at"])

        try:
            indexed = embed_and_upsert(doc)
        except Exception as index_exc:
            # Keep extracted chunks usable in the admin preview; indexing can be retried.
            logger.warning("Qdrant indexing deferred for document %s: %s", doc.pk, index_exc)
            doc.error = f"Text extracted; vector indexing pending: {str(index_exc)[:1500]}"
            doc.status = Document.ProcessingStatus.READY
            doc.save(update_fields=["status", "error", "updated_at"])
        else:
            if indexed:
                doc.status = Document.ProcessingStatus.INDEXED
                doc.error = ""
                doc.save(update_fields=["status", "error", "updated_at"])

    except Exception as exc:
        if isinstance(exc, ValueError):  # expected, e.g. empty/scanned file
            logger.warning("Document %s not processed: %s", doc.pk, exc)
        else:
            logger.exception("Processing failed for document %s", doc.pk)
        doc.status = Document.ProcessingStatus.FAILED
        doc.error = str(exc)[:2000]
        doc.save(update_fields=["status", "error", "updated_at"])
    return doc


def extract_text(doc: Document) -> str:
    path = doc.file.path
    if doc.file_type == Document.FileType.PDF:
        from pypdf import PdfReader

        return "\n\n".join(page.extract_text() or "" for page in PdfReader(path).pages)
    if doc.file_type == Document.FileType.DOCX:
        import docx

        return "\n\n".join(p.text for p in docx.Document(path).paragraphs)
    if doc.file_type == Document.FileType.PPTX:
        from pptx import Presentation

        slides_text: list[str] = []
        for idx, slide in enumerate(Presentation(path).slides, start=1):
            parts: list[str] = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    txt = shape.text_frame.text.strip()
                    if txt:
                        parts.append(txt)
                if getattr(shape, "has_table", False):
                    for row in shape.table.rows:
                        row_txt = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
                        if row_txt:
                            parts.append(row_txt)
            if parts:
                slides_text.append(f"[Slide {idx}]\n" + "\n".join(parts))
        return "\n\n".join(slides_text)
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Split text into ~size-character chunks with overlap, preferring sentence/space boundaries."""
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[start:end]
            cut = max(window.rfind(". "), window.rfind("\n"))
            if cut < size * 0.5:
                cut = window.rfind(" ")
            if cut > 0:
                end = start + cut + 1
        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return chunks


def _gemini_embed(texts: list[str], *, task_type: str) -> list[list[float]]:
    """Create Gemini embeddings. The API key is read only on the server."""
    if not settings.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is required to create curriculum embeddings.")
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.GEMINI_API_KEY)
    response = client.models.embed_content(
        model=settings.GEMINI_EMBEDDING_MODEL,
        contents=texts,
        config=types.EmbedContentConfig(
            task_type=task_type,
            output_dimensionality=settings.GEMINI_EMBEDDING_DIMENSION,
        ),
    )
    vectors = [list(item.values) for item in (response.embeddings or [])]
    if len(vectors) != len(texts):
        raise RuntimeError("Gemini returned an unexpected number of embeddings.")
    return vectors


def _ensure_qdrant_collection(name: str) -> None:
    base = settings.QDRANT_URL.rstrip("/")
    headers = _qdrant_headers()
    info = http_json(f"{base}/collections/{name}", headers=headers, timeout=8)
    if info.ok:
        cfg = info.data.get("result", {}).get("config", {}).get("params", {}).get("vectors", {})
        size = cfg.get("size") if isinstance(cfg, dict) else None
        if size and size != settings.GEMINI_EMBEDDING_DIMENSION:
            raise RuntimeError(
                f"Qdrant collection '{name}' uses {size} dimensions; configured Gemini embeddings use "
                f"{settings.GEMINI_EMBEDDING_DIMENSION}. Create a new collection or migrate its vectors."
            )
        return
    created = http_json(
        f"{base}/collections/{name}", method="PUT",
        payload={"vectors": {"size": settings.GEMINI_EMBEDDING_DIMENSION, "distance": "Cosine"}},
        headers=headers, timeout=15,
    )
    if not created.ok:
        raise RuntimeError(f"Could not create Qdrant collection '{name}': {created.error}")


def delete_document_vectors(doc: Document) -> None:
    """Delete any previous Qdrant points for this document (safe on reprocessing/deletion)."""
    if not doc.collection:
        return
    result = http_json(
        f"{settings.QDRANT_URL.rstrip('/')}/collections/{doc.collection}/points/delete?wait=true",
        method="POST",
        payload={"filter": {"must": [{"key": "document_id", "match": {"value": doc.pk}}]}},
        headers=_qdrant_headers(), timeout=20,
    )
    if not result.ok and result.status_code not in (404,):
        raise RuntimeError(f"Could not remove stale Qdrant vectors for document {doc.pk}: {result.error}")


def embed_and_upsert(doc: Document) -> bool:
    """Embed extracted chunks and index them with grade/subject/lesson metadata."""
    chunks = list(doc.chunks.all())
    if not chunks:
        return False
    if not doc.collection:
        raise RuntimeError("Document has no target Qdrant collection.")

    _ensure_qdrant_collection(doc.collection)
    delete_document_vectors(doc)
    vectors: list[list[float]] = []
    for offset in range(0, len(chunks), 32):
        batch = chunks[offset:offset + 32]
        vectors.extend(_gemini_embed([item.text for item in batch], task_type="RETRIEVAL_DOCUMENT"))

    points = []
    for chunk, vector in zip(chunks, vectors):
        point_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"ai-teacher-document-chunk:{chunk.pk}"))
        points.append({
            "id": point_id,
            "vector": vector,
            "payload": {
                "chunk_id": chunk.pk,
                "document_id": doc.pk,
                "document_title": doc.title,
                "subject_id": doc.subject_id,
                "subject_name": doc.subject.name,
                "school_id": None,
                "curriculum": doc.curriculum or Document.Curriculum.SCERT,
                "grade": doc.subject.grade,
                "lesson_id": doc.lesson_id,
                "lesson_title": doc.lesson.title if doc.lesson_id else "",
                "module_name": doc.module_name,
                "text": chunk.text,
            },
        })

    result = http_json(
        f"{settings.QDRANT_URL.rstrip('/')}/collections/{doc.collection}/points?wait=true",
        method="PUT", payload={"points": points}, headers=_qdrant_headers(), timeout=45,
    )
    if not result.ok:
        raise RuntimeError(f"Qdrant upsert failed: {result.error}")
    for chunk, point in zip(chunks, points):
        chunk.qdrant_point_id = point["id"]
    DocumentChunk.objects.bulk_update(chunks, ["qdrant_point_id"])
    return True


def retrieve_curriculum_context(*, subject, question: str, lesson=None, school_id: int | None = None, curriculum: str | None = "SCERT", limit: int = 6) -> list[dict]:
    """Retrieve shared SCERT curriculum chunks scoped to grade/subject/optional lesson."""
    if not settings.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not configured for embeddings.")
    if not subject.qdrant_collection:
        return []
    query_vector = _gemini_embed([question], task_type="RETRIEVAL_QUERY")[0]
    must = [
        {"key": "subject_id", "match": {"value": subject.pk}},
        {"key": "grade", "match": {"value": subject.grade}},
        {"key": "curriculum", "match": {"value": curriculum or Document.Curriculum.SCERT}},
    ]
    if lesson is not None:
        must.append({"key": "lesson_id", "match": {"value": lesson.pk}})
    qdrant_filter = {"must": must}
    if school_id is None:
        qdrant_filter["must"].append({"is_empty": {"key": "school_id"}})
    else:
        qdrant_filter["should"] = [
            {"is_empty": {"key": "school_id"}},
            {"key": "school_id", "match": {"value": school_id}},
        ]
    result = http_json(
        f"{settings.QDRANT_URL.rstrip('/')}/collections/{subject.qdrant_collection}/points/search",
        method="POST",
        payload={"vector": query_vector, "limit": limit, "with_payload": True, "filter": qdrant_filter},
        headers=_qdrant_headers(), timeout=15,
    )
    if not result.ok:
        raise RuntimeError(f"Qdrant retrieval failed: {result.error}")
    return [
        {"score": item.get("score", 0), **(item.get("payload") or {})}
        for item in result.data.get("result", [])
    ]


# ---------- Qdrant ----------
def _qdrant_headers() -> dict:
    return {"api-key": settings.QDRANT_API_KEY} if settings.QDRANT_API_KEY else {}


def qdrant_status() -> dict:
    result = http_json(f"{settings.QDRANT_URL.rstrip('/')}/", headers=_qdrant_headers(), timeout=3)
    return {
        "url": settings.QDRANT_URL,
        "online": result.ok,
        "version": result.data.get("version") if result.ok and isinstance(result.data, dict) else None,
        "latency_ms": result.latency_ms,
        "error": result.error,
    }


def sync_qdrant_collections() -> list[QdrantCollection]:
    """Pull collection stats from Qdrant and store them locally."""
    base = settings.QDRANT_URL.rstrip("/")
    listing = http_json(f"{base}/collections", headers=_qdrant_headers(), timeout=5)
    if not listing.ok:
        raise ConnectionError(f"Cannot reach Qdrant at {base}: {listing.error}")

    synced = []
    for item in listing.data.get("result", {}).get("collections", []):
        name = item["name"]
        info = http_json(f"{base}/collections/{name}", headers=_qdrant_headers(), timeout=5)
        result = info.data.get("result", {}) if info.ok and isinstance(info.data, dict) else {}
        vectors_cfg = result.get("config", {}).get("params", {}).get("vectors", {})
        if "size" in vectors_cfg:
            dimension = vectors_cfg["size"]
        else:  # named vectors -> take the first one
            dimension = next(iter(vectors_cfg.values()), {}).get("size", 0) if vectors_cfg else 0

        collection, _ = QdrantCollection.objects.update_or_create(
            name=name,
            defaults={
                "vectors": result.get("points_count") or 0,
                "segments": result.get("segments_count") or 0,
                "dimension": dimension or 0,
                "status": str(result.get("status", "unknown")).capitalize()
                if result.get("status") in {"green", "yellow", "red"}
                else QdrantCollection.Health.UNKNOWN,
                "last_synced": timezone.now(),
            },
        )
        synced.append(collection)
    return synced
