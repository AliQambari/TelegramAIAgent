"""Model switching and /ai orchestration handlers."""

import json
import re
from datetime import datetime

from telethon import events

from agents import set_agent_openai_client
from app.runtime import AppRuntime
from core.command_helpers import (
    CONTACT_DISAMBIGUATION_TOOLS,
    _build_clarification_prompt,
    _extract_recent_task_id,
    _extract_task_ids_from_text,
    _is_cancel_task_request,
    _is_chat_list_request,
    _is_contact_list_request,
    _is_extract_text_request,
    _looks_like_refusal,
    _looks_like_tool_error,
    _needs_target_disambiguation,
    _parse_agent_override,
    _parse_contact_candidates,
    _resolve_contact_choice,
)
from core.router import AGENTS, get_agent_system_prompt, get_agent_tools, route_to_agents_with_meta
from infrastructure.context.runtime import (
    clear_pending_clarification,
    get_context_summary,
    get_pending_clarification,
    set_pending_clarification,
    update_from_event,
    update_from_tool_call,
    update_from_turn,
)


def register_model_and_ai_handlers(runtime: AppRuntime) -> None:
    """Register provider switch commands and /ai command."""
    client = runtime.client

    @client.on(events.NewMessage(pattern=r"/openrouter (.+)", outgoing=True))
    async def handle_openrouter_command(event):
        if not runtime.openrouter_client:
            await event.reply("[error] Add OPENROUTER_API_KEY to your .env file")
            return
        runtime.current_model = event.pattern_match.group(1).strip()
        runtime.current_provider = "openrouter"
        runtime.openai_client = runtime.openrouter_client
        set_agent_openai_client(runtime.openai_client)
        await event.reply(f"[ok] OpenRouter model set: **{runtime.current_model}**")

    @client.on(events.NewMessage(pattern=r"/groq (.+)", outgoing=True))
    async def handle_groq_command(event):
        if not runtime.groq_client:
            await event.reply("[error] Add GROQ_API_KEY to your .env file")
            return
        runtime.current_model = event.pattern_match.group(1).strip()
        runtime.current_provider = "groq"
        runtime.openai_client = runtime.groq_client
        set_agent_openai_client(runtime.openai_client)
        await event.reply(f"[ok] Groq model set: **{runtime.current_model}**")

    @client.on(events.NewMessage(pattern=r"/mistral (.+)", outgoing=True))
    async def handle_mistral_command(event):
        if not runtime.mistral_client:
            await event.reply("[error] Add MISTRAL_API_KEY to your .env file")
            return
        runtime.current_model = event.pattern_match.group(1).strip()
        runtime.current_provider = "mistral"
        runtime.openai_client = runtime.mistral_client
        set_agent_openai_client(runtime.openai_client)
        await event.reply(f"[ok] Mistral model set: **{runtime.current_model}**")

    @client.on(events.NewMessage(pattern=r"/ai (.+)"))
    async def handle_ai_command(event):
        me = await client.get_me()
        if event.sender_id != me.id:
            return
        if not runtime.current_model:
            await event.reply(
                "[error] Set model first:\n"
                "`/openrouter anthropic/claude-sonnet-4-20250514`\n"
                "`/groq llama-3.3-70b-versatile`\n"
                "`/mistral mistral-large-latest`"
            )
            return

        import time

        turn_start = time.time()
        raw_user_message = event.pattern_match.group(1).strip()
        replied_msg = await event.get_reply_message() if event.reply_to else None
        update_from_event(
            event.chat_id,
            command_message_id=event.message.id,
            replied_message_id=replied_msg.id if replied_msg else None,
        )
        resume_agents = []
        resume_note = None
        clarification_mode = "none"

        pending = get_pending_clarification(event.chat_id)
        if pending:
            raw_lower = raw_user_message.lower().strip()
            if raw_lower in {"cancel", "cancel clarify", "skip", "new"}:
                clear_pending_clarification(event.chat_id)
                await event.reply("[ok] Pending clarification cleared. Send your command again.")
                return

            choices = pending.get("choices") or []
            selected = _resolve_contact_choice(raw_user_message, choices)
            if selected:
                clear_pending_clarification(event.chat_id)
                chat_id = selected.get("chat_id")
                username = selected.get("username")
                name = selected.get("name") or "Unknown"
                username_text = f"@{username}" if username else "(no username)"
                base_request = (pending.get("original_user_message") or "").strip()
                if base_request:
                    raw_user_message = (
                        f"{base_request}\n"
                        f"Resolved target: chat_id={chat_id}, name={name}, username={username_text}. "
                        "Use this exact target for all actions in this turn."
                    )
                resume_agents = [a for a in (pending.get("agent_names") or []) if a in AGENTS][:3]
                resume_note = f"Resolved selection: {name} {username_text} (chat_id={chat_id})"
                clarification_mode = "resumed"
            elif len(raw_user_message.split()) <= 3:
                await event.reply(_build_clarification_prompt(pending))
                return
            else:
                clear_pending_clarification(event.chat_id)

        forced_agents, parsed_message, override_message = _parse_agent_override(raw_user_message)
        if resume_agents and not forced_agents:
            forced_agents = resume_agents
            parsed_message = raw_user_message
            if resume_note:
                override_message = f"{override_message}\n{resume_note}" if override_message else resume_note
        if forced_agents is None and override_message and parsed_message == raw_user_message:
            await event.reply(f"[error] {override_message}")
            return

        original_user_message = parsed_message if forced_agents else raw_user_message
        user_message = original_user_message

        route_start = time.time()
        if forced_agents:
            route_info = {
                "agents": forced_agents,
                "method": "manual",
                "keywords": ["manual_override"],
                "signals": [],
            }
            route_label = "manual"
        else:
            route_input = original_user_message
            lowered_route_input = route_input.lower()
            if _extract_recent_task_id(event.chat_id) and re.search(
                r"\b(cancel|remove|delete|stop)\b", lowered_route_input
            ) and re.search(r"\b(this|that|it|task|job)\b", lowered_route_input):
                route_input += " scheduled task cancel"
            if replied_msg and replied_msg.media:
                route_input += " replying_to_media extract text ocr"
            route_info = await route_to_agents_with_meta(
                route_input, runtime.openai_client, runtime.current_model
            )
            route_label = route_info.get("method", "keyword")
        route_ms = int((time.time() - route_start) * 1000)

        agent_names = route_info["agents"]
        route_keywords = route_info.get("keywords", [])
        route_signals = route_info.get("signals", [])

        agent_tools = get_agent_tools(agent_names, runtime.tools)
        current_time = datetime.now().isoformat()
        system_prompt = get_agent_system_prompt(agent_names, current_time)

        if replied_msg:
            replied_text = replied_msg.message or "[Media/No text]"
            user_message = (
                f"Current chat ID: {event.chat_id}. Message ID: {replied_msg.id}. "
                f"Content: '{replied_text}'. User command: {user_message}"
            )
        else:
            user_message = (
                f"Current chat ID: {event.chat_id}. Your command message ID: {event.message.id}. "
                f"User command: {user_message}"
            )

        context_summary = get_context_summary(event.chat_id)
        if context_summary:
            user_message = (
                f"{user_message}\n\n{context_summary}\n"
                "When the user says 'it/that/there', resolve references using "
                "last_message_id and last_target_chat_id."
            )

        async with client.action(event.chat_id, "typing"):
            try:
                llm_calls = 1 if route_label == "llm" else 0
                function_calls = 0
                tools_used = []
                direct_tool_used = None
                escalation_trace = []
                base_loaded_count = len(agent_tools)
                peak_loaded_count = base_loaded_count

                def _unique_agents(names):
                    seen = set()
                    ordered = []
                    for name in names:
                        if name in AGENTS and name not in seen:
                            ordered.append(name)
                            seen.add(name)
                    return ordered

                def _expanded_agent_candidates():
                    lowered = original_user_message.lower()
                    candidates = list(agent_names)
                    if _is_chat_list_request(original_user_message):
                        candidates.extend(["contacts", "messages"])
                    if _is_cancel_task_request(original_user_message):
                        candidates.extend(["schedule"])
                    if replied_msg and replied_msg.media and _is_extract_text_request(original_user_message):
                        candidates.extend(["documents"])
                    if (
                        "bot" in lowered
                        or "go to" in lowered
                        or "inline" in lowered
                        or "/start" in lowered
                        or ("send" in lowered and "pin" in lowered)
                    ):
                        candidates.extend(["executor", "contacts", "messages"])

                    candidates.extend(
                        ["schedule", "contacts", "messages", "executor", "documents", "workflow"]
                    )
                    return _unique_agents(candidates)[:8]

                async def run_tool_loop(base_messages, tool_choice: str, tools: list, stage: str, max_rounds: int = 15):
                    nonlocal llm_calls, function_calls, tools_used, peak_loaded_count
                    escalation_trace.append(stage)
                    peak_loaded_count = max(peak_loaded_count, len(tools))
                    messages = list(base_messages)
                    for _ in range(max_rounds):
                        response = runtime.openai_client.chat.completions.create(
                            model=runtime.current_model,
                            messages=messages,
                            tools=tools,
                            tool_choice=tool_choice,
                        )
                        llm_calls += 1
                        message = response.choices[0].message

                        if not message.tool_calls:
                            return message.content or "Done", messages, False

                        messages.append(
                            {
                                "role": "assistant",
                                "content": message.content,
                                "tool_calls": message.tool_calls,
                            }
                        )

                        for tool_call in message.tool_calls:
                            tool_name = tool_call.function.name
                            args = (
                                json.loads(tool_call.function.arguments)
                                if tool_call.function.arguments
                                else {}
                            )
                            result = await runtime.call_mcp_function(tool_name, **args)
                            function_calls += 1
                            tools_used.append(tool_name)
                            update_from_tool_call(event.chat_id, tool_name, args, result)

                            if (
                                tool_name in CONTACT_DISAMBIGUATION_TOOLS
                                and _needs_target_disambiguation(original_user_message)
                            ):
                                candidates = _parse_contact_candidates(str(result))
                                if len(candidates) > 1:
                                    query = (
                                        args.get("query")
                                        or args.get("contact_query")
                                        or "target"
                                    )
                                    payload = {
                                        "kind": "contact_target",
                                        "query": query,
                                        "choices": candidates[:6],
                                        "original_user_message": original_user_message,
                                        "agent_names": agent_names[:3],
                                    }
                                    set_pending_clarification(event.chat_id, payload)
                                    return _build_clarification_prompt(payload), messages, True

                            messages.append(
                                {
                                    "role": "tool",
                                    "tool_call_id": tool_call.id,
                                    "content": str(result),
                                }
                            )
                    return "Completed", messages, False

                async def run_direct_tool(tool_name: str, args: dict) -> str:
                    nonlocal function_calls, tools_used, direct_tool_used
                    result = await runtime.call_mcp_function(tool_name, **args)
                    function_calls += 1
                    tools_used.append(tool_name)
                    direct_tool_used = tool_name
                    escalation_trace.append(f"direct:{tool_name}")
                    update_from_tool_call(event.chat_id, tool_name, args, result)
                    return str(result)

                base_messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ]
                response_text, _, clarification_requested = await run_tool_loop(
                    base_messages,
                    tool_choice="auto",
                    tools=agent_tools,
                    stage="auto:routed",
                )

                needs_escalation = (
                    (not clarification_requested)
                    and function_calls == 0
                    and _looks_like_refusal(response_text)
                )

                if needs_escalation and agent_tools:
                    rescue_prompt = (
                        system_prompt
                        + "\nFallback mode: You MUST execute via available tools. "
                        + "Do not answer with inability unless a tool call already proved failure."
                    )
                    rescue_messages = [
                        {"role": "system", "content": rescue_prompt},
                        {"role": "user", "content": user_message},
                    ]
                    try:
                        response_text, _, stage_clarification = await run_tool_loop(
                            rescue_messages,
                            tool_choice="required",
                            tools=agent_tools,
                            stage="required:routed",
                            max_rounds=10,
                        )
                        clarification_requested = clarification_requested or stage_clarification
                    except Exception:
                        escalation_trace.append("required:routed:error")
                    needs_escalation = (
                        (not clarification_requested)
                        and function_calls == 0
                        and _looks_like_refusal(response_text)
                    )

                if needs_escalation and not forced_agents:
                    expanded_agents = _expanded_agent_candidates()
                    expanded_tools = get_agent_tools(expanded_agents, runtime.tools)
                    if len(expanded_tools) > len(agent_tools):
                        expanded_prompt = (
                            get_agent_system_prompt(expanded_agents, current_time)
                            + "\nFallback mode: Execute through tools. "
                            + "Call the single best tool first, then continue as needed."
                        )
                        expanded_messages = [
                            {"role": "system", "content": expanded_prompt},
                            {"role": "user", "content": user_message},
                        ]
                        try:
                            response_text, _, stage_clarification = await run_tool_loop(
                                expanded_messages,
                                tool_choice="required",
                                tools=expanded_tools,
                                stage="required:expanded",
                                max_rounds=10,
                            )
                            clarification_requested = clarification_requested or stage_clarification
                        except Exception:
                            escalation_trace.append("required:expanded:error")
                        needs_escalation = (
                            (not clarification_requested)
                            and function_calls == 0
                            and _looks_like_refusal(response_text)
                        )

                if needs_escalation and not forced_agents:
                    all_tools_prompt = (
                        "You are a Telegram execution assistant.\n"
                        f"{system_prompt}\n"
                        "Final fallback mode: choose the most relevant available tool and execute. "
                        "Do not claim inability before trying."
                    )
                    all_tools_messages = [
                        {"role": "system", "content": all_tools_prompt},
                        {"role": "user", "content": user_message},
                    ]
                    try:
                        response_text, _, stage_clarification = await run_tool_loop(
                            all_tools_messages,
                            tool_choice="required",
                            tools=runtime.tools,
                            stage="required:all",
                            max_rounds=8,
                        )
                        clarification_requested = clarification_requested or stage_clarification
                    except Exception:
                        escalation_trace.append("required:all:error")

                should_try_direct = (
                    (not clarification_requested)
                    and ((function_calls == 0) or _looks_like_refusal(response_text))
                )
                if should_try_direct:
                    if _is_cancel_task_request(original_user_message):
                        task_id = _extract_recent_task_id(event.chat_id)
                        if not task_id:
                            preview = await run_direct_tool("list_scheduled_tasks", {})
                            task_ids = _extract_task_ids_from_text(preview)
                            if len(task_ids) == 1:
                                task_id = task_ids[0]
                            elif len(task_ids) > 1:
                                choices = "\n".join(f"- `{tid}`" for tid in task_ids[:8])
                                response_text = (
                                    "[clarify] Multiple scheduled tasks found.\n"
                                    "Reply with the exact ID:\n"
                                    "`/ai cancel scheduled task <task_id>`\n\n"
                                    f"Task IDs:\n{choices}"
                                )
                            else:
                                task_id = None
                        if task_id:
                            response_text = await run_direct_tool(
                                "cancel_scheduled_task",
                                {"job_id": task_id},
                            )
                        elif "Multiple scheduled tasks found" not in str(response_text):
                            response_text = (
                                "[error] Could not infer task ID from recent context.\n"
                                "Use: `/ai cancel scheduled task <task_id>`"
                            )
                    elif _is_contact_list_request(original_user_message):
                        response_text = await run_direct_tool("list_contacts", {})
                    elif _is_chat_list_request(original_user_message):
                        response_text = await run_direct_tool("list_chats", {"limit": 40})
                        if _looks_like_tool_error(response_text):
                            response_text = await run_direct_tool(
                                "get_chats",
                                {"page": 1, "page_size": 40},
                            )
                    elif replied_msg and replied_msg.media and _is_extract_text_request(original_user_message):
                        response_text = await run_direct_tool(
                            "extract_text_from_media",
                            {"chat_id": event.chat_id, "message_id": replied_msg.id},
                        )

                core_response_text = response_text
                unique_tools = list(dict.fromkeys(tools_used))
                loaded_count = f"{base_loaded_count}/{peak_loaded_count}"

                selector_label = {
                    "keyword": "instant",
                    "llm": "fallback",
                    "manual": "manual",
                }.get(route_label, route_label)
                used_text = ",".join(unique_tools) if unique_tools else "-"
                stats = (
                    f"\n\n[diag] sel={selector_label} route={'+'.join(agent_names)} "
                    f"llm={llm_calls} fn={function_calls} loaded={loaded_count} used={used_text}"
                )
                if route_keywords:
                    stats += f" kw={','.join(route_keywords[:4])}"
                if route_signals:
                    stats += f" sig={','.join(route_signals[:3])}"
                if direct_tool_used:
                    stats += f" direct={direct_tool_used}"
                if clarification_mode != "none":
                    stats += f" clar={clarification_mode}"
                elif clarification_requested:
                    stats += " clar=awaiting"
                if escalation_trace:
                    stats += f" esc={'>'.join(escalation_trace[:6])}"
                total_ms = int((time.time() - turn_start) * 1000)
                stats += f" rms={route_ms} tms={total_ms}"

                if function_calls == 0 and _looks_like_refusal(core_response_text):
                    retry_agents = ",".join(agent_names[:3]) if agent_names else "contacts,documents"
                    response_text = (
                        "[fallback] No tool call executed after routed/required/escalation fallback.\n"
                        "This is likely a real capability gap (missing tool mapping or unavailable backend).\n"
                        f"Retry with explicit agents:\n`/ai agents={retry_agents} | {original_user_message}`"
                    )
                    core_response_text = response_text

                if override_message:
                    response_text = f"{response_text}\n\n[note] {override_message}"

                response_text += stats

                if len(response_text) > 4000:
                    for i in range(0, len(response_text), 4000):
                        await event.reply(response_text[i : i + 4000])
                else:
                    await event.reply(response_text)

                update_from_turn(event.chat_id, raw_user_message, core_response_text)
            except Exception as e:
                await event.reply(f"[error] {str(e)}")
