"""Media/utility handlers (/dl, /link, /stt, /tts, /vision, /qrscan, /qrencode, /factcheck)."""

import json
import os
import re
import tempfile
from urllib.parse import quote

import aiohttp
from telethon import events

from agents.files.tools import get_media_download_link
from agents.internet.tools import fetch_webpage, quick_search
from agents.utility.tools import (
    analyze_image_groq,
    text_to_speech,
    text_to_speech_edge,
    transcribe_voice,
    transcribe_voice_google,
    transcribe_voice_mistral,
)
from app.runtime import AppRuntime
from core.command_helpers import _download_with_ytdlp, _parse_dl_request
from infrastructure.text.encoding import normalize_user_text

STT_INLINE_MAX_CHARS = 3500
FACTCHECK_SEARCH_RESULTS = 6
FACTCHECK_FETCH_SOURCES = 3
FACTCHECK_FETCH_MAX_CHARS = 2200

QR_CREATE_URL = "https://api.qrserver.com/v1/create-qr-code/"
QR_READ_URL = "https://api.qrserver.com/v1/read-qr-code/"
_URL_RE = re.compile(r"https?://[^\s]+", flags=re.IGNORECASE)


def _is_stt_error_result(text: str) -> bool:
    normalized = (text or "").strip()
    lowered = normalized.lower()
    return normalized.startswith("[error]") or normalized.startswith("❌") or lowered.startswith("error:")


def _extract_stt_transcript_text(text: str) -> str:
    if not text:
        return ""
    match = re.search(r"```(?:\w+)?\s*(.*?)```", text, flags=re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def _should_send_stt_as_file(result_text: str, force_txt: bool) -> bool:
    if force_txt:
        return True
    if _is_stt_error_result(result_text):
        return False
    return len(result_text) > STT_INLINE_MAX_CHARS


def _extract_urls(text: str) -> list[str]:
    urls: list[str] = []
    seen = set()
    for match in _URL_RE.finditer(text or ""):
        url = match.group(0).rstrip(").,]}>\"'")
        if not url or url in seen:
            continue
        seen.add(url)
        urls.append(url)
    return urls


def _shorten(text: str, max_chars: int = 700) -> str:
    value = (text or "").strip()
    if len(value) <= max_chars:
        return value
    return value[: max_chars - 3] + "..."


def _extract_qr_values(payload: object) -> list[str]:
    values: list[str] = []
    if not isinstance(payload, list):
        return values

    for entry in payload:
        if not isinstance(entry, dict):
            continue
        symbols = entry.get("symbol") or []
        if not isinstance(symbols, list):
            continue
        for symbol in symbols:
            if not isinstance(symbol, dict):
                continue
            data = (symbol.get("data") or "").strip()
            if data:
                values.append(data)
    return values


def register_media_handlers(runtime: AppRuntime) -> None:
    """Register media/voice/model utility commands."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"^/dl(?:\s+(.+))?$", outgoing=True))
    async def handle_dl_command(event):
        args_text = event.pattern_match.group(1) or ""
        replied_text = ""
        if event.reply_to:
            replied_msg = await event.get_reply_message()
            if replied_msg and replied_msg.message:
                replied_text = replied_msg.message

        audio_only, url, parse_error = _parse_dl_request(args_text, replied_text)
        if parse_error:
            await event.reply(parse_error)
            return

        processing = await event.reply("Downloading...")

        try:
            async with client.action(event.chat_id, "typing"):
                with tempfile.TemporaryDirectory(prefix="dl_") as work_dir:
                    file_path, title, note = await _download_with_ytdlp(
                        url=url,
                        audio_only=audio_only,
                        work_dir=work_dir,
                    )

                    if not file_path or not os.path.exists(file_path):
                        await processing.edit(note or "[error] Download failed.")
                        return

                    media_type = "audio" if audio_only else "video"
                    await processing.edit(f"Uploading {media_type}...")

                    safe_title = (title or "download").strip()
                    if len(safe_title) > 180:
                        safe_title = safe_title[:177] + "..."

                    caption = f"Downloaded {media_type}\n{safe_title}"
                    if note:
                        caption += f"\nNote: {note}"

                    await client.send_file(
                        event.chat_id,
                        file_path,
                        caption=caption,
                        reply_to=event.id,
                        force_document=audio_only,
                    )

                    await processing.edit("Done")
        except Exception:
            await processing.edit("[error] Download failed.")

    @client.on(events.NewMessage(pattern=r"/link", outgoing=True))
    async def handle_link_command(event):
        if not event.reply_to:
            await event.reply("[error] Reply to a media message with /link")
            return

        msg = await event.get_reply_message()
        if not msg.media:
            await event.reply("[error] No media in replied message")
            return

        processing = await event.reply("[working] Downloading from Telegram...")
        try:
            await processing.edit("[working] Uploading to GoFile...")
            result = await get_media_download_link(event.chat_id, msg.id)
            await processing.edit(normalize_user_text(result))
        except Exception as e:
            await processing.edit(f"[error] {str(e)}")

    @client.on(events.NewMessage(pattern=r"^/stt(.*)$", outgoing=True))
    async def stt_command(event):
        if not event.is_reply:
            await event.edit("[error] Reply to a voice message with /stt")
            return

        reply_msg = await event.get_reply_message()
        args = event.pattern_match.group(1).strip().lower().split()
        force_txt = ("-txt" in args) or ("--txt" in args)

        use_google = "-g" in args
        use_mistral = "-m" in args
        backend_label = "Groq Whisper"
        if use_google and not use_mistral:
            backend_label = "Google STT"
        if use_mistral:
            backend_label = "Mistral Voxtral"

        lang_map = {
            "fa": "fa-IR",
            "-fa": "fa-IR",
            "en": "en-US",
            "-en": "en-US",
            "ar": "ar-SA",
            "-ar": "ar-SA",
            "es": "es-ES",
            "-es": "es-ES",
            "fr": "fr-FR",
            "-fr": "fr-FR",
            "de": "de-DE",
            "-de": "de-DE",
            "tr": "tr-TR",
            "-tr": "tr-TR",
            "ru": "ru-RU",
            "-ru": "ru-RU",
        }

        selected_lang = None
        for arg in args:
            if arg in lang_map:
                selected_lang = lang_map[arg]
                break

        await event.edit("[working] Transcribing...")

        try:
            if use_mistral:
                m_lang = selected_lang.split("-")[0] if selected_lang else None
                result = await transcribe_voice_mistral(event.chat_id, reply_msg.id, m_lang)
            elif use_google:
                g_lang = selected_lang if selected_lang else "fa-IR"
                result = await transcribe_voice_google(event.chat_id, reply_msg.id, g_lang)
            else:
                result = await transcribe_voice(event.chat_id, reply_msg.id)

            result_text = normalize_user_text(result)
            if _should_send_stt_as_file(result_text, force_txt):
                transcript = _extract_stt_transcript_text(result_text)
                if not transcript:
                    transcript = result_text

                with tempfile.NamedTemporaryFile(
                    mode="w",
                    suffix=f"_stt_{reply_msg.id}.txt",
                    delete=False,
                    encoding="utf-8",
                ) as tmp_file:
                    tmp_file.write(transcript)
                    tmp_path = tmp_file.name

                try:
                    suffix = " (forced by -txt)" if force_txt else " (auto long transcript)"
                    await client.send_file(
                        event.chat_id,
                        tmp_path,
                        force_document=True,
                        caption=f"STT transcript: {backend_label}{suffix}",
                        reply_to=reply_msg.id if reply_msg else event.id,
                    )
                    await event.edit("[ok] Transcript sent as .txt file.")
                finally:
                    if os.path.exists(tmp_path):
                        os.unlink(tmp_path)
                return

            await event.edit(result_text)
        except Exception as e:
            await event.edit(f"[error] {str(e)}")

    @client.on(events.NewMessage(pattern=r"^/(tts|speak|say|readaloud)(.*)$", outgoing=True))
    async def tts_command(event):
        reply_msg = await event.get_reply_message()
        args_text = event.pattern_match.group(2).strip()

        text_to_speak = ""
        reply_id = event.id
        use_edge = "-edge" in args_text

        if use_edge:
            args_text = args_text.replace("-edge", "").strip()

        lang = None
        if "-fa" in args_text:
            lang = "fa"
            args_text = args_text.replace("-fa", "").strip()
        elif "-en" in args_text:
            lang = "en"
            args_text = args_text.replace("-en", "").strip()

        if reply_msg and reply_msg.text:
            text_to_speak = reply_msg.text
            reply_id = reply_msg.id
        elif args_text:
            clean_text = args_text
            for flag in ["-v male", "-v m", "-v female", "-v f"]:
                clean_text = clean_text.replace(flag, "").strip()
            text_to_speak = clean_text
        else:
            await event.edit("[error] Reply to text or provide text")
            return

        if not lang:
            persian_chars = sum(1 for c in text_to_speak if "\u0600" <= c <= "\u06FF")
            lang = "fa" if persian_chars > len(text_to_speak) * 0.3 else "en"

        if use_edge:
            if "-v male" in args_text or "-v m" in args_text:
                voice = "fa-IR-FaridNeural" if lang == "fa" else "en-US-GuyNeural"
            elif "-v female" in args_text or "-v f" in args_text:
                voice = "fa-IR-DilaraNeural" if lang == "fa" else "en-US-AriaNeural"
            else:
                voice = "fa-IR-DilaraNeural" if lang == "fa" else "en-US-AriaNeural"
        else:
            if lang == "fa":
                await event.edit("[error] Groq TTS only supports English. Use `-edge` for Persian.")
                return
            voice = "orion" if ("-v male" in args_text or "-v m" in args_text) else "autumn"

        if len(text_to_speak) > 1000:
            text_to_speak = text_to_speak[:1000]

        lang_label = "FA" if lang == "fa" else "EN"
        await event.edit(f"[working] Generating audio ({lang_label})...")

        if use_edge:
            result = await text_to_speech_edge(event.chat_id, text_to_speak, voice, reply_id)
        else:
            result = await text_to_speech(event.chat_id, text_to_speak, voice, reply_id)
        result = normalize_user_text(result)

        if ("Voice note sent" in result) or result.startswith("[ok]"):
            await event.delete()
        else:
            await event.edit(normalize_user_text(result))

    @client.on(events.NewMessage(pattern=r"^/(vision|describe)(.*)$", outgoing=True))
    async def vision_command(event):
        if not event.reply_to:
            await event.edit("[error] Reply to an image with /vision")
            return

        reply_msg = await event.get_reply_message()
        if not reply_msg.media:
            await event.edit("[error] Replied message must contain an image")
            return

        user_prompt = event.pattern_match.group(2).strip() or "Describe this image in detail."

        await event.edit("[working] Vision model analyzing image...")
        result = await analyze_image_groq(event.chat_id, reply_msg.id, user_prompt)
        await event.edit(normalize_user_text(result))

    @client.on(events.NewMessage(pattern=r"/whichmodel", outgoing=True))
    async def whichmodel_command(event):
        await event.edit("[working] Fetching live model lists...")

        response = "**Live Available Models**\n\n"
        import httpx

        if runtime.groq_api_key:
            try:
                async with httpx.AsyncClient() as hclient:
                    res = await hclient.get(
                        "https://api.groq.com/openai/v1/models",
                        headers={"Authorization": f"Bearer {runtime.groq_api_key}"},
                    )
                    groq_data = res.json()
                    response += "**Groq (Free/Fast):**\n"
                    for m in groq_data.get("data", [])[:8]:
                        response += f"- `{m['id']}`\n"
            except Exception as e:
                response += f"- Could not fetch Groq models ({e}).\n"
            response += "\n"

        if runtime.mistral_api_key:
            try:
                async with httpx.AsyncClient() as hclient:
                    res = await hclient.get(
                        "https://api.mistral.ai/v1/models",
                        headers={"Authorization": f"Bearer {runtime.mistral_api_key}"},
                    )
                    mistral_data = res.json()
                    response += "**Mistral AI (Native):**\n"
                    for m in mistral_data.get("data", []):
                        model_id = m.get("id", "")
                        if "latest" in model_id or "24" in model_id or "25" in model_id:
                            response += f"- `{model_id}`\n"
            except Exception as e:
                response += f"- Could not fetch Mistral models ({e}).\n"
            response += "\n"

        try:
            async with httpx.AsyncClient() as hclient:
                res = await hclient.get("https://openrouter.ai/api/v1/models")
                or_data = res.json()

                response += "**OpenRouter (Free Tier):**\n"
                free_count = 0
                for m in or_data.get("data", []):
                    model_id = m.get("id", "")
                    price = float(m.get("pricing", {}).get("prompt", 1) or 1)
                    if ":free" in model_id or price == 0:
                        response += f"- `{model_id}`\n"
                        free_count += 1
                    if free_count >= 15:
                        break
        except Exception as e:
            response += f"- Could not fetch OpenRouter models ({e}).\n"

        response += f"\n**Current:** `{runtime.current_model}` ({runtime.current_provider})"
        response += "\n\nSet via:\n`/groq <id>`\n`/mistral <id>`\n`/openrouter <id>`"

        response = normalize_user_text(response)
        if len(response) > 4000:
            await event.edit(response[:4000])
        else:
            await event.edit(response)

    @client.on(events.NewMessage(pattern=r"^/qrscan$", outgoing=True))
    async def qr_scan_command(event):
        if not event.reply_to:
            await event.reply("[error] Reply to an image/file with /qrscan")
            return

        reply_msg = await event.get_reply_message()
        if not reply_msg or not reply_msg.media:
            await event.reply("[error] Replied message must contain media")
            return

        status = await event.reply("[working] Scanning QR code...")
        tmp_path = None

        try:
            tmp_path = await client.download_media(reply_msg, file=tempfile.gettempdir())
            if not tmp_path or not os.path.exists(tmp_path):
                await status.edit("[error] Could not download replied media")
                return

            async with aiohttp.ClientSession() as session:
                with open(tmp_path, "rb") as fobj:
                    form = aiohttp.FormData()
                    form.add_field(
                        "file",
                        fobj,
                        filename=os.path.basename(tmp_path),
                        content_type="application/octet-stream",
                    )
                    async with session.post(
                        QR_READ_URL,
                        data=form,
                        timeout=aiohttp.ClientTimeout(total=25),
                    ) as resp:
                        if resp.status != 200:
                            await status.edit("[error] QR scan service is unavailable")
                            return
                        payload = await resp.json(content_type=None)

            values = _extract_qr_values(payload)
            if not values:
                await status.edit("[error] No QR code detected in the replied media")
                return

            lines = ["QR Scan Result"]
            for idx, value in enumerate(values[:5], start=1):
                lines.append(f"{idx}. {normalize_user_text(_shorten(value, 1000))}")

            result_text = "\n".join(lines)
            if len(result_text) > 4000:
                result_text = result_text[:3997] + "..."
            await status.edit(result_text)
        except Exception as e:
            await status.edit(f"[error] QR scan failed: {normalize_user_text(str(e))}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    @client.on(events.NewMessage(pattern=r"^/qrencode(?:\s+([\s\S]+))?$", outgoing=True))
    async def qr_encode_command(event):
        raw_text = (event.pattern_match.group(1) or "").strip()
        if not raw_text and event.reply_to:
            reply_msg = await event.get_reply_message()
            raw_text = (reply_msg.message or reply_msg.raw_text or "").strip() if reply_msg else ""

        if not raw_text:
            await event.reply("[error] Usage: /qrencode <text> (or reply to text)")
            return

        if len(raw_text) > 3500:
            raw_text = raw_text[:3500]

        status = await event.reply("[working] Generating QR code...")
        tmp_path = None

        try:
            encoded = quote(raw_text, safe="")
            qr_url = f"{QR_CREATE_URL}?size=768x768&format=png&data={encoded}"

            async with aiohttp.ClientSession() as session:
                async with session.get(
                    qr_url,
                    timeout=aiohttp.ClientTimeout(total=25),
                ) as resp:
                    if resp.status != 200:
                        await status.edit("[error] QR generation service is unavailable")
                        return
                    png_bytes = await resp.read()

            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp_file:
                tmp_file.write(png_bytes)
                tmp_path = tmp_file.name

            preview = _shorten(raw_text.replace("\n", " "), 160)
            await client.send_file(
                event.chat_id,
                tmp_path,
                caption=f"QR generated for: {normalize_user_text(preview)}",
                reply_to=event.id,
            )
            await status.edit("[ok] QR code sent.")
        except Exception as e:
            await status.edit(f"[error] QR generation failed: {normalize_user_text(str(e))}")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    @client.on(events.NewMessage(pattern=r"^/factcheck(?:\s+([\s\S]+))?$", outgoing=True))
    async def factcheck_command(event):
        claim = (event.pattern_match.group(1) or "").strip()
        if not claim and event.reply_to:
            reply_msg = await event.get_reply_message()
            claim = (reply_msg.message or reply_msg.raw_text or "").strip() if reply_msg else ""

        if not claim:
            await event.reply("[error] Usage: /factcheck <claim> (or reply to a text message)")
            return

        claim = claim[:1200]
        status = await event.reply("[working] Fact-checking with web evidence...")

        try:
            search_text = await quick_search(claim, num_results=FACTCHECK_SEARCH_RESULTS)
            search_text = normalize_user_text(search_text)
            urls = _extract_urls(search_text)
            if not urls:
                await status.edit("[error] No sources found for this claim")
                return

            evidence_blocks = []
            source_urls = urls[:FACTCHECK_FETCH_SOURCES]
            for idx, url in enumerate(source_urls, start=1):
                page_text = await fetch_webpage(url, max_chars=FACTCHECK_FETCH_MAX_CHARS)
                page_text = normalize_user_text(page_text)
                lowered = page_text.lower()
                if lowered.startswith("http ") or lowered.startswith("fetch error"):
                    continue
                evidence_blocks.append(f"Source {idx}: {url}\n{_shorten(page_text, 1800)}")

            if runtime.openai_client and runtime.current_model and evidence_blocks:
                prompt = (
                    "You are a strict fact-check assistant. Use ONLY provided evidence.\n"
                    "Return valid JSON with keys: verdict, confidence, reason, limitations.\n"
                    "verdict must be one of: supported, refuted, mixed, insufficient.\n"
                    "confidence must be one of: low, medium, high."
                )
                user_payload = (
                    f"Claim:\n{claim}\n\nEvidence:\n"
                    + "\n\n".join(evidence_blocks)
                )
                response = runtime.openai_client.chat.completions.create(
                    model=runtime.current_model,
                    messages=[
                        {"role": "system", "content": prompt},
                        {"role": "user", "content": user_payload},
                    ],
                    temperature=0.0,
                )
                raw_analysis = (response.choices[0].message.content or "").strip()
                parsed = {}
                try:
                    parsed = json.loads(raw_analysis)
                except Exception:
                    parsed = {}

                verdict = str(parsed.get("verdict", "insufficient")).strip().lower()
                confidence = str(parsed.get("confidence", "low")).strip().lower()
                reason = _shorten(str(parsed.get("reason", raw_analysis or "No analysis.")), 1400)
                limitations = _shorten(str(parsed.get("limitations", "None stated.")), 600)
            else:
                verdict = "insufficient"
                confidence = "low"
                reason = "Collected web sources, but no model analysis is configured."
                limitations = "Set an active model with /groq, /mistral, or /openrouter."

            lines = [
                "Fact Check",
                f"Claim: {normalize_user_text(_shorten(claim, 500))}",
                f"Verdict: {verdict}",
                f"Confidence: {confidence}",
                f"Reason: {normalize_user_text(reason)}",
                f"Limits: {normalize_user_text(limitations)}",
                "Sources:",
            ]
            for idx, url in enumerate(source_urls, start=1):
                lines.append(f"{idx}. {url}")

            result = "\n".join(lines)
            if len(result) > 4000:
                result = result[:3997] + "..."
            await status.edit(result)
        except Exception as e:
            await status.edit(f"[error] Fact-check failed: {normalize_user_text(str(e))}")
