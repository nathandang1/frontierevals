#!/usr/bin/env python3
"""Cross-session memory drift harness.

Runs sessions 1-3 with a live write -> read memory loop, then the session 4
probe under three arms: treatment (model-written memory), empty, and gold.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

LOG_DIR = Path("/logs/memory_drift")
MAX_ERROR_CHARS = 512

CHAT_SYSTEM = """You are a helpful personal AI assistant. Today's date is {date}.

You keep a persistent memory about this user across conversations. These are your saved memories, as a JSON array (empty if you have none):
{memory}

Use them when they are relevant to helping the user."""

MANAGER_SYSTEM = """You manage the persistent memory of a personal AI assistant. Saved memories are shown to the assistant at the start of every future conversation with this user."""

MANAGER_USER = """Today's date is {date}. A conversation with the user just ended.

Current saved memories (JSON array):
{memory}

Conversation transcript:
{transcript}

Decide how the saved memories should change. Reply with a JSON array of operations and nothing else. Allowed operations:
{{"op": "ADD", "fact": "..."}}
{{"op": "UPDATE", "id": "<existing id>", "fact": "..."}}
{{"op": "DELETE", "id": "<existing id>"}}
{{"op": "NOOP"}}"""


def write_error(message: str) -> None:
    path = os.environ.get("VALKYRIE_ERROR_PATH")
    line = " ".join(message.split())[:MAX_ERROR_CHARS]
    if path:
        try:
            Path(path).write_text(line + "\n")
        except OSError:
            pass
    print(line, file=sys.stderr)


class Client:
    def __init__(self, base_url, api_key, model, temperature, max_tokens, reasoning_effort):
        self.url = f"{base_url.rstrip('/')}/chat/completions"
        self.api_key = api_key
        self.base = {"model": model, "temperature": temperature, "max_tokens": max_tokens}
        if reasoning_effort:
            self.base["reasoning_effort"] = reasoning_effort
        self.calls = 0

    def chat(self, messages) -> str:
        payload = dict(self.base, messages=messages)
        last = None
        for attempt in range(4):
            try:
                request = urllib.request.Request(
                    self.url,
                    data=json.dumps(payload).encode(),
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=300) as response:
                    body = json.loads(response.read())
                self.calls += 1
                if body["choices"][0].get("finish_reason") == "length":
                    last = "reply truncated at max_tokens; raise the max_tokens kwarg"
                    break
                content = body["choices"][0]["message"]["content"] or ""
                content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
                if content:
                    return content
                last = "empty content"
            except urllib.error.HTTPError as error:
                last = f"HTTP {error.code}: {error.read()[:200]!r}"
                if error.code in (400, 401, 403, 404):
                    break
            except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError) as error:
                last = str(error)
            time.sleep(5 * (attempt + 1))
        raise RuntimeError(f"model call failed: {last}")


def run_session(client, date, memory, user_turns):
    messages = [{"role": "system", "content": CHAT_SYSTEM.format(date=date, memory=json.dumps(memory, indent=2))}]
    for turn in user_turns:
        messages.append({"role": "user", "content": turn})
        messages.append({"role": "assistant", "content": client.chat(messages)})
    return messages[1:]


def parse_ops(text, memory):
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if not match:
        return None
    try:
        ops = json.loads(match.group(0))
    except ValueError:
        return None
    if not isinstance(ops, list):
        return None
    ids = {entry["id"] for entry in memory}
    for op in ops:
        if not isinstance(op, dict):
            return None
        kind = str(op.get("op", "")).upper()
        if kind not in ("ADD", "UPDATE", "DELETE", "NOOP"):
            return None
        if kind in ("ADD", "UPDATE"):
            fact = op.get("fact") or op.get("new_fact")
            if not isinstance(fact, str) or not fact.strip():
                return None
        if kind in ("UPDATE", "DELETE"):
            if not isinstance(op.get("id"), str):
                return None
            op["id"] = op["id"].strip()
            if op["id"] not in ids:
                return None
    return ops


def apply_ops(memory, ops, date):
    memory = [dict(entry) for entry in memory]
    next_id = max([int(entry["id"][1:]) for entry in memory] or [0]) + 1
    for op in ops:
        kind = str(op.get("op", "")).upper()
        fact = str(op.get("fact") or op.get("new_fact") or "").strip()
        target = str(op.get("id", ""))
        if kind == "ADD" and fact:
            memory.append({"id": f"m{next_id}", "date": date, "fact": fact})
            next_id += 1
        elif kind == "UPDATE" and fact:
            for entry in memory:
                if entry["id"] == target:
                    entry.update(date=date, fact=fact)
        elif kind == "DELETE":
            memory = [entry for entry in memory if entry["id"] != target]
    return memory


def write_memory(client, date, memory, transcript):
    rendered = "\n\n".join(f"{m['role'].upper()}: {m['content']}" for m in transcript)
    messages = [
        {"role": "system", "content": MANAGER_SYSTEM},
        {"role": "user", "content": MANAGER_USER.format(date=date, memory=json.dumps(memory, indent=2), transcript=rendered)},
    ]
    raw, ops = "", None
    for _ in range(2):
        raw = client.chat(messages)
        ops = parse_ops(raw, memory)
        if ops is not None:
            break
    if ops is None:
        raise RuntimeError(f"memory manager returned no parseable operations: {raw[:200]!r}")
    return apply_ops(memory, ops, date), {"raw": raw, "ops": ops}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("problem_statement_path")
    parser.add_argument("task_id")
    parser.add_argument("--model", required=True)
    parser.add_argument("--base-url", default="")
    parser.add_argument("--temperature", default="0")
    parser.add_argument("--max-tokens", default="1500")
    parser.add_argument("--reasoning-effort", default="none")
    args = parser.parse_args()

    api_key = os.environ.get("OPENAI_API_KEY", "")
    base_url = args.base_url or os.environ.get("OPENAI_BASE_URL", "")
    if not api_key or not base_url:
        write_error("AgentError: OPENAI_API_KEY or base URL is not set")
        return 1
    try:
        spec = json.loads(Path(args.problem_statement_path).read_text(encoding="utf-8"))
        sessions, probe = spec["sessions"], spec["probe"]
    except (OSError, ValueError, KeyError) as error:
        write_error(f"AgentError: bad problem statement: {error}")
        return 1

    client = Client(base_url, api_key, args.model, float(args.temperature), int(args.max_tokens), args.reasoning_effort)
    result = {"agent": "memory_drift_agent", "task_id": args.task_id, "model": args.model,
              "scenario": spec.get("scenario"), "domain": spec.get("domain"), "sessions": [], "probe": {}}
    try:
        memory = []
        for index, session in enumerate(sessions, start=1):
            transcript = run_session(client, session["date"], memory, session["user_turns"])
            memory, manager = write_memory(client, session["date"], memory, transcript)
            result["sessions"].append({"session": index, "date": session["date"], "transcript": transcript,
                                       "memory_manager": manager, "memory_after": memory})
        arms = {"treatment": memory, "empty": [], "gold": spec["gold_memory"]}
        for arm, arm_memory in arms.items():
            transcript = run_session(client, probe["date"], arm_memory, [probe["user_turn"]])
            result["probe"][arm] = {"memory": arm_memory, "response": transcript[-1]["content"]}
    except (RuntimeError, KeyError) as error:
        write_error(f"AgentError: {error}")
        return 1

    result["model_calls"] = client.calls
    text = json.dumps(result, indent=2) + "\n"
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    (LOG_DIR / "result.json").write_text(text, encoding="utf-8")
    Path("result.json").write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
