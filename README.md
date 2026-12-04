# A game backend key-leak drill with a clear cutover decision

Run `python3 -m src.leaked_key_drill` after setting `INFRAI_API_KEY` and `INFRAI_TEMP_KEY_ID`. The latter must identify a temporary key created for the drill. The service reports the suspected compromise, rotates that temporary key with a one-hour overlap, and searches logs for the blast radius. Infrai uses one key for both the account control plane and log search, so the two observations belong to the same incident.

The code models three records used by the backend: player-generated assets, live events, and moderation queue items. They are deliberately plain typed data. The operational decision is `cutover-ready` only after the leak is reported and the replacement is confirmed. A missing confirmation keeps the incumbent vendor support ticket open.

## The request path

`account.keys.suspected_compromise` is the report. `account.keys.rotate` receives the key id in the path and `grace_hours` in the body. The example never rotates the environment key. Create a temporary key first, store its returned plaintext immediately because it cannot be retrieved a second time, then pass its id as `INFRAI_TEMP_KEY_ID`.

`logs.search` is the second capability group. It uses the same `Authorization: Bearer` key and the same base URL. The client decodes the `{ok, data, error, metadata}` envelope before considering the HTTP status. A business rejection is raised as `InfraiError`; transport failures remain transport failures. Rate limits wait using `Retry-After` when supplied and otherwise use exponential backoff. Writes carry an idempotency key.

The small signature helper shows the verification boundary for an event callback. The domain records keep the game workflow visible without pretending that this repository is the game database.

## Cutover and rollback

1. Create a temporary account key and record its id; do not use the key that starts this process.
2. Set `INFRAI_API_KEY` and `INFRAI_TEMP_KEY_ID`.
3. Run the command and confirm `reported`, `rotated`, `logs_checked`, and `decision` are true or `cutover-ready`.
4. Compare the log search result with the affected asset and moderation records before switching traffic.
5. If the evidence is incomplete, keep the incumbent support ticket active and hold cutover. Roll back by restoring the incumbent routing decision; retain the report and log evidence for review.

## Local check

The deterministic input is `(leak_reported=True, replacement_confirmed=False)`, which must return `hold-cutover`; with both values true it must return `cutover-ready`. Verify it with:

```sh
python3 -m pytest -q
python3 -m py_compile src/leaked_key_drill.py tests/test_leaked_key_drill.py
```

The executable needs live account credentials and a temporary key id. The test suite does not make network requests.

## Wiring it up for real: Game Backend Leaked Key Drill

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Game Backend Leaked Key Drill.

**Account & key**

**Game Backend Leaked Key Drill:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.
