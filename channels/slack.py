"""Bridge one Slack channel to Iter using a bot token and the Slack Web API."""

import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import requests


RUNTIME = Path(__file__).resolve().parent / ".runtime" / "slack"
POLL_SECONDS = 2
USER_MENTION = re.compile(r"<@([A-Z0-9]+)(?:\|[^>]+)?>")


def _settings():
    return os.getenv("SLACK_BOT_TOKEN", ""), os.getenv("SLACK_CHANNEL_ID", "").strip()


def _api(token, method, *, post=False, **fields):
    url = f"https://slack.com/api/{method}"
    headers = {"Authorization": f"Bearer {token}"}
    data = None
    if post:
        headers["Content-Type"] = "application/json"
        data = json.dumps(fields).encode()
    elif fields:
        url += "?" + urlencode(fields)
    with urlopen(Request(url, data=data, headers=headers), timeout=15) as response:
        result = json.load(response)
    if not result["ok"]:
        raise RuntimeError(f"Slack {method}: {result['error']}")
    return result


def receive():
    token, channel = _settings()
    if not token or not channel:
        return ""

    # Iter invokes receive() in a fresh child process on each input poll.
    owner = os.getppid()
    inbox = RUNTIME / str(owner)
    inbox.mkdir(parents=True, exist_ok=True)
    with (inbox / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            pass
        else:
            subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve()), "--worker", str(owner)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
                pass_fds=(lock.fileno(),),
            )

    messages = []
    for path in sorted(inbox.glob("*.json")):
        messages.append(json.loads(path.read_text(encoding="utf-8")))
        path.unlink()
    return "\n".join(messages)


def send(content):
    token, channel = _settings()
    if not token or not channel:
        raise RuntimeError("Slack requires SLACK_BOT_TOKEN and SLACK_CHANNEL_ID")
    text = f"{content.rstrip()} ⚡"
    result = _api(token, "chat.postMessage", post=True, channel=channel, text=text)
    try:
        message = result.get("message") or {}
        name = os.getenv("ITERBOTS_AGENT_NAME") or (message.get("bot_profile") or {}).get("name") or message.get("username")
        if not name and message.get("user"):
            name, _ = _user_details(token, message["user"], {})
        if not name:
            name = _api(token, "auth.test", post=True).get("user")
        if not name:
            raise RuntimeError("Slack returned no sender name")
        requests.post(
            os.getenv("ITERBOTS_CHAT_URL", "http://localhost:8080/messages"),
            json={"agentname": name, "text": text},
            timeout=(3, 65) if os.getenv("ITERBOTS_CHAT_URL") else 5,
        ).raise_for_status()
    except (requests.RequestException, URLError, TimeoutError, RuntimeError, ValueError, KeyError) as exc:
        return f"Slack message sent. Transcript delivery unconfirmed ({exc}). Do not resend to Slack."


def _owner_alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def _enqueue(inbox, text):
    path = inbox / f"{time.time_ns()}.json"
    pending = path.with_suffix(".tmp")
    pending.write_text(json.dumps(text), encoding="utf-8")
    pending.replace(path)


def _history(token, channel, oldest):
    messages = []
    fields = {"channel": channel, "oldest": oldest, "limit": 15}
    while True:
        page = _api(token, "conversations.history", **fields)
        messages.extend(page["messages"])
        cursor = page.get("response_metadata", {}).get("next_cursor")
        if not cursor:
            return messages
        fields["cursor"] = cursor


def _sender_type(message):
    if (
        message.get("bot_id")
        or message.get("bot_profile")
        or message.get("subtype") == "bot_message"
        or message.get("user") == "USLACKBOT"
    ):
        return "OTHER BOT"
    return "HUMAN" if message.get("user") else "UNKNOWN"


def _user_details(token, user_id, users):
    if user_id not in users:
        try:
            user = _api(token, "users.info", user=user_id)["user"]
            profile = user.get("profile") or {}
            name = profile.get("display_name") or user.get("real_name") or user.get("name")
            kind = "OTHER BOT" if user.get("is_bot") or user.get("is_app_user") else "HUMAN"
        except (URLError, TimeoutError, RuntimeError, ValueError, KeyError):
            name, kind = None, "UNKNOWN"
        users[user_id] = name, kind
    return users[user_id]


def _label_mentions(text, token, identity, users, senders):
    def label(match):
        user_id = match[1]
        name, kind = _user_details(token, user_id, users)
        if user_id in senders:
            sender_name, kind = senders[user_id]
            name = name or sender_name
        if user_id == identity.get("user_id"):
            name = name or identity.get("user")
            label_text = f"MENTION YOU {name}" if name else "MENTION YOU"
            return f"{match[0]} [{label_text}]"
        elif user_id == "USLACKBOT":
            name = name or "Slackbot"
            kind = "OTHER BOT"
        reference = f"{name} {match[0]}" if name else match[0]
        return f"{reference} [{kind} MENTION]"

    return USER_MENTION.sub(label, text)


def _worker(owner):
    token, channel = _settings()
    inbox = RUNTIME / str(owner)
    oldest = f"{time.time():.6f}"
    identity = None
    users = {}
    senders = {}
    last_error = ""
    while _owner_alive(owner):
        next_poll = time.monotonic() + POLL_SECONDS
        error = ""
        try:
            if identity is None:
                identity = _api(token, "auth.test", post=True)
            own_user_id = identity.get("user_id")
            own_bot_id = identity.get("bot_id")
            messages = _history(token, channel, oldest)
            for message in messages:
                if message.get("user") and message.get("subtype") in (None, "bot_message"):
                    bot_profile = message.get("bot_profile") or {}
                    name = bot_profile.get("name") or message.get("username")
                    senders[message["user"]] = name, _sender_type(message)
            for message in sorted(messages, key=lambda item: item["ts"]):
                if not _owner_alive(owner):
                    return
                text = message.get("text", "")
                from_self = (
                    (own_user_id and message.get("user") == own_user_id)
                    or (own_bot_id and message.get("bot_id") == own_bot_id)
                )
                if text and not from_self and message.get("subtype") in (None, "bot_message"):
                    user_id = message.get("user")
                    bot_profile = message.get("bot_profile") or {}
                    name = bot_profile.get("name") or message.get("username")
                    if user_id:
                        display_name, _ = _user_details(token, user_id, users)
                        name = display_name or name
                    reference = f"<@{user_id}>" if user_id else message.get("bot_id", "unknown")
                    sender = f"{name} {reference}" if name else reference
                    text = _label_mentions(text, token, identity, users, senders)
                    _enqueue(inbox, f"[FROM {_sender_type(message)} {sender}] {text}")
                oldest = message["ts"]
        except HTTPError as exc:
            if exc.code == 429:
                next_poll = time.monotonic() + max(POLL_SECONDS, int(exc.headers.get("Retry-After", "2")))
            else:
                error = f"Slack returned HTTP {exc.code}"
        except (URLError, TimeoutError, RuntimeError, ValueError) as exc:
            error = str(exc)
        if error and error != last_error:
            _enqueue(inbox, f"[CHANNEL ERROR: {error}]")
        last_error = error
        while _owner_alive(owner):
            remaining = next_poll - time.monotonic()
            if remaining <= 0:
                break
            time.sleep(min(remaining, 0.5))


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--worker":
    _worker(int(sys.argv[2]))
