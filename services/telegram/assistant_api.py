#!/usr/bin/env python3
"""Pro tools for super-intelligent Telegram bot"""

import os
import sys
import json
import asyncio
import sqlite3
import subprocess
import tempfile
import html
import re
import inspect
from functools import wraps
from datetime import datetime, timedelta
from typing import Optional, Union, List, Callable, Tuple
import aiohttp
from bs4 import BeautifulSoup
from infrastructure.text.encoding import normalize_user_text

# Set from main.py at startup
client = None
openai_client = None
current_model_ref = None  # callable that returns CURRENT_MODEL
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

async def analyze_image_groq(
    chat_id: Union[int, str],
    message_id: int,
    prompt: str = "Describe this image in detail."
) -> str:
    """Analyze an image using Groq Llama-4 Maverick."""
    try:
        import base64
        import httpx
        import tempfile
        import os

        # Get Groq API key
        groq_key = os.environ.get("GROQ_API_KEY")
        if not groq_key:
            return "âŒ GROQ_API_KEY not set in .env"

        # Get the message
        entity = await client.get_entity(chat_id)
        msg = await client.get_messages(entity, ids=message_id)
        
        if not msg or not msg.media:
            return "âŒ No media found in this message."

        # Download image
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            file_path = f.name
        
        await client.download_media(msg, file=file_path)

        # Encode image to Base64 Data URL
        try:
            with open(file_path, "rb") as image_file:
                base64_image = base64.b64encode(image_file.read()).decode('utf-8')
                image_data_url = f"data:image/jpeg;base64,{base64_image}"
        finally:
            os.unlink(file_path) # Cleanup

        # Send to Groq API
        async with httpx.AsyncClient(timeout=60) as http_client:
            response = await http_client.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}"},
                json={
                    "model": "meta-llama/llama-4-maverick-17b-128e-instruct", # Using the Maverick model
                    "messages": [
                        {
                            "role": "user",
                            "content": [
                                {
                                    "type": "text",
                                    "text": prompt
                                },
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": image_data_url
                                    }
                                }
                            ]
                        }
                    ],
                    "temperature": 1,
                    "max_tokens": 1024,
                    "top_p": 1,
                },
            )

        if response.status_code != 200:
            return f"âŒ Groq Error {response.status_code}: {response.text}"

        result = response.json()
        content = result['choices'][0]['message']['content']
        
        return f"ðŸ‘ï¸ **Maverick Vision:**\n\n{content}"

    except Exception as e:
        return f"âŒ Analysis Error: {e}"
    
async def text_to_speech(
    chat_id: Union[int, str],
    text: str,
    voice: str = "autumn",
    reply_to_id: int = None
) -> str:
    """Generate speech from text using Groq TTS."""
    try:
        import httpx
        import tempfile
        import os

        groq_key = os.environ.get("GROQ_API_KEY")
        if not groq_key:
            return "âŒ GROQ_API_KEY not set in .env"

        if not text:
            return "âŒ No text provided"

        async with httpx.AsyncClient(timeout=30) as http_client:
            response = await http_client.post(
                "https://api.groq.com/openai/v1/audio/speech",
                headers={"Authorization": f"Bearer {groq_key}"},
                json={
                    "model": "canopylabs/orpheus-v1-english",
                    "voice": voice,
                    "response_format": "wav",
                    "input": text,
                },
            )

        if response.status_code != 200:
            return f"âŒ Groq TTS error: {response.status_code} â€” {response.text}"

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            f.write(response.content)
            tmp_path = f.name

        try:
            entity = await client.get_entity(chat_id)
            await client.send_file(
                entity,
                tmp_path,
                voice_note=True,
                reply_to=reply_to_id,
                caption=f"ðŸ—£ï¸ **TTS** ({voice})"
            )
            return "âœ… Voice note sent!"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    except Exception as e:
        return f"âŒ TTS Error: {e}"

async def text_to_speech_edge(
    chat_id: Union[int, str],
    text: str,
    voice: str = "en-US-AriaNeural",
    reply_to_id: int = None
) -> str:
    """Generate speech using Edge TTS (Free, no API key)."""
    try:
        import edge_tts
        import tempfile
        import os

        if not text:
            return "âŒ No text provided"

        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            tmp_path = f.name

        try:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(tmp_path)

            entity = await client.get_entity(chat_id)
            await client.send_file(
                entity,
                tmp_path,
                voice_note=True,
                reply_to=reply_to_id,
                caption=f"ðŸ—£ï¸ **Edge TTS** ({voice})"
            )
            return "âœ… Voice note sent!"
        finally:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)

    except ImportError:
        return "âŒ Install: pip install edge-tts"
    except Exception as e:
        return f"âŒ Edge TTS Error: {e}"

def _stt_chunk_threshold_bytes() -> int:
    raw = os.environ.get("STT_PROVIDER_MAX_MB", "20").strip()
    try:
        mb = max(4, min(200, int(raw)))
    except ValueError:
        mb = 20
    return mb * 1024 * 1024


def _stt_chunk_seconds() -> int:
    raw = os.environ.get("STT_CHUNK_SECONDS", "300").strip()
    try:
        seconds = max(30, min(1800, int(raw)))
    except ValueError:
        seconds = 300
    return seconds


def _looks_like_provider_size_error(status_code: int, body: str) -> bool:
    body_lower = (body or "").lower()
    if status_code == 413:
        return True
    markers = ("too large", "payload", "max file size", "file size", "request entity")
    return any(marker in body_lower for marker in markers)


def _split_audio_for_stt(path: str) -> Tuple[List[str], Optional[str]]:
    try:
        from pydub import AudioSegment
    except ImportError:
        return [], "Install pydub to enable automatic STT chunking."

    chunk_paths: List[str] = []
    try:
        audio = AudioSegment.from_file(path)
        chunk_ms = _stt_chunk_seconds() * 1000
        for index, start_ms in enumerate(range(0, len(audio), chunk_ms), start=1):
            part = audio[start_ms : start_ms + chunk_ms]
            with tempfile.NamedTemporaryFile(
                suffix=f"_stt_chunk_{index}.ogg",
                delete=False,
            ) as tmp_file:
                chunk_path = tmp_file.name
            part.export(chunk_path, format="ogg", codec="libopus")
            chunk_paths.append(chunk_path)
        return chunk_paths, None
    except Exception as e:
        for chunk_path in chunk_paths:
            if os.path.exists(chunk_path):
                os.unlink(chunk_path)
        return [], f"Chunking failed: {e}"


async def _transcribe_chunks(
    source_path: str,
    transcriber: Callable[[str], asyncio.Future],
) -> Tuple[str, int, Optional[str]]:
    chunk_paths, split_error = _split_audio_for_stt(source_path)
    if split_error:
        return "", 0, split_error
    if not chunk_paths:
        return "", 0, "Chunking produced no audio chunks."

    texts: List[str] = []
    try:
        for index, chunk_path in enumerate(chunk_paths, start=1):
            text, status_code, body = await transcriber(chunk_path)
            if not text:
                reason = body or "Unknown error"
                return "", len(chunk_paths), f"Chunk {index} failed ({status_code}): {reason}"
            texts.append(text.strip())
        return "\n\n".join(texts).strip(), len(chunk_paths), None
    finally:
        for chunk_path in chunk_paths:
            if os.path.exists(chunk_path):
                os.unlink(chunk_path)


async def _mistral_transcribe_file(
    path: str,
    mistral_key: str,
    language: Optional[str],
) -> Tuple[str, int, str]:
    import httpx

    async with httpx.AsyncClient(timeout=90) as http_client:
        with open(path, "rb") as audio_file:
            files = {"file": ("voice.ogg", audio_file, "audio/ogg")}
            data = {"model": "voxtral-mini-latest"}
            if language:
                data["language"] = language.split("-")[0]
            response = await http_client.post(
                "https://api.mistral.ai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {mistral_key}"},
                files=files,
                data=data,
            )

    if response.status_code != 200:
        return "", response.status_code, response.text
    result = response.json()
    text = (result.get("text") or "").strip()
    if not text:
        return "", response.status_code, "Empty transcription output."
    return text, response.status_code, ""


async def _groq_transcribe_file(path: str, groq_key: str) -> Tuple[str, int, str]:
    import httpx

    async with httpx.AsyncClient(timeout=90) as http_client:
        with open(path, "rb") as audio_file:
            response = await http_client.post(
                "https://api.groq.com/openai/v1/audio/transcriptions",
                headers={"Authorization": f"Bearer {groq_key}"},
                files={"file": ("voice.ogg", audio_file, "audio/ogg")},
                data={"model": "whisper-large-v3"},
            )

    if response.status_code != 200:
        return "", response.status_code, response.text
    result = response.json()
    text = (result.get("text") or "").strip()
    if not text:
        return "", response.status_code, "No speech detected in audio."
    return text, response.status_code, ""


async def transcribe_voice_mistral(
    chat_id: Union[int, str],
    message_id: int,
    language: str = None
) -> str:
    """Transcribe voice/audio using Mistral Voxtral (Mini), with auto chunking."""
    try:
        mistral_key = os.environ.get("MISTRAL_API_KEY")
        if not mistral_key:
            return "[error] MISTRAL_API_KEY not set in .env"

        entity = await client.get_entity(chat_id)
        msg = await client.get_messages(entity, ids=message_id)
        if isinstance(msg, list):
            msg = msg[0] if msg else None
        if not msg or not msg.media:
            return "[error] No media in this message"

        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp_file:
            path = tmp_file.name
        await client.download_media(msg, file=path)

        try:
            force_chunk = os.path.getsize(path) > _stt_chunk_threshold_bytes()
            text = ""
            status_code = 0
            response_body = ""

            if not force_chunk:
                text, status_code, response_body = await _mistral_transcribe_file(
                    path, mistral_key, language
                )
                if text:
                    return f"STT Mistral Voxtral:\n\n```\n{text}\n```"

            if force_chunk or _looks_like_provider_size_error(status_code, response_body):
                chunked_text, chunk_count, chunk_error = await _transcribe_chunks(
                    path,
                    lambda chunk_path: _mistral_transcribe_file(chunk_path, mistral_key, language),
                )
                if chunked_text:
                    return (
                        f"STT Mistral Voxtral (chunked {chunk_count} parts):\n\n"
                        f"```\n{chunked_text}\n```"
                    )
                if chunk_error:
                    return f"[error] Mistral chunking failed: {chunk_error}"

            if status_code:
                return f"[error] Mistral API error: {status_code} - {response_body}"
            return "[error] Mistral transcription failed."
        finally:
            if os.path.exists(path):
                os.unlink(path)
    except Exception as e:
        return f"[error] Mistral error: {e}"

async def transcribe_voice_google(
    chat_id: Union[int, str],
    message_id: int,
    language: str = "fa-IR"
) -> str:
    """Transcribe voice/audio using Google Speech Recognition (FREE)."""
    try:
        import tempfile
        import subprocess
        import speech_recognition as sr

        # Get the message
        entity = await client.get_entity(chat_id)
        msg = await client.get_messages(entity, ids=message_id)
        if isinstance(msg, list):
            msg = msg[0] if msg else None

        if not msg or not msg.media:
            return "âŒ No media in this message"

        # Check if it's voice/audio
        from telethon.tl.types import DocumentAttributeAudio

        is_voice = False
        if hasattr(msg.media, 'document') and msg.media.document:
            for attr in msg.media.document.attributes:
                if isinstance(attr, DocumentAttributeAudio):
                    is_voice = True
                    break

        if not is_voice:
            return "âŒ This message is not a voice/audio message"

        # Download voice as .ogg
        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp_ogg:
            ogg_path = tmp_ogg.name

        await client.download_media(msg, file=ogg_path)

        if not os.path.exists(ogg_path):
            return "âŒ Failed to download voice message"

        wav_path = None
        try:
            # Convert OGG to WAV (SpeechRecognition needs WAV)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp_wav:
                wav_path = tmp_wav.name

            subprocess.run(
                ["ffmpeg", "-y", "-i", ogg_path, "-ar", "16000", "-ac", "1", wav_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
            )

            # Use SpeechRecognition
            recognizer = sr.Recognizer()
            with sr.AudioFile(wav_path) as source:
                audio = recognizer.record(source)

            # Transcribe with Google (FREE)
            text = recognizer.recognize_google(audio, language=language)

            if not text:
                return "âŒ No speech detected in audio"

            return f"ðŸŽ¤ **Google STT** ({language}):\n\n```\n{text}\n```"

        except sr.UnknownValueError:
            return "âŒ Could not understand audio"
        except sr.RequestError as e:
            return f"âŒ Google API error: {e}"
        finally:
            if os.path.exists(ogg_path):
                os.unlink(ogg_path)
            if wav_path and os.path.exists(wav_path):
                os.unlink(wav_path)

    except ImportError:
        return "âŒ Install: pip install SpeechRecognition pydub"
    except FileNotFoundError:
        return "âŒ ffmpeg not installed"
    except Exception as e:
        return f"âŒ Error: {e}"
    
async def transcribe_voice(chat_id: Union[int, str], message_id: int) -> str:
    """Transcribe a voice/audio message using Groq Whisper, with auto chunking."""
    try:
        entity = await client.get_entity(chat_id)
        msg = await client.get_messages(entity, ids=message_id)
        if isinstance(msg, list):
            msg = msg[0] if msg else None

        if not msg or not msg.media:
            return "[error] No media in this message"

        from telethon.tl.types import DocumentAttributeAudio

        is_voice = False
        if hasattr(msg.media, "document") and msg.media.document:
            for attr in msg.media.document.attributes:
                if isinstance(attr, DocumentAttributeAudio):
                    is_voice = True
                    break

        if not is_voice:
            return "[error] This message is not a voice/audio message"

        with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as tmp_file:
            path = tmp_file.name

        await client.download_media(msg, file=path)

        if not os.path.exists(path):
            return "[error] Failed to download voice message"

        try:
            groq_key = os.environ.get("GROQ_API_KEY")
            if not groq_key:
                return "[error] GROQ_API_KEY not set in .env"

            force_chunk = os.path.getsize(path) > _stt_chunk_threshold_bytes()
            text = ""
            status_code = 0
            response_body = ""

            if not force_chunk:
                text, status_code, response_body = await _groq_transcribe_file(path, groq_key)
                if text:
                    return f"STT Groq Whisper:\n\n```\n{text}\n```"

            if force_chunk or _looks_like_provider_size_error(status_code, response_body):
                chunked_text, chunk_count, chunk_error = await _transcribe_chunks(
                    path,
                    lambda chunk_path: _groq_transcribe_file(chunk_path, groq_key),
                )
                if chunked_text:
                    return (
                        f"STT Groq Whisper (chunked {chunk_count} parts):\n\n"
                        f"```\n{chunked_text}\n```"
                    )
                if chunk_error:
                    return f"[error] Whisper chunking failed: {chunk_error}"

            if status_code:
                return f"[error] Whisper API error: {status_code} - {response_body}"
            return "[error] Whisper transcription failed."
        finally:
            if os.path.exists(path):
                os.unlink(path)

    except Exception as e:
        return f"[error] Transcription error: {e}"

async def quick_search(query: str, num_results: int = 3) -> str:
    """Fast web search - titles + URLs only."""
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        loop = asyncio.get_event_loop()

        def _search():
            with DDGS() as ddgs:
                return list(ddgs.text(query, max_results=num_results))

        results = await loop.run_in_executor(None, _search)

        if not results:
            return f"No results for '{query}'"

        lines = [f"ðŸ” **{query}**\n"]
        for i, r in enumerate(results, 1):
            lines.append(f"{i}. **{r['title']}**\n   {r['href']}\n")

        return "\n".join(lines)

    except ImportError:
        return "Install: pip install ddgs"
    except Exception as e:
        return f"Search error: {e}"


async def fetch_webpage(url: str, max_chars: int = 4000) -> str:
    """Fetch URL and return clean readable text."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                timeout=aiohttp.ClientTimeout(total=15),
                headers={"User-Agent": "Mozilla/5.0 (compatible; TelegramBot/1.0)"},
                ssl=False,
            ) as resp:
                if resp.status != 200:
                    return f"HTTP {resp.status} for {url}"
                html = await resp.text()

        soup = BeautifulSoup(html, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript"]):
            tag.decompose()

        title = soup.title.string.strip() if soup.title and soup.title.string else "No title"
        text = soup.get_text(separator="\n", strip=True)
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        text = "\n".join(lines)

        if len(text) > max_chars:
            text = text[:max_chars] + "\n\n...[truncated]"

        return f"ðŸ“„ **{title}**\n\n{text}"

    except Exception as e:
        return f"Fetch error: {e}"


async def http_request(url: str, method: str = "GET", headers: dict = None, body: str = None) -> str:
    """Make HTTP request to any URL/API."""
    try:
        async with aiohttp.ClientSession() as session:
            kwargs = {
                "timeout": aiohttp.ClientTimeout(total=20),
                "headers": headers or {},
                "ssl": False,
            }
            if body and method.upper() in ("POST", "PUT", "PATCH"):
                try:
                    kwargs["json"] = json.loads(body)
                except (json.JSONDecodeError, TypeError):
                    kwargs["data"] = body

            async with session.request(method.upper(), url, **kwargs) as resp:
                status = resp.status
                ct = resp.content_type or ""
                if "json" in ct:
                    data = await resp.json()
                    body_text = json.dumps(data, indent=2, ensure_ascii=False)
                else:
                    body_text = await resp.text()

                if len(body_text) > 3500:
                    body_text = body_text[:3500] + "\nâ€¦[truncated]"

                return f"ðŸŒ **{method.upper()}** `{status}`\n\n```\n{body_text}\n```"

    except Exception as e:
        return f"HTTP error: {e}"
        
async def search_and_send_images(
    chat_id: Union[int, str],
    query: str,
    num_images: int = 1
) -> str:
    """Search for images and send them directly to chat."""
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS
        import tempfile
        import aiohttp

        num_images = min(num_images, 5)

        loop = asyncio.get_event_loop()
        def _search():
            with DDGS() as ddgs:
                return list(ddgs.images(query, max_results=num_images))

        results = await loop.run_in_executor(None, _search)

        if not results:
            return f"No images found for '{query}'"

        entity = await client.get_entity(chat_id)
        sent = 0
        sent_message_ids = []

        async with aiohttp.ClientSession() as session:
            for img in results:
                try:
                    async with session.get(
                        img['image'],
                        timeout=aiohttp.ClientTimeout(total=10),
                        headers={"User-Agent": "Mozilla/5.0"}
                    ) as resp:
                        if resp.status != 200:
                            continue

                        ext = os.path.splitext(img['image'])[1] or '.jpg'
                        with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as f:
                            f.write(await resp.read())
                            tmp = f.name

                        try:
                            sent_msg = await client.send_file(
                                entity,
                                tmp,
                                caption=f"ðŸ” {img['title']}"
                            )
                            sent += 1
                            sent_message_ids.append(sent_msg.id)
                        finally:
                            os.unlink(tmp)

                except Exception:
                    continue

        # Logic: Only explicitly mention IDs if it might be for a follow-up task.
        # Otherwise, keep it simple so AI doesn't get confused.
        
        if sent_message_ids:
            ids_str = ", ".join(str(mid) for mid in sent_message_ids)
            return f"SUCCESS: I have successfully sent {sent} image(s) of '{query}' to the chat. (Internal IDs: {ids_str})"

        return f"SUCCESS: Sent {sent} image(s) for '{query}'."

    except Exception as e:
        return f"Error: {e}"
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  3-7. PERSISTENT MEMORY / BRAIN
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
MEMORY_DB = os.path.join(PROJECT_ROOT, "bot_memory.db")

def _init_memory_db():
    conn = sqlite3.connect(MEMORY_DB)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            key TEXT UNIQUE NOT NULL,
            content TEXT NOT NULL,
            category TEXT DEFAULT 'general',
            created_at TEXT DEFAULT (datetime('now','localtime')),
            updated_at TEXT DEFAULT (datetime('now','localtime'))
        )
    """)
    conn.commit()
    conn.close()

_init_memory_db()


async def save_memory(key: str, content: str, category: str = "general") -> str:
    """Save or update a persistent memory/note."""
    try:
        conn = sqlite3.connect(MEMORY_DB)
        existing = conn.execute("SELECT id FROM memories WHERE key=?", (key,)).fetchone()
        now = datetime.now().isoformat()
        if existing:
            conn.execute(
                "UPDATE memories SET content=?, category=?, updated_at=? WHERE key=?",
                (content, category, now, key),
            )
            action = "Updated"
        else:
            conn.execute(
                "INSERT INTO memories (key,content,category,created_at,updated_at) VALUES (?,?,?,?,?)",
                (key, content, category, now, now),
            )
            action = "Saved"
        conn.commit()
        conn.close()
        return f"ðŸ’¾ {action} memory: **{key}** [{category}]"
    except Exception as e:
        return f"Error saving memory: {e}"


async def recall_memory(key: str) -> str:
    """Recall a memory by exact or partial key match."""
    try:
        conn = sqlite3.connect(MEMORY_DB)
        rows = conn.execute(
            "SELECT key,content,category,created_at,updated_at FROM memories WHERE key LIKE ? ORDER BY updated_at DESC",
            (f"%{key}%",),
        ).fetchall()
        conn.close()
        if not rows:
            return f"No memory matching '{key}'"
        lines = []
        for r in rows:
            lines.append(f"ðŸ§  **{r[0]}** [{r[2]}]\n{r[1]}\n_Created: {r[3]} | Updated: {r[4]}_\n")
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {e}"


async def list_memories(category: str = None) -> str:
    """List all saved memories, optionally filtered by category."""
    try:
        conn = sqlite3.connect(MEMORY_DB)
        if category:
            rows = conn.execute(
                "SELECT key,content,category,updated_at FROM memories WHERE category=? ORDER BY updated_at DESC",
                (category,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT key,content,category,updated_at FROM memories ORDER BY updated_at DESC"
            ).fetchall()
        conn.close()
        if not rows:
            return "No memories saved." + (f" (category: {category})" if category else "")
        lines = [f"ðŸ§  **Memories** ({len(rows)}):\n"]
        for r in rows:
            preview = r[1][:80] + "â€¦" if len(r[1]) > 80 else r[1]
            lines.append(f"â€¢ **{r[0]}** [{r[2]}] â€” {preview}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {e}"


async def search_memories(query: str) -> str:
    """Full-text search across all memory keys and contents."""
    try:
        conn = sqlite3.connect(MEMORY_DB)
        rows = conn.execute(
            "SELECT key,content,category FROM memories WHERE key LIKE ? OR content LIKE ? ORDER BY updated_at DESC",
            (f"%{query}%", f"%{query}%"),
        ).fetchall()
        conn.close()
        if not rows:
            return f"No memories matching '{query}'"
        lines = [f"ðŸ” Found {len(rows)} memories:\n"]
        for r in rows:
            preview = r[1][:100] + "â€¦" if len(r[1]) > 100 else r[1]
            lines.append(f"â€¢ **{r[0]}** [{r[2]}]: {preview}")
        return "\n".join(lines)
    except Exception as e:
        return f"Error: {e}"


async def delete_memory(key: str) -> str:
    """Delete a memory by exact key."""
    try:
        conn = sqlite3.connect(MEMORY_DB)
        cur = conn.execute("DELETE FROM memories WHERE key=?", (key,))
        conn.commit()
        deleted = cur.rowcount
        conn.close()
        return f"ðŸ—‘ï¸ Deleted memory '{key}'" if deleted else f"Memory '{key}' not found"
    except Exception as e:
        return f"Error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  8. SUMMARIZE CHAT with AI
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def summarize_chat(chat_id: Union[int, str], limit: int = 50, language: str = "same as chat") -> str:
    """Summarize recent chat messages using the current AI model."""
    try:
        entity = await client.get_entity(chat_id)
        messages = await client.get_messages(entity, limit=limit)
        if not messages:
            return "No messages to summarize."

        chat_lines = []
        for msg in reversed(messages):
            if not msg.text:
                continue
            sender = "Unknown"
            if msg.sender:
                sender = getattr(msg.sender, "first_name", "") or getattr(msg.sender, "username", "") or str(msg.sender_id)
            chat_lines.append(f"[{msg.date.strftime('%H:%M')}] {sender}: {msg.text}")

        if not chat_lines:
            return "No text messages to summarize."

        conversation_text = "\n".join(chat_lines[-60:])
        lang_note = "" if language == "same as chat" else f" Write the summary in {language}."

        resp = openai_client.chat.completions.create(
            model=current_model_ref(),
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Summarize this Telegram chat concisely. "
                        "Highlight: key topics, decisions, questions, action items, and mood/tone."
                        f"{lang_note}"
                    ),
                },
                {"role": "user", "content": conversation_text},
            ],
            max_tokens=600,
        )
        summary = resp.choices[0].message.content
        return f"ðŸ“‹ **Chat Summary** ({len(chat_lines)} messages, last {limit} fetched):\n\n{summary}"
    except Exception as e:
        return f"Error summarizing: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  9. TRANSLATE TEXT (free, no key)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def translate_text(text: str, target_lang: str = "en", source_lang: str = "auto") -> str:
    """Translate text with reliable auto-detection and clean fallback behavior."""
    try:
        text = (text or "").strip()
        if not text:
            return "[error] No text provided."

        target = (target_lang or "en").strip().lower()
        source = (source_lang or "auto").strip().lower()

        lang_re = re.compile(r"^[a-z]{2,3}(?:-[a-z]{2,4})?$")
        if not lang_re.fullmatch(target):
            return f"[error] Invalid target language: {target_lang}"
        if source != "auto" and not lang_re.fullmatch(source):
            return f"[error] Invalid source language: {source_lang}"

        translated = None
        detected_source = source

        async with aiohttp.ClientSession() as session:
            # First attempt: Google public endpoint supports sl=auto.
            g_params = {
                "client": "gtx",
                "sl": source if source != "auto" else "auto",
                "tl": target,
                "dt": "t",
                "q": text[:5000],
            }
            async with session.get(
                "https://translate.googleapis.com/translate_a/single",
                params=g_params,
                timeout=aiohttp.ClientTimeout(total=12),
            ) as resp:
                if resp.status == 200:
                    raw = await resp.text()
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        payload = None
                    if (
                        isinstance(payload, list)
                        and payload
                        and isinstance(payload[0], list)
                    ):
                        parts = []
                        for row in payload[0]:
                            if isinstance(row, list) and row:
                                part = row[0] or ""
                                parts.append(part)
                        candidate = "".join(parts).strip()
                        if candidate:
                            translated = html.unescape(candidate)
                            if len(payload) > 2 and isinstance(payload[2], str) and payload[2]:
                                detected_source = payload[2].lower()

            # Fallback: MyMemory (source=auto is unreliable there, so we degrade to en).
            if not translated:
                mm_source = source if source != "auto" else "en"
                params = {"q": text[:5000], "langpair": f"{mm_source}|{target}"}
                async with session.get(
                    "https://api.mymemory.translated.net/get",
                    params=params,
                    timeout=aiohttp.ClientTimeout(total=10),
                ) as resp:
                    if resp.status != 200:
                        return f"[error] Translation API HTTP {resp.status}"
                    data = await resp.json()

                candidate = (
                    data.get("responseData", {}).get("translatedText", "") if isinstance(data, dict) else ""
                )
                candidate = html.unescape(str(candidate)).strip()
                if not candidate or "INVALID SOURCE LANGUAGE" in candidate.upper():
                    return "[error] Translation service could not process this request."
                translated = candidate
                if source == "auto":
                    detected_source = "auto"

        return f"Translation ({detected_source} -> {target}):\n\n{translated}"
    except Exception as e:
        return f"[error] Translation failed: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  10. RUN PYTHON CODE (sandboxed subprocess)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def run_code(code: str, timeout_seconds: int = 10) -> str:
    """Execute Python code in a restricted subprocess."""
    try:
        # Block dangerous operations
        dangerous = [
            'import os', 'import sys', 'import subprocess',
            'import shutil', 'open(', 'exec(', 'eval(',
            '__import__', 'os.system', 'os.remove', 'os.unlink',
            'rmdir', 'rmtree', '.env', 'environ',
            'import socket', 'import requests', 'import urllib',
        ]
        
        code_lower = code.lower()
        for d in dangerous:
            if d.lower() in code_lower:
                return f"â›” Blocked: `{d}` is not allowed for security reasons."
        
        with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
            f.write(code)
            f.flush()
            tmp = f.name

        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, tmp,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=tempfile.gettempdir(),
            )
            stdout, stderr = await asyncio.wait_for(
                proc.communicate(), timeout=timeout_seconds
            )
            stdout_s = stdout.decode(errors="replace")[:2000]
            stderr_s = stderr.decode(errors="replace")[:1000]

            parts = ["ðŸ **Code Execution:**\n"]
            if stdout_s.strip():
                parts.append(f"**Output:**\n```\n{stdout_s}\n```")
            if stderr_s.strip():
                parts.append(f"**Stderr:**\n```\n{stderr_s}\n```")
            if not stdout_s.strip() and not stderr_s.strip():
                parts.append("âœ… Executed successfully (no output)")
            return "\n".join(parts)
        finally:
            os.unlink(tmp)
    
    except asyncio.TimeoutError:
        return f"â±ï¸ Timed out after {timeout_seconds}s"
    except Exception as e:
        return f"Execution error: {e}"

# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  11. HTTP REQUEST â€” call any API
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def http_request(url: str, method: str = "GET", headers: dict = None, body: str = None) -> str:
    """Make an HTTP request to any URL/API and return the response."""
    try:
        async with aiohttp.ClientSession() as session:
            kwargs = {
                "timeout": aiohttp.ClientTimeout(total=20),
                "headers": headers or {},
                "ssl": False,
            }
            if body and method.upper() in ("POST", "PUT", "PATCH"):
                try:
                    kwargs["json"] = json.loads(body)
                except (json.JSONDecodeError, TypeError):
                    kwargs["data"] = body

            async with session.request(method.upper(), url, **kwargs) as resp:
                status = resp.status
                ct = resp.content_type or ""
                if "json" in ct:
                    data = await resp.json()
                    body_text = json.dumps(data, indent=2, ensure_ascii=False)
                else:
                    body_text = await resp.text()

                if len(body_text) > 3500:
                    body_text = body_text[:3500] + "\nâ€¦[truncated]"
                return f"ðŸŒ **{method.upper()} {url}** â†’ `{status}`\n\n```\n{body_text}\n```"
    except Exception as e:
        return f"HTTP error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  12. WEATHER (wttr.in â€” free, no key)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def get_weather(city: str) -> str:
    """Get current weather and 3-day forecast for any city."""
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"https://wttr.in/{city}?format=j1",
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                if resp.status != 200:
                    return f"Weather API HTTP {resp.status}"
                data = await resp.json()

        cur = data["current_condition"][0]
        area = data["nearest_area"][0]
        city_name = area["areaName"][0]["value"]
        country = area["country"][0]["value"]

        result = f"ðŸŒ¤ï¸ **Weather â€” {city_name}, {country}**\n\n"
        result += f"ðŸŒ¡ï¸ Temp: {cur['temp_C']}Â°C / {cur['temp_F']}Â°F\n"
        result += f"ðŸ¤” Feels like: {cur['FeelsLikeC']}Â°C\n"
        result += f"ðŸ“ {cur['weatherDesc'][0]['value']}\n"
        result += f"ðŸ’¨ Wind: {cur['windspeedKmph']} km/h {cur['winddir16Point']}\n"
        result += f"ðŸ’§ Humidity: {cur['humidity']}%\n"
        result += f"â˜ï¸ Cloud: {cur['cloudcover']}%\n"
        result += f"ðŸ‘ï¸ Visibility: {cur['visibility']} km\n"
        result += f"ðŸŒ§ï¸ Precipitation: {cur['precipMM']} mm\n"

        # 3-day forecast
        forecasts = data.get("weather", [])[:3]
        if forecasts:
            result += "\nðŸ“… **Forecast:**\n"
            for day in forecasts:
                result += f"  {day['date']}: {day['mintempC']}â€“{day['maxtempC']}Â°C, {day['hourly'][4]['weatherDesc'][0]['value']}\n"

        return result
    except Exception as e:
        return f"Weather error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  13. CREATE POLL
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def create_poll(
    chat_id: Union[int, str],
    question: str,
    options: list,
    is_anonymous: bool = True,
    multiple_choice: bool = False,
) -> str:
    """Create a poll in any chat/group."""
    try:
        from telethon.tl.types import Poll, PollAnswer, InputMediaPoll

        entity = await client.get_entity(chat_id)
        answers = [PollAnswer(text=opt, option=bytes([i])) for i, opt in enumerate(options)]

        poll = Poll(
            id=int.from_bytes(os.urandom(8), "big"),
            question=question,
            answers=answers,
            public_voters=not is_anonymous,
            multiple_choice=multiple_choice,
        )
        await client.send_message(entity, file=InputMediaPoll(poll=poll))
        return f"ðŸ“Š Poll created: '{question}' with {len(options)} options"
    except Exception as e:
        return f"Poll error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  14. CHAT STATISTICS / ANALYTICS
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def get_chat_statistics(chat_id: Union[int, str], days: int = 7) -> str:
    """Analyze chat activity: top senders, peak hours, media ratio, etc."""
    try:
        entity = await client.get_entity(chat_id)
        since = datetime.now() - timedelta(days=days)
        messages = await client.get_messages(entity, limit=1000)

        msgs = [m for m in messages if m.date and m.date.replace(tzinfo=None) >= since]
        if not msgs:
            return f"No messages in last {days} days."

        total = len(msgs)
        senders = {}
        media_count = 0
        links = 0
        hourly = {}
        daily = {}
        total_chars = 0

        for m in msgs:
            # Sender
            sid = m.sender_id or 0
            sname = "Unknown"
            if m.sender:
                sname = getattr(m.sender, "first_name", "") or getattr(m.sender, "username", "") or str(sid)
            senders[sname] = senders.get(sname, 0) + 1

            if m.media:
                media_count += 1
            if m.text:
                total_chars += len(m.text)
                if "http://" in m.text or "https://" in m.text:
                    links += 1
            h = m.date.hour
            hourly[h] = hourly.get(h, 0) + 1
            d = m.date.strftime("%a")
            daily[d] = daily.get(d, 0) + 1

        top = sorted(senders.items(), key=lambda x: x[1], reverse=True)[:10]
        peak_h = max(hourly, key=hourly.get) if hourly else 0
        peak_d = max(daily, key=daily.get) if daily else "N/A"

        r = f"ðŸ“Š **Chat Stats** (last {days} days)\n\n"
        r += f"ðŸ“ Messages: {total}\n"
        r += f"ðŸ“¸ Media: {media_count} ({media_count*100//max(total,1)}%)\n"
        r += f"ðŸ”— Links: {links}\n"
        r += f"ðŸ“ Avg length: {total_chars//max(total,1)} chars\n"
        r += f"ðŸ“ˆ Avg/day: {total/max(days,1):.1f}\n"
        r += f"â° Peak hour: {peak_h}:00\n"
        r += f"ðŸ“… Peak day: {peak_d}\n\n"
        r += "ðŸ‘¥ **Top Senders:**\n"
        for name, count in top:
            pct = count * 100 // total
            bar = "â–ˆ" * (pct // 5) + "â–‘" * (20 - pct // 5)
            r += f"  {name}: {count} ({pct}%) {bar}\n"
        return r
    except Exception as e:
        return f"Stats error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  15. CREATE GROUP / SUPERGROUP
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def create_group(
    title: str,
    users: list = None,
    about: str = "",
    is_supergroup: bool = False,
) -> str:
    """Create a new Telegram group or supergroup/megagroup."""
    try:
        from telethon.tl import functions

        if is_supergroup:
            result = await client(
                functions.channels.CreateChannelRequest(title=title, about=about or "", megagroup=True)
            )
            chat = result.chats[0]
            if users:
                for u in users:
                    try:
                        ue = await client.get_entity(u)
                        await client(functions.channels.InviteToChannelRequest(channel=chat, users=[ue]))
                    except Exception:
                        pass
            return f"âœ… Created supergroup **{title}** (ID: `-100{chat.id}`)"
        else:
            user_entities = []
            for u in (users or []):
                try:
                    user_entities.append(await client.get_entity(u))
                except Exception:
                    pass
            if not user_entities:
                me = await client.get_me()
                user_entities = [me]
            await client(functions.messages.CreateChatRequest(title=title, users=user_entities))
            return f"âœ… Created group **{title}**"
    except Exception as e:
        return f"Error creating group: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  16. BULK FORWARD MESSAGES
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def bulk_forward_messages(
    from_chat_id: Union[int, str],
    to_chat_id: Union[int, str],
    message_ids: list = None,
    limit: int = 10,
    keyword: str = None,
) -> str:
    """Forward multiple messages between chats, optionally filtered by keyword."""
    try:
        from_e = await client.get_entity(from_chat_id)
        to_e = await client.get_entity(to_chat_id)

        if message_ids:
            msgs = await client.get_messages(from_e, ids=message_ids)
        else:
            msgs = await client.get_messages(from_e, limit=limit)

        if keyword:
            kws = [k.lower() for k in keyword.split("+")]
            msgs = [m for m in msgs if m.text and any(k in m.text.lower() for k in kws)]

        if not msgs:
            return "No matching messages to forward."

        msgs = sorted(msgs, key=lambda m: m.id)
        count = 0
        for m in msgs:
            if m.text or m.media:
                await client.forward_messages(to_e, m)
                count += 1
        return f"ðŸ“¤ Forwarded {count} messages â†’ {to_chat_id}"
    except Exception as e:
        return f"Error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  17. DOWNLOAD MEDIA & RE-SEND
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def download_and_send_media(
    from_chat_id: Union[int, str],
    message_id: int,
    to_chat_id: Union[int, str],
    caption: str = None,
) -> str:
    """Download media from a message and send it to another chat (bypasses forward restrictions)."""
    try:
        from_e = await client.get_entity(from_chat_id)
        to_e = await client.get_entity(to_chat_id)

        msg = await client.get_messages(from_e, ids=message_id)
        if isinstance(msg, list):
            msg = msg[0] if msg else None
        if not msg or not msg.media:
            return "No media in this message."

        path = await client.download_media(msg, file=tempfile.gettempdir())
        if not path:
            return "Download failed."

        try:
            sent = await client.send_file(to_e, path, caption=caption or msg.text or "")
            sent_msg = sent[0] if isinstance(sent, list) and sent else sent
            sent_id = getattr(sent_msg, "id", None)
            resolved_to_chat_id = getattr(to_e, "id", to_chat_id)
            resolved_from_chat_id = getattr(from_e, "id", from_chat_id)
            if sent_id is not None:
                return (
                    "Media re-sent successfully. "
                    f"chat_id={resolved_to_chat_id}, message_id={sent_id}, "
                    f"source_chat_id={resolved_from_chat_id}, source_message_id={message_id}."
                )
            return (
                "Media re-sent successfully. "
                f"chat_id={resolved_to_chat_id}, source_chat_id={resolved_from_chat_id}, "
                f"source_message_id={message_id}."
            )
        finally:
            if os.path.exists(path):
                os.unlink(path)
    except Exception as e:
        return f"Error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  18. SEND FILE â€” create text/code/json file & send
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def send_file(
    chat_id: Union[int, str],
    content: str,
    filename: str = "output.txt",
    caption: str = "",
) -> str:
    """Create a file with given content and send it as a document."""
    try:
        entity = await client.get_entity(chat_id)
        ext = os.path.splitext(filename)[1] or ".txt"

        with tempfile.NamedTemporaryFile(mode="w", suffix=ext, delete=False, encoding="utf-8") as f:
            f.write(content)
            tmp = f.name

        try:
            sent = await client.send_file(
                entity,
                tmp,
                caption=caption or filename,
                force_document=True,
                attributes=[],
            )
            sent_msg = sent[0] if isinstance(sent, list) and sent else sent
            sent_id = getattr(sent_msg, "id", None)
            resolved_chat_id = getattr(entity, "id", chat_id)
            if sent_id is not None:
                return (
                    f"Sent file '{filename}'. "
                    f"chat_id={resolved_chat_id}, message_id={sent_id}."
                )
            return f"Sent file '{filename}' to chat_id={resolved_chat_id}."
        finally:
            os.unlink(tmp)
    except Exception as e:
        return f"Error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  19. EXPORT CHAT TO FILE
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def export_chat_to_file(
    chat_id: Union[int, str], limit: int = 200, send_to: Union[int, str] = None
) -> str:
    """Export recent chat history to a text file and send it."""
    try:
        entity = await client.get_entity(chat_id)
        messages = await client.get_messages(entity, limit=limit)

        if not messages:
            return "No messages to export."

        lines = []
        for msg in reversed(messages):
            sender = "Unknown"
            if msg.sender:
                sender = getattr(msg.sender, "first_name", "") or getattr(msg.sender, "username", "") or str(msg.sender_id)
            date_str = msg.date.strftime("%Y-%m-%d %H:%M:%S") if msg.date else ""
            text = msg.text or "[media]"
            lines.append(f"[{date_str}] {sender}: {text}")

        content = "\n".join(lines)
        dest = send_to or chat_id
        dest_entity = await client.get_entity(dest)
        title = getattr(entity, "title", getattr(entity, "first_name", str(chat_id)))

        with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(content)
            tmp = f.name

        try:
            await client.send_file(
                dest_entity, tmp,
                caption=f"ðŸ“‹ Chat export: {title} ({len(messages)} messages)",
                force_document=True,
            )
            return f"ðŸ“‹ Exported {len(messages)} messages from **{title}**"
        finally:
            os.unlink(tmp)
    except Exception as e:
        return f"Export error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  20. BAN USER
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def ban_user(chat_id: Union[int, str], user_id: Union[int, str]) -> str:
    """Ban/kick a user from a group or channel."""
    try:
        from telethon.tl import functions, types
        entity = await client.get_entity(chat_id)
        user = await client.get_entity(user_id)

        await client.kick_participant(entity, user)
        uname = getattr(user, "first_name", str(user_id))
        return f"ðŸ”¨ Banned **{uname}** from chat"
    except Exception as e:
        return f"Ban error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  21. UNBAN USER
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def unban_user(chat_id: Union[int, str], user_id: Union[int, str]) -> str:
    """Unban a previously banned user."""
    try:
        from telethon.tl import functions, types
        entity = await client.get_entity(chat_id)
        user = await client.get_entity(user_id)

        await client(functions.channels.EditBannedRequest(
            channel=entity,
            participant=user,
            banned_rights=types.ChatBannedRights(until_date=None, view_messages=False),
        ))
        uname = getattr(user, "first_name", str(user_id))
        return f"âœ… Unbanned **{uname}**"
    except Exception as e:
        return f"Unban error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  22. SET SLOW MODE
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def set_slow_mode(chat_id: Union[int, str], seconds: int = 0) -> str:
    """Set slow-mode interval (0 = off, max 21600 = 6h)."""
    try:
        from telethon.tl import functions
        entity = await client.get_entity(chat_id)
        await client(functions.channels.ToggleSlowModeRequest(channel=entity, seconds=seconds))
        if seconds == 0:
            return "âœ… Slow mode disabled"
        return f"âœ… Slow mode set to **{seconds}s**"
    except Exception as e:
        return f"Error: {e}"


# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
#  23. GET MEDIA DOWNLOAD LINK (GoFile)
# â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
async def get_media_download_link(chat_id: Union[int, str], message_id: int) -> str:
    """Download Telegram media and upload to GoFile for public download link."""
    try:
        entity = await client.get_entity(chat_id)
        msg = await client.get_messages(entity, ids=message_id)
        
        if isinstance(msg, list):
            msg = msg[0] if msg else None
        if not msg or not msg.media:
            return "âŒ No media in this message"
        
        # Download from Telegram
        path = await client.download_media(msg, file=tempfile.gettempdir())
        if not path:
            return "âŒ Download failed"
        
        try:
            # Get file size
            size_mb = os.path.getsize(path) / (1024 * 1024)
            
            # Upload to GoFile
            async with aiohttp.ClientSession() as session:
                # Get best server
                async with session.get("https://api.gofile.io/servers") as resp:
                    if resp.status != 200:
                        return "âŒ GoFile API error"
                    server_data = await resp.json()
                    server = server_data["data"]["servers"][0]["name"]
                
                # Upload file
                data = aiohttp.FormData()
                with open(path, 'rb') as f:
                    data.add_field('file', f, filename=os.path.basename(path))
                    
                    async with session.post(
                        f"https://{server}.gofile.io/contents/uploadfile",
                        data=data,
                        timeout=aiohttp.ClientTimeout(total=600)
                    ) as resp:
                        if resp.status != 200:
                            return f"âŒ Upload failed: HTTP {resp.status}"
                        result = await resp.json()
                        
                        if result.get("status") != "ok":
                            return f"âŒ Upload failed: {result.get('status')}"
                        
                        link = result["data"]["downloadPage"]
                        return f"ðŸ”— **Download Link:**\n{link}\n\nðŸ“¦ Size: {size_mb:.1f} MB\nâš ï¸ Link expires after inactivity"
        
        finally:
            # Cleanup
            if os.path.exists(path):
                os.unlink(path)
    
    except Exception as e:
        return f"âŒ Error: {e}"


def _normalize_async_text_result(func):
    @wraps(func)
    async def wrapper(*args, **kwargs):
        result = await func(*args, **kwargs)
        if isinstance(result, str):
            return normalize_user_text(result)
        return result

    return wrapper


for _name, _obj in list(globals().items()):
    if _name.startswith("_"):
        continue
    if inspect.iscoroutinefunction(_obj):
        globals()[_name] = _normalize_async_text_result(_obj)
