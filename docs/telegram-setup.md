# Telegram setup

Create a bot with BotFather and keep its token private. Send the bot a private message. A new bot does not automatically answer messages: this application only polls setup updates and sends notifications.

From the installation directory, in an interactive terminal:

```sh
.venv/bin/oci-provisioner telegram setup
.venv/bin/oci-provisioner telegram test
```

Setup reads the token without echo, validates it using getMe, retrieves private chat IDs from getUpdates, and requires explicit selection. Credentials are atomically saved in `.state/telegram.json` with mode 0600. Set `[telegram] enabled = true` to permit scheduled success notifications. Optional `notify_on_pause=true` sends a generic pause alert without infrastructure details. Server-provided Telegram retry delays are persisted.

Do not wrap these commands in Python heredocs: stdin would contain source rather than interactive answers. If no chats appear, send a new message and check for another update consumer. A configured webhook prevents getUpdates; review existing integrations before deleting it yourself. The application does not alter webhooks.

Notification waits for RUNNING, lists VNIC attachments and retrieves the public IP dynamically. If public IP was requested but is still absent, it waits. Success records NOTIFIED, preventing routine repeats. Telegram failures leave RUNNING persisted for later notification attempts and never authorize a new instance. Message delivery followed by a local crash may yield duplicates; exactly-once delivery is not guaranteed.

API calls have 15-second timeouts and exceptions suppress token-bearing URLs. Do not enable requests/urllib3 debug logging. The SSH command in a message is a suggestion, not evidence of tested SSH connectivity.

Reference: [Telegram Bot API](https://core.telegram.org/bots/api), reviewed 2026-11-28.
