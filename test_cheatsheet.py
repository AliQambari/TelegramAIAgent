from app.cheatsheet import build_cheatsheet_text, build_help_text


def test_cheatsheet_commands_contains_all_top_level_commands():
    text = build_cheatsheet_text("commands")
    expected_commands = [
        "/openrouter <model>",
        "/groq <model>",
        "/mistral <model>",
        "/whichmodel",
        "/ai <request>",
        "/answer [flags]",
        "/english [instruction]",
        "/remind <when> to <text>",
        "/reminders",
        "/reminder cancel <task_id>",
        "/reminder snooze <task_id> <duration>",
        "/fwd <request>",
        "/ud <request>",
        "/dbx <request>",
        "/unreadchats [limit]",
        "/anon add <chat_id>",
        "/anon remove <chat_id>",
        "/anon list",
        "/anon clear",
        "/fetch <chat_id> [limit]",
        "/send <chat_id> <text>",
        "/reply <chat_id> <msg_id> <text>",
        "/dl <url>",
        "/dl audio <url>",
        "/link",
        "/stt [flags]",
        "/tts [flags] [text]",
        "/speak [flags] [text]",
        "/docx [scope]",
        "/pdf [scope]",
        "/export [pdf|docx] [scope]",
        "/vision [prompt]",
        "/describe [prompt]",
        "/qrscan",
        "/qrencode <text>",
        "/factcheck <claim>",
        "/health",
        "/ctx",
        "/clearctx",
        "/cheatsheet [topic]",
        "/help",
    ]
    for command in expected_commands:
        assert f"`{command}`" in text


def test_cheatsheet_aliases_for_command_topics():
    drive_text = build_cheatsheet_text("drive")
    assert "Cheatsheet: Drive Commands" in drive_text

    dropbox_text = build_cheatsheet_text("dropbox")
    assert "Cheatsheet: Dropbox Commands" in dropbox_text

    fwd_text = build_cheatsheet_text("forwarding")
    assert "Cheatsheet: Forwarding Commands" in fwd_text

    whisper_text = build_cheatsheet_text("whisper")
    assert "Cheatsheet: Speech To Text (/stt)" in whisper_text

    edge_tts_text = build_cheatsheet_text("edge-tts")
    assert "Cheatsheet: Text To Speech (/tts)" in edge_tts_text

    anon_text = build_cheatsheet_text("anonymous")
    assert "Cheatsheet: Anonymous Relay Commands" in anon_text

    qr_text = build_cheatsheet_text("qrcode")
    assert "Cheatsheet: QR Commands" in qr_text

    fact_text = build_cheatsheet_text("verify")
    assert "Cheatsheet: Fact Check Command" in fact_text

    reminder_text = build_cheatsheet_text("remind")
    assert "Cheatsheet: Reminder Commands" in reminder_text

    qa_text = build_cheatsheet_text("english")
    assert "Cheatsheet: Native Answer and English Coach" in qa_text

    export_text = build_cheatsheet_text("pdf")
    assert "Cheatsheet: Document Export Commands" in export_text


def test_cheatsheet_unknown_topic():
    text = build_cheatsheet_text("not-a-topic")
    assert "Unknown cheatsheet topic" in text


def test_help_text_contains_core_shortcuts():
    text = build_help_text()
    assert "/ai <request>" in text
    assert "/answer" in text
    assert "/english" in text
    assert "/remind in 30 minutes to stretch" in text
    assert "/reminders" in text
    assert "/fwd <request>" in text
    assert "/ud <request>" in text
    assert "/dbx <request>" in text
    assert "/docx" in text
    assert "/pdf" in text
    assert "/anon add <chat_id>" in text
    assert "/fetch <chat_id> [limit]" in text
    assert "/qrscan" in text
    assert "/qrencode <text>" in text
    assert "/factcheck <claim>" in text
    assert "/speak" in text
    assert "/cheatsheet [topic]" in text


def test_stt_cheatsheet_covers_whisper_google_mistral_models():
    text = build_cheatsheet_text("stt")
    assert "whisper-large-v3" in text
    assert "voxtral-mini-latest" in text
    assert "/stt -g" in text
    assert "/stt -m" in text
    for token in ("`fa`", "`en`", "`ar`", "`es`", "`fr`", "`de`", "`tr`", "`ru`"):
        assert token in text


def test_tts_cheatsheet_covers_groq_and_edge_models_and_voices():
    text = build_cheatsheet_text("tts")
    assert "canopylabs/orpheus-v1-english" in text
    assert "fa-IR-FaridNeural" in text
    assert "fa-IR-DilaraNeural" in text
    assert "en-US-GuyNeural" in text
    assert "en-US-AriaNeural" in text
    assert "/speak" in text
