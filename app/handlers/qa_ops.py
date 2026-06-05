"""Polished reply-aware Q&A and English learning commands."""

from __future__ import annotations

from telethon import events

from app.runtime import AppRuntime
from infrastructure.text.encoding import normalize_user_text
from services.telegram.assistant_api import text_to_speech_edge


def _looks_persian(text: str) -> bool:
    if not text:
        return False
    persian_chars = sum(1 for char in text if "\u0600" <= char <= "\u06FF")
    return persian_chars > len(text) * 0.25


def _strip_answer_flags(text: str) -> tuple[str, bool]:
    raw = (text or "").strip()
    speak = False
    for flag in ("--tts", "-tts", "--speak", "-speak", "--voice", "-voice"):
        if flag in raw:
            speak = True
            raw = raw.replace(flag, "").strip()
    return raw, speak


def _answer_system_prompt(mode: str) -> str:
    base = (
        "You are a premium Telegram question-answering assistant. "
        "Write like a highly educated native speaker: natural, warm, concise, and useful. "
        "Never sound robotic. Do not over-explain unless the question needs it. "
        "If the user is learning English, explain clearly with corrected examples and a natural phrase they can reuse. "
        "If the replied text is vague, infer the likely question and answer helpfully. "
        "Prefer practical wording, short paragraphs, and no fluff."
    )
    if mode == "english":
        return (
            base
            + " Focus on English learning: grammar, vocabulary, pronunciation, tone, "
            "natural alternatives, and corrected native-like examples."
        )
    return base


def _build_user_prompt(source_text: str, instruction: str, mode: str) -> str:
    instruction_text = instruction or (
        "Answer this clearly and naturally. If it contains an English-learning issue, teach it."
    )
    if mode == "english" and not instruction:
        instruction_text = (
            "Explain the English naturally. Correct mistakes, give better native alternatives, "
            "and answer any question inside the text."
        )
    return (
        f"Instruction: {instruction_text}\n\n"
        f"Message to answer or teach from:\n{source_text}"
    )


def _shorten_for_tts(text: str, max_chars: int = 1200) -> str:
    value = (text or "").strip()
    if len(value) <= max_chars:
        return value
    return value[: max_chars - 3].rstrip() + "..."


def register_qa_handlers(runtime: AppRuntime) -> None:
    """Register reply-aware Q&A commands."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"^/(answer|qa|english)(.*)$", outgoing=True))
    async def answer_command(event):
        command = (event.pattern_match.group(1) or "").lower()
        raw_args = event.pattern_match.group(2) or ""
        instruction, speak = _strip_answer_flags(raw_args)

        reply_msg = await event.get_reply_message() if event.reply_to else None
        source_text = ""
        reply_id = event.id
        if reply_msg and (reply_msg.message or reply_msg.raw_text):
            source_text = (reply_msg.message or reply_msg.raw_text or "").strip()
            reply_id = reply_msg.id
        elif instruction:
            source_text = instruction
            instruction = ""

        if not source_text:
            await event.reply(
                "[error] Reply to a text message or provide text.\n"
                "Examples:\n"
                "`/answer`\n"
                "`/answer -tts`\n"
                "`/english explain this naturally`"
            )
            return

        if not runtime.current_model:
            await event.reply(
                "[error] Set a model first:\n"
                "`/groq llama-3.3-70b-versatile`\n"
                "`/openrouter openai/gpt-4o-mini`\n"
                "`/mistral mistral-large-latest`"
            )
            return

        mode = "english" if command == "english" else "answer"
        status = await event.reply("[working] Writing a polished answer...")

        try:
            response = runtime.openai_client.chat.completions.create(
                model=runtime.current_model,
                messages=[
                    {"role": "system", "content": _answer_system_prompt(mode)},
                    {"role": "user", "content": _build_user_prompt(source_text, instruction, mode)},
                ],
                temperature=0.4,
                max_tokens=900,
            )
            answer = normalize_user_text(response.choices[0].message.content or "").strip()
            if not answer:
                await status.edit("[error] Empty model response.")
                return

            if len(answer) > 3900:
                await status.edit(answer[:3900])
            else:
                await status.edit(answer)

            if speak:
                await event.reply("[working] Generating natural voice...")
                lang = "fa" if _looks_persian(answer) else "en"
                voice = "fa-IR-DilaraNeural" if lang == "fa" else "en-US-AriaNeural"
                tts_result = await text_to_speech_edge(
                    event.chat_id,
                    _shorten_for_tts(answer),
                    voice,
                    reply_id,
                )
                if not tts_result.startswith("[ok]"):
                    await event.reply(normalize_user_text(tts_result))
        except Exception as exc:
            await status.edit(f"[error] {normalize_user_text(str(exc))}")

