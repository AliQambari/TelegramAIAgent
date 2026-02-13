# Channel Forwarding (`/fwd`)

`/fwd` is the fast command path for channel scheduling and manual fetch. It is designed to be deterministic first, then constrained LLM fallback only when needed.

## Why use `/fwd` instead of `/ai`

- Lower latency for common forwarding tasks
- Lower token cost
- More predictable parsing for schedule/fetch intents
- Compact diagnostics showing exactly what command executed

You can still use `/ai` for forwarding, but `/fwd` is preferred for operational reliability.

## Supported Operations

- Add daily forwarding schedule
- List schedules in current chat
- Activate schedule
- Deactivate schedule
- Remove schedule
- Manual fetch now

## Natural Language Examples

```text
/fwd add @mychannel at 08:00 with 5 messages
/fwd add mychannel at 8am with one message
/fwd schedule @news every day at 21:30 with 3 messages keyword crypto+bitcoin

/fwd list channels

/fwd pause @mychannel
/fwd activate mychannel
/fwd remove @mychannel

/fwd fetch one message from @mychannel with keyword discount
/fwd fetch from @mychannel about discount and offer
```

## Deterministic Parsing Rules

- Channel can be provided as `@channel` or plain channel handle.
- Message limit is clamped to `1..10`.
- Time accepts `HH:MM` and `8am/9:30pm` forms.
- Keywords can come from `about ...`, `with keyword ...`, or `keyword: ...`.
- For multi-keyword input, keywords are normalized to `a+b+c` format.

If deterministic parsing cannot confidently map the request, `/fwd` falls back to a constrained single-line command generation step (requires active model).

## Diagnostics

`/fwd` replies include execution diagnostics:

```text
(diag: route=deterministic llm=0 run=!bringfrom mychannel 1 discount)
```

Fields:

- `route`: `deterministic` or `llm_fallback`
- `llm`: fallback call count for this turn
- `run`: canonical command actually executed

## Safety and Persistence

- Schedules are stored in `channel_schedules.db`.
- Schedule state is synced via scheduler runtime after add/remove/activate/deactivate.
- Manual fetch forwards in message order and supports keyword filtering.

## Troubleshooting

### "Could not parse forwarding request"

Use explicit phrasing:

```text
/fwd add @channel at 08:00 with 5 messages
/fwd fetch 3 messages from @channel with keyword ai
/fwd list channels
```

### "Cannot find @channel"

- Confirm channel handle is correct.
- Ensure your account can access that channel.

### Unexpected number of fetched messages

- Say `one message` or `1 message` explicitly for single-message fetch.
- If keywords are used, the fetch window expands internally before filtering, then trims to requested limit.

## Equivalent `/ai` Examples

```text
/ai add channel @mychannel to this chat at 08:00 with 5 messages
/ai list all channel schedules
/ai remove channel @mychannel schedule
/ai fetch 3 messages from @mychannel with keyword discount
```

For day-to-day forwarding operations, prefer `/fwd`.
