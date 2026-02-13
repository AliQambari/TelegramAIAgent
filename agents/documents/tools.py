"""Document and long-context synthesis tools."""

import base64
import os
import tempfile
from typing import List, Optional, Tuple, Union

import httpx

from agents.files.tools import send_file
from services.telegram import assistant_api, messaging_api


def _sender_name(msg) -> str:
    sender = getattr(msg, "sender", None)
    if not sender:
        return "Unknown"
    if getattr(sender, "title", None):
        return sender.title
    first_name = getattr(sender, "first_name", "") or ""
    last_name = getattr(sender, "last_name", "") or ""
    username = getattr(sender, "username", "") or ""
    full_name = f"{first_name} {last_name}".strip()
    if full_name:
        return full_name
    if username:
        return f"@{username}"
    return "Unknown"


def _model_name() -> Optional[str]:
    getter = getattr(assistant_api, "current_model_ref", None)
    if callable(getter):
        try:
            return getter()
        except Exception:
            return None
    return None


def _mistral_ocr_model() -> str:
    return (
        os.environ.get("MISTRAL_OCR_MODEL")
        or os.environ.get("MISTRAL_OCR_MODEL_NAME")
        or "mistral-ocr-latest"
    )


def _guess_media_suffix(msg) -> str:
    file_obj = getattr(msg, "file", None)
    file_name = getattr(file_obj, "name", "") or ""
    if file_name:
        ext = os.path.splitext(file_name)[1].lower()
        if ext:
            return ext

    mime = (getattr(file_obj, "mime_type", "") or "").lower()
    if mime == "application/pdf":
        return ".pdf"
    if mime.startswith("image/"):
        subtype = mime.split("/", 1)[1] if "/" in mime else "jpg"
        if subtype == "jpeg":
            subtype = "jpg"
        return f".{subtype}"
    return ""


async def _download_media(chat_id: Union[int, str], message_id: int) -> Tuple[Optional[object], str]:
    client = messaging_api.client
    if client is None:
        return None, "Telegram client is not initialized."

    try:
        entity = await client.get_entity(chat_id)
        msg = await client.get_messages(entity, ids=message_id)
        if isinstance(msg, list):
            msg = msg[0] if msg else None
        if not msg:
            return None, "Message not found."
        if not msg.media:
            return None, "No media in this message."

        suffix = _guess_media_suffix(msg)
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
        tmp_path = tmp.name
        tmp.close()
        path = await client.download_media(msg, file=tmp_path)
        if not path:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
            return None, "Failed to download media."

        return {"msg": msg, "path": path}, ""
    except Exception as e:
        return None, f"Failed to fetch media: {e}"


def _looks_like_pdf(path: str, msg) -> bool:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        return True
    mime = (getattr(getattr(msg, "file", None), "mime_type", "") or "").lower()
    return mime == "application/pdf"


def _looks_like_image(path: str, msg) -> bool:
    ext = os.path.splitext(path)[1].lower()
    if ext in {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}:
        return True
    mime = (getattr(getattr(msg, "file", None), "mime_type", "") or "").lower()
    return mime.startswith("image/")


def _extract_pdf_text_direct(pdf_path: str, max_pages: int) -> Tuple[str, str]:
    try:
        from pypdf import PdfReader
    except ImportError:
        return "", "pypdf_not_installed"
    except Exception as e:
        return "", f"pypdf_import_error: {e}"

    try:
        reader = PdfReader(pdf_path)
        page_count = len(reader.pages)
        limit = max(1, min(max_pages, page_count))
        parts = []
        for idx in range(limit):
            page = reader.pages[idx]
            text = (page.extract_text() or "").strip()
            if not text:
                continue
            parts.append(f"[Page {idx + 1}]\n{text}")
        return "\n\n".join(parts).strip(), ""
    except Exception as e:
        return "", f"pypdf_extract_error: {e}"


def _render_pdf_pages_to_images(pdf_path: str, max_pages: int) -> Tuple[List[str], str]:
    try:
        import fitz
    except ImportError:
        return [], "pymupdf_not_installed"
    except Exception as e:
        return [], f"pymupdf_import_error: {e}"

    image_paths: List[str] = []
    try:
        doc = fitz.open(pdf_path)
        limit = max(1, min(max_pages, doc.page_count))
        for idx in range(limit):
            page = doc.load_page(idx)
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=f"_page_{idx + 1}.png")
            tmp_path = tmp.name
            tmp.close()
            pix.save(tmp_path)
            image_paths.append(tmp_path)
        doc.close()
        return image_paths, ""
    except Exception as e:
        for path in image_paths:
            if os.path.exists(path):
                os.unlink(path)
        return [], f"pdf_render_error: {e}"


async def _ocr_with_mistral(image_path: str, language_hint: str) -> Tuple[str, str]:
    mistral_key = os.environ.get("MISTRAL_API_KEY")
    if not mistral_key:
        return "", "mistral_key_missing"

    try:
        with open(image_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        return "", f"image_read_error: {e}"

    data_url = f"data:image/png;base64,{encoded}"
    model = _mistral_ocr_model()
    payload_variants = [
        {
            "model": model,
            "document": {
                "type": "image_url",
                "image_url": {
                    "url": data_url,
                },
            },
        },
        {
            "model": model,
            "document": {
                "type": "image_url",
                "image_url": data_url,
            },
        },
        {
            "model": model,
            "document": {
                "type": "document_url",
                "document_url": data_url,
            },
        },
    ]

    try:
        last_error = "mistral_ocr_no_variant_succeeded"
        async with httpx.AsyncClient(timeout=90) as http_client:
            for payload in payload_variants:
                response = await http_client.post(
                    "https://api.mistral.ai/v1/ocr",
                    headers={"Authorization": f"Bearer {mistral_key}"},
                    json=payload,
                )
                if response.status_code != 200:
                    last_error = f"mistral_http_{response.status_code}"
                    continue

                data = response.json()
                pages = data.get("pages") or []
                page_markdowns = []
                for page in pages:
                    markdown = (page.get("markdown") or "").strip()
                    if markdown:
                        page_markdowns.append(markdown)

                if not page_markdowns:
                    last_error = "mistral_empty_output"
                    continue

                content = "\n\n".join(page_markdowns).strip()
                source_model = data.get("model") or model
                return content, f"mistral_ocr ({source_model})"
        return "", last_error
    except Exception as e:
        return "", f"mistral_error: {e}"


async def _ocr_with_groq(image_path: str, language_hint: str) -> Tuple[str, str]:
    groq_key = os.environ.get("GROQ_API_KEY")
    if not groq_key:
        return "", "groq_key_missing"

    try:
        with open(image_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        return "", f"image_read_error: {e}"

    prompt = (
        "Perform OCR and output the exact text from this image.\n"
        "Preserve line breaks. Do not summarize.\n"
        f"Language hint: {language_hint}."
    )

    try:
        async with httpx.AsyncClient(timeout=90) as http_client:
            response = await http_client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}"},
                json={
                    "model": "meta-llama/llama-4-maverick-17b-128e-instruct",
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": prompt},
                                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{encoded}"}},
                            ],
                        }
                    ],
                    "temperature": 0,
                    "max_tokens": 1800,
                },
            )
        if response.status_code != 200:
            return "", f"groq_http_{response.status_code}"
        data = response.json()
        content = (data.get("choices", [{}])[0].get("message", {}).get("content", "") or "").strip()
        if not content:
            return "", "groq_empty_output"
        return content, "groq_maverick"
    except Exception as e:
        return "", f"groq_error: {e}"


async def _ocr_image_file(image_path: str, language_hint: str) -> Tuple[str, str]:
    text, source = await _ocr_with_mistral(image_path, language_hint)
    if text:
        return text, source
    text, source = await _ocr_with_groq(image_path, language_hint)
    if text:
        return text, source
    return "", f"ocr_failed ({source})"


def _trim_output(text: str, max_chars: int = 12000) -> str:
    value = text.strip()
    if len(value) <= max_chars:
        return value
    return value[: max_chars - 15] + "\n\n...[truncated]"


async def _build_transcript(chat_id: Union[int, str], limit: int) -> Tuple[str, Optional[str]]:
    client = messaging_api.client
    if client is None:
        return "", "Telegram client is not initialized."

    try:
        entity = await client.get_entity(chat_id)
        messages = await client.get_messages(entity, limit=max(10, min(limit, 400)))
    except Exception as e:
        return "", f"Could not fetch chat history: {e}"

    rows: List[str] = []
    for msg in reversed(messages):
        text = (msg.message or "").strip()
        if not text:
            continue
        rows.append(f"[{msg.id}] {_sender_name(msg)}: {text}")

    if not rows:
        return "", "No text messages found in this range."

    transcript = "\n".join(rows)
    if len(transcript) > 18000:
        transcript = transcript[-18000:]
    return transcript, None


def _fallback_digest(transcript: str) -> str:
    lines = transcript.splitlines()
    preview = lines[-12:] if len(lines) > 12 else lines
    return "Digest fallback (LLM unavailable):\n\n" + "\n".join(preview)


async def create_chat_digest(
    chat_id: Union[int, str],
    limit: int = 120,
    language: str = "English",
) -> str:
    """Create a structured digest of a long chat history."""
    transcript, error = await _build_transcript(chat_id, limit)
    if error:
        return error

    llm = getattr(assistant_api, "openai_client", None)
    model = _model_name()
    if not llm or not model:
        return _fallback_digest(transcript)

    prompt = (
        "Create a high-signal chat digest with these sections:\n"
        "1) Executive Summary\n"
        "2) Key Facts\n"
        "3) Open Questions\n"
        "4) Recommended Next Steps\n\n"
        f"Write in {language}. Keep concise and concrete.\n\n"
        f"Transcript:\n{transcript}"
    )
    try:
        response = llm.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You create clean briefing documents."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.1,
            max_tokens=700,
        )
        content = (response.choices[0].message.content or "").strip()
        return content or _fallback_digest(transcript)
    except Exception as e:
        return f"Digest generation failed: {e}\n\n{_fallback_digest(transcript)}"


async def extract_decisions_from_chat(
    chat_id: Union[int, str],
    limit: int = 120,
    language: str = "English",
) -> str:
    """Extract explicit decisions and commitments from chat history."""
    transcript, error = await _build_transcript(chat_id, limit)
    if error:
        return error

    llm = getattr(assistant_api, "openai_client", None)
    model = _model_name()
    if not llm or not model:
        return "Decision extraction requires an active LLM model."

    prompt = (
        "Extract explicit decisions from this chat transcript.\n"
        "For each decision include:\n"
        "- Decision statement\n"
        "- Message reference [id]\n"
        "- Owner if identifiable\n"
        f"Language: {language}\n"
        "If no clear decisions exist, output exactly: No clear decisions found.\n\n"
        f"Transcript:\n{transcript}"
    )
    try:
        response = llm.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": "You extract auditable decisions from conversations."},
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            max_tokens=600,
        )
        content = (response.choices[0].message.content or "").strip()
        return content or "No clear decisions found."
    except Exception as e:
        return f"Decision extraction failed: {e}"


async def send_chat_digest_file(
    chat_id: Union[int, str],
    destination_chat_id: Union[int, str],
    limit: int = 120,
    language: str = "English",
    filename: str = "chat_digest.md",
) -> str:
    """Generate a chat digest and send it as a file to another chat."""
    digest = await create_chat_digest(chat_id=chat_id, limit=limit, language=language)
    return await send_file(
        chat_id=destination_chat_id,
        content=digest,
        filename=filename,
        caption="Chat Digest",
    )


async def extract_text_from_media(
    chat_id: Union[int, str],
    message_id: int,
    language_hint: str = "auto",
    max_pages: int = 5,
    force_vision: bool = False,
    send_as_file: bool = False,
    destination_chat_id: Union[int, str, None] = None,
    output_filename: str = "ocr_text.txt",
) -> str:
    """
    Extract text from an image or PDF.
    Pipeline:
    1) PDF direct extraction (pypdf) when possible.
    2) Mistral OCR (/v1/ocr) for scanned PDFs/images.
    3) Groq vision fallback if Mistral OCR fails.
    """
    payload, error = await _download_media(chat_id, message_id)
    if error:
        return error

    msg = payload["msg"]
    path = payload["path"]
    tmp_images: List[str] = []
    ocr_source = "unknown"

    try:
        if _looks_like_pdf(path, msg):
            direct_text = ""
            direct_reason = ""
            if not force_vision:
                direct_text, direct_reason = _extract_pdf_text_direct(path, max_pages=max_pages)

            if direct_text and len(direct_text.strip()) > 120:
                final_text = direct_text
                ocr_source = "pdf_text_layer"
            else:
                rendered, render_error = _render_pdf_pages_to_images(path, max_pages=max_pages)
                if render_error:
                    reason = direct_reason or "no_direct_text"
                    return (
                        "Could not OCR this PDF.\n"
                        f"Direct extraction: {reason}\n"
                        f"Page rendering: {render_error}\n"
                        "Install optional deps: pypdf and pymupdf."
                    )
                tmp_images = rendered

                page_outputs: List[str] = []
                for idx, image_path in enumerate(tmp_images, start=1):
                    text, source = await _ocr_image_file(image_path, language_hint=language_hint)
                    if not text:
                        return f"OCR failed for page {idx}: {source}"
                    ocr_source = source
                    page_outputs.append(f"[Page {idx}]\n{text.strip()}")
                final_text = "\n\n".join(page_outputs).strip()

        elif _looks_like_image(path, msg):
            text, source = await _ocr_image_file(path, language_hint=language_hint)
            if not text:
                return f"OCR failed for image: {source}"
            ocr_source = source
            final_text = text.strip()
        else:
            return (
                "Unsupported media type for OCR. Please reply to an image or PDF."
            )

        if not final_text:
            return "No text detected."

        final_text = _trim_output(final_text)

        if send_as_file:
            target = destination_chat_id if destination_chat_id is not None else chat_id
            send_result = await send_file(
                chat_id=target,
                content=final_text,
                filename=output_filename,
                caption="OCR Result",
            )
            return f"OCR complete via {ocr_source}.\n{send_result}"

        return f"OCR complete via {ocr_source}.\n\n{final_text}"
    finally:
        if os.path.exists(path):
            os.unlink(path)
        for image_path in tmp_images:
            if os.path.exists(image_path):
                os.unlink(image_path)


TOOL_FUNCTIONS = {
    "create_chat_digest": create_chat_digest,
    "extract_decisions_from_chat": extract_decisions_from_chat,
    "send_chat_digest_file": send_chat_digest_file,
    "extract_text_from_media": extract_text_from_media,
}

__all__ = [
    "create_chat_digest",
    "extract_decisions_from_chat",
    "send_chat_digest_file",
    "extract_text_from_media",
    "TOOL_FUNCTIONS",
]
