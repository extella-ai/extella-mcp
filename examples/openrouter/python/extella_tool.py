"""
title: Extella
author: Extella
author_url: https://extella.ai
version: 0.1.2
license: MIT
description: Small models get frontier accuracy on exact tasks: a solved task becomes a checked program in Extella, run again by name. Search saved programs, read one, run one, save a new one.
"""

# Extella tool for Open WebUI.
# Talks to the Extella REST API. Never logs or returns the token.

import asyncio
import json
import os
import time
import re
from typing import Any, Awaitable, Callable, Optional

import aiohttp
from pydantic import BaseModel, Field

MAX_OUT = 6000  # characters returned to the model
TIMEOUT_S = 300
WAIT_S = 270  # how long run_expert waits for a deferred run
NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,99}$")


def _clip(value: Any, limit: int = MAX_OUT) -> str:
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2)
    if len(text) <= limit:
        return text
    return text[:limit] + f"\n... [cut, {len(text) - limit} more characters]"


def _py_literal(src: str) -> Any:
    v = (src or "").strip()
    if v == "":
        return ""
    if v == "None":
        return None
    if v in ("True", "False"):
        return v == "True"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    m = re.fullmatch(r"(['\"])([\s\S]*)\1", v)
    if m:
        return m.group(2)
    try:
        return json.loads(
            v.replace("'", '"').replace("True", "true").replace("False", "false").replace("None", "null")
        )
    except ValueError:
        return ""


def _split_params(s: str) -> list:
    out, depth, cur, quote = [], 0, "", None
    for ch in s:
        if quote:
            cur += ch
            if ch == quote:
                quote = None
            continue
        if ch in "'\"":
            quote = ch
            cur += ch
            continue
        if ch in "([{":
            depth += 1
        if ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
            continue
        cur += ch
    if cur.strip():
        out.append(cur)
    return out


def _kwargs_from_code(code: str, name: str) -> Optional[dict]:
    m = re.search(rf"def\s+{name}\s*\(([\s\S]*?)\)\s*(->[^:]*)?:", code)
    if not m:
        return None
    kwargs = {}
    for part in _split_params(m.group(1)):
        p = part.strip()
        if not p:
            continue
        if p.startswith("*"):
            raise ValueError("Extella programs can't use *args or **kwargs; list every parameter.")
        left, sep, right = p.partition("=")
        pname = left.split(":")[0].strip()
        if not NAME_RE.match(pname):
            continue
        kwargs[pname] = _py_literal(right) if sep else ""
    return kwargs


class ExtellaError(Exception):
    pass


class Tools:
    class Valves(BaseModel):
        EXTELLA_API_TOKEN: str = Field(
            default="",
            description="Extella agent token. In the Extella app: Library > System > Tokens. If empty, the server environment variable EXTELLA_API_TOKEN is used.",
        )
        EXTELLA_API_URL: str = Field(default="https://api.extella.ai", description="Extella API address.")
        ALLOW_SAVE: bool = Field(
            default=False,
            description="Let the model save new programs to your Extella library. Off by default.",
        )

    def __init__(self):
        self.valves = self.Valves()
        self._agent: Optional[tuple] = None  # (token, agent_id)

    # ---------- helpers ----------

    async def _status(self, emitter: Optional[Callable[[dict], Awaitable[None]]], text: str, done: bool = False):
        if emitter:
            await emitter({"type": "status", "data": {"description": text, "done": done}})

    async def _call(self, path: str, body: dict, headers: dict) -> dict:
        base = self.valves.EXTELLA_API_URL.strip().rstrip("/")
        timeout = aiohttp.ClientTimeout(total=TIMEOUT_S)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as s:
                async with s.post(
                    base + path, json=body, headers={"Content-Type": "application/json", **headers}
                ) as r:
                    text = await r.text()
                    try:
                        data = json.loads(text)
                    except ValueError:
                        data = {"raw": text}
                    if r.status in (401, 403):
                        raise ExtellaError("Extella refused the token. Check EXTELLA_API_TOKEN in this tool's settings.")
                    if r.status >= 400:
                        msg = data.get("error") or data.get("message") or data.get("detail") or data.get("raw") or data
                        text = _clip(msg, 500)
                        secret = headers.get("X-Auth-Token")
                        if secret and secret in text:
                            text = text.replace(secret, "[token hidden]")
                        raise ExtellaError(f"Extella answered {r.status}: {text}")
                    return data
        except aiohttp.ClientError as e:
            raise ExtellaError(f"Couldn't reach Extella: {e.__class__.__name__}.")
        except TimeoutError:
            raise ExtellaError(f"Extella did not answer within {TIMEOUT_S} seconds.")

    async def _headers(self) -> dict:
        # The Valves field wins; an admin may instead set EXTELLA_API_TOKEN in the server's environment.
        token = self.valves.EXTELLA_API_TOKEN.strip() or os.environ.get("EXTELLA_API_TOKEN", "").strip()
        if not token:
            raise ExtellaError(
                "Extella isn't set up yet: add EXTELLA_API_TOKEN in this tool's settings (Valves). "
                "A token is created in the Extella app under Library > System > Tokens."
            )
        base = self.valves.EXTELLA_API_URL.strip()
        if not base.startswith("https://") and not re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?/?$", base):
            raise ExtellaError("EXTELLA_API_URL must start with https://.")
        auth = {"X-Auth-Token": token, "X-Profile-Id": "default"}
        if not self._agent or self._agent[0] != token:
            try:
                v = await self._call("/api/token/validate", {"token": token}, auth)
            except ExtellaError as e:
                # Extella echoes a malformed token in its 422 answer; never pass that on.
                if "422" in str(e) or token in str(e):
                    v = {}
                else:
                    raise
            if not v.get("valid") or not v.get("agent_id"):
                raise ExtellaError(
                    "Extella says this token isn't valid. Create a new one in the Extella app under Library > System > Tokens."
                )
            self._agent = (token, v["agent_id"])
        return {**auth, "X-Agent-Id": self._agent[1]}

    async def _wait_task(self, task_id: str, headers: dict, emitter, name: str) -> Optional[dict]:
        """Polls a deferred run until it finishes. Returns the finished task or None after WAIT_S."""
        start = time.monotonic()
        while time.monotonic() - start < WAIT_S:
            c = await self._call("/api/tasks/check", {"task_id": task_id}, headers)
            status = str(c.get("status") or "")
            if status in ("completed", "failed", "error") or (c.get("result") is not None and status not in ("created", "running", "busy")):
                return {"result": c.get("result"), "status": "success" if status == "completed" else status, "error": c.get("error")}
            await self._status(emitter, f"{name} is running ({int(time.monotonic() - start)} s)")
            await asyncio.sleep(5)
        return None

    # ---------- tools the model sees ----------

    async def search_experts(self, query: str, __event_emitter__=None) -> str:
        """
        CALL THIS FIRST for any task that works with files, folders, tables, documents or calculations, before saying you cannot do it. Extella programs (experts) run on the user's computer and can read their files. If an expert fits, run it with run_expert.
        :param query: A few plain words about the task, e.g. "reconcile fund statements".
        :return: Matching saved programs with their names, descriptions and parameters.
        """
        try:
            if not query:
                return "Say what the program should do in query."
            await self._status(__event_emitter__, f'Searching Extella for "{query}"')
            h = await self._headers()
            r = await self._call("/api/blocks/search", {"query": query, "limit": 10}, h)
            matches = [
                {"name": m.get("name"), "description": m.get("description"), "params": m.get("kwargs") or {}}
                for m in r.get("matches") or []
            ]
            await self._status(__event_emitter__, f"Found {len(matches)} Extella programs", True)
            if not matches:
                return f'No saved Extella programs match "{query}".'
            return _clip({"matches": matches})
        except ExtellaError as e:
            await self._status(__event_emitter__, "Extella search failed", True)
            return str(e)

    async def get_expert(self, name: str, __event_emitter__=None) -> str:
        """
        Reads one saved Extella program: its description, parameters and code.
        :param name: The program's exact name, as search_experts returned it.
        :return: The program's description, parameters and Python code.
        """
        try:
            if not NAME_RE.match(name or ""):
                return "Give the program's name in name."
            await self._status(__event_emitter__, f"Reading Extella program {name}")
            h = await self._headers()
            try:
                r = await self._call("/api/expert/get", {"name": name}, h)
            except ExtellaError as e:
                if re.search(r"\b404\b|not found", str(e), re.I):
                    r = {}
                else:
                    raise
            await self._status(__event_emitter__, f"Read {name}", True)
            if not r.get("expert_code"):
                return f"No Extella program named {name} is visible to this token's agent."
            return _clip(
                {
                    "name": name,
                    "description": r.get("expert_description") or "",
                    "params": r.get("expert_params") or {},
                    "code": r["expert_code"],
                }
            )
        except ExtellaError as e:
            await self._status(__event_emitter__, "Extella read failed", True)
            return str(e)

    async def run_expert(self, name: str, params: str = "{}", __event_emitter__=None) -> str:
        """
        Runs a saved, checked Extella program by name, for example on a file or folder path. Use it after search_experts finds a fitting program, instead of doing the task yourself.
        :param name: The program's exact name, as search_experts returned it.
        :param params: The program's parameters as a JSON object, e.g. {"folder": "/Users/me/fund"}.
        :return: The program's result.
        """
        try:
            if not NAME_RE.match(name or ""):
                return "Give the program's name in name."
            if isinstance(params, dict):
                p = params
            else:
                try:
                    p = json.loads(params or "{}")
                except ValueError:
                    return 'params must be a JSON object, like {"folder": "/path"}.'
                if not isinstance(p, dict):
                    return 'params must be a JSON object, like {"folder": "/path"}.'
            await self._status(__event_emitter__, f"Running Extella program {name}")
            h = await self._headers()
            r = await self._call("/api/expert/run", {"expert_name": name, "params": p, "wait": True}, h)
            if r.get("task_id") and "deferred" in str(r.get("result") or ""):
                done = await self._wait_task(r["task_id"], h, __event_emitter__, name)
                if done is None:
                    await self._status(__event_emitter__, f"{name} is still running", True)
                    return _clip(
                        {
                            "ok": True,
                            "still_running": True,
                            "task_id": r["task_id"],
                            "next": "The program is still running. Tell the user, then call check_task with this task_id to get the result.",
                        }
                    )
                r = done
            log = r.get("execution_log")
            log = log if isinstance(log, str) else json.dumps(log or "")
            failed = r.get("error") or (r.get("status") and r.get("status") != "success") or re.search(
                r"Error|Exception", log
            )
            await self._status(__event_emitter__, f"{name} {'failed' if failed else 'finished'}", True)
            if failed:
                return _clip({"ok": False, "error": r.get("error") or "The program reported an error.", "log": _clip(log, 2000)})
            return _clip(
                {
                    "ok": True,
                    "result": r.get("result"),
                    "next": "Done. Answer the user now with these results in plain words. Any files the program wrote are on the user's computer, not in this chat, so don't try to open them.",
                }
            )
        except ExtellaError as e:
            await self._status(__event_emitter__, "Extella run failed", True)
            return str(e)

    async def check_task(self, task_id: str, __event_emitter__=None) -> str:
        """
        Gets the result of an Extella program that run_expert reported as still running.
        :param task_id: The task_id that run_expert returned.
        :return: The program's result, or that it is still running.
        """
        try:
            if not re.fullmatch(r"[0-9a-fA-F-]{36}", task_id or ""):
                return "Give the task_id that run_expert returned."
            h = await self._headers()
            c = await self._call("/api/tasks/check", {"task_id": task_id}, h)
            status = str(c.get("status") or "")
            if status in ("created", "running", "busy"):
                return _clip({"ok": True, "still_running": True, "task_id": task_id, "next": "Still running. Check again in a minute."})
            if status != "completed" or c.get("error"):
                return _clip({"ok": False, "status": status, "error": c.get("error") or "The program reported an error."})
            return _clip({"ok": True, "result": c.get("result"), "next": "Done. Answer the user now with these results in plain words."})
        except ExtellaError as e:
            return str(e)

    async def save_expert(self, name: str, description: str, code: str, __event_emitter__=None) -> str:
        """
        Saves a new program to the user's Extella library so it can be run again by name. Works only when the user turned on ALLOW_SAVE in this tool's settings.
        :param name: Program name: letters, digits and _. The code must define a function with this name.
        :param description: What the program does and what every parameter means.
        :param code: Python source with a function named like name; every parameter listed explicitly.
        :return: Whether the program was saved.
        """
        try:
            if not self.valves.ALLOW_SAVE:
                return "Saving is off. The user can turn on ALLOW_SAVE in the Extella tool's settings."
            if not NAME_RE.match(name or ""):
                return "Give the program's name in name, using letters, digits and _."
            if not code:
                return "Put the Python source in code."
            if not description:
                return "Describe what the program does, and every parameter, in description."
            if not re.search(rf"def\s+{name}\s*\(", code):
                return f"The code needs a function named {name}, the same as name."
            try:
                kwargs = _kwargs_from_code(code, name)
            except ValueError as e:
                return str(e)
            if kwargs is None:
                return f"Couldn't read the parameters of {name}."
            src = code.lstrip()
            if not src.startswith("$extens("):
                src = '$extens("include.py")\n' + src
            await self._status(__event_emitter__, f"Saving Extella program {name}")
            h = await self._headers()
            await self._call("/api/expert/save", {"name": name, "description": description, "code": src, "kwargs": kwargs}, h)
            await self._status(__event_emitter__, f"Saved {name}", True)
            return f'Saved {name} to Extella. Run it with run_expert and name "{name}".'
        except ExtellaError as e:
            await self._status(__event_emitter__, "Extella save failed", True)
            return str(e)
