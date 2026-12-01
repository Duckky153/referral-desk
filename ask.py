"""Sends one page image to one model, once, and checks the call.

Claude (the reader): `claude -p` with only its Read tool, customizations off, an allow-listed environment, in a fresh
empty folder holding only doc.png. Every call is checked: the tools offered, every tool use (Read of doc.png only),
the model, and that the plan's extra usage is switched off. A breach stops the run; it is never counted as a misread.

Codex (the double-read): `codex exec` with the image attached, read-only, ephemeral, user config ignored, no web
search, the features in settings.json switched off, from one throwaway Codex home per run and an empty folder per call.

Raw streams stay private in local/raw/; the public record keeps only the structured answer and whitelisted fields.
"""
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import time

HERE = pathlib.Path(__file__).resolve().parent
SETTINGS = json.loads((HERE / "settings.json").read_text())
CALLS = HERE / "local" / "calls.jsonl"
RUN1_CALLS = HERE / "local" / "run1" / "local" / "calls.jsonl"   # the first run's log, archived
RUN = "run2"
PATH = "/usr/bin:/bin:/usr/sbin:/sbin:/opt/homebrew/bin:" + str(pathlib.Path.home() / "bin")
LIMIT_TEXT = re.compile(r"usage limit|rate limit|limit reached|hit your (?:usage )?limit|quota|too many requests|\b429\b|"
                        r"out of (?:usage|credits)|try again (?:in|at|later)", re.I)


class Stop(RuntimeError):
    """Something that must stop the whole run (isolation breach, money risk, privacy)."""


class Retry(RuntimeError):
    """A call that failed in a way worth one unchanged retry (no structured output, timeout)."""


class Limit(RuntimeError):
    """A usage limit: the queue pauses; nothing is counted."""


def sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def bar():
    """The bar T, set by practice.py bar from the written rule (runs/bar.json)."""
    return json.loads((HERE / "runs" / "bar.json").read_text())["T"]


class CapReached(Exception):
    """A cap from settings.json was reached: the run stops (never turned into a result)."""


def _lines(path):
    out = []
    if path.exists():
        for line in path.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return [r for r in out if r.get("outcome") != "limit"]


def _is_claude(r):
    return r.get("kind") == "read" or (r.get("kind") == "probe" and "models" in r)


def _is_codex(r):
    return r.get("kind") in ("audit", "audit-crop") or (r.get("kind") == "probe" and "model_requested" in r)


def usage():
    """Calls so far: this run, and the whole build (the first run's archived log plus this one)."""
    cur, old = _lines(CALLS), _lines(RUN1_CALLS)
    return {"claude_run2": sum(map(_is_claude, cur)), "codex_run2": sum(map(_is_codex, cur)),
            "claude_build": sum(map(_is_claude, cur + old)), "codex_build": sum(map(_is_codex, cur + old)),
            "usd_build": round(sum((r.get("notional_usd") or 0) for r in cur + old), 4)}


def cap_check(tool):
    caps, u = SETTINGS["caps"], usage()
    if tool == "claude":
        if u["claude_run2"] >= caps["run2"]["claude_reads"] or u["claude_build"] >= caps["build"]["claude_reads"]:
            raise CapReached(f"Claude read cap reached ({u['claude_run2']} this run, {u['claude_build']} in all)")
        if u["usd_build"] >= caps["build"]["claude_list_usd"]:
            raise CapReached(f"list-price cap reached (${u['usd_build']:.2f})")
    else:
        if u["codex_run2"] >= caps["run2"]["codex_calls"] or u["codex_build"] >= caps["build"]["codex_calls"]:
            raise CapReached(f"Codex call cap reached ({u['codex_run2']} this run, {u['codex_build']} in all)")
    return u


def log_call(rec):
    rec["run"] = RUN
    CALLS.parent.mkdir(parents=True, exist_ok=True)
    with CALLS.open("a") as f:
        f.write(json.dumps(rec) + "\n")


def calls_made(kind):
    if not CALLS.exists():
        return 0
    n = 0
    for line in CALLS.read_text().splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("kind") == kind and r.get("outcome") != "limit":
            n += 1
    return n


def run(cmd, stdin, env, cwd, timeout):
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
                         cwd=cwd)
    try:
        out, err = p.communicate(stdin, timeout=timeout)
        return p.returncode, out, err, False
    except subprocess.TimeoutExpired:
        for sig, wait in ((2, 10), (15, 5)):
            try:
                p.send_signal(sig)
                out, err = p.communicate(timeout=wait)
                return p.returncode, out, err, True
            except subprocess.TimeoutExpired:
                continue
        p.kill()
        out, err = p.communicate()
        return -9, out, err, True


def save_raw(name, raw):
    d = HERE / "local" / "raw"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{name}.json").write_text(json.dumps(raw))


# ------------------------------------------------------------------ Claude

def env_claude():
    env = {k: os.environ[k] for k in ("HOME", "USER", "LOGNAME", "CLAUDE_CONFIG_DIR", "TMPDIR") if k in os.environ}
    env.update({"PATH": PATH, "LANG": "en_US.UTF-8", "TERM": "dumb", "TZ": "UTC", "DISABLE_AUTOUPDATER": "1"})
    return env


def claude_cmd(model, effort, system, schema):
    return ["claude", "-p", "--model", model, "--effort", effort, "--system-prompt", system,
            "--tools", "Read", "--allowedTools", "Read", "--permission-mode", "dontAsk", "--permission-prompts", "none",
            "--safe-mode", "--restricted", "--strict-mcp-config", "--disable-slash-commands", "--no-chrome",
            "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--json-schema", schema]


def parse_claude(stream):
    out = {"init": None, "tool_uses": [], "result": None, "rate": []}
    for line in stream.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        if t == "system" and ev.get("subtype") == "init":
            out["init"] = ev
        elif t == "assistant":
            for c in ev.get("message", {}).get("content", []) or []:
                if c.get("type") == "tool_use":
                    out["tool_uses"].append({"name": c.get("name"), "input": c.get("input") or {}})
        elif t == "rate_limit_event":
            out["rate"].append(ev.get("rate_limit_info") or ev)
        elif t == "result":
            out["result"] = ev
    return out


def rate_problem(events):
    for ev in events:
        if not isinstance(ev, dict):
            continue
        if ev.get("status") not in (None, "allowed", "allowed_warning"):
            return "limit"
        if ev.get("isUsingOverage"):
            return "overage in use"
        if ev.get("overageStatus") not in (None, "rejected"):
            return "overage not switched off"
    return None


def claude_read(image, prompt, schema_path, workdir, kind, name):
    """One read of one page. Returns (structured output, record). Raises Stop, Limit or Retry."""
    cfg = SETTINGS["reader"]
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    shutil.copyfile(image, workdir / "doc.png")
    schema = pathlib.Path(schema_path).read_text()
    cmd = claude_cmd(cfg["model"], cfg["effort"], cfg["system"], schema)
    t0 = time.time()
    code, out, err, timed_out = run(cmd, prompt, env_claude(), workdir, cfg["timeout_s"])
    save_raw(name, {"stdout": out, "stderr": err, "exit": code})
    p = parse_claude(out)
    res = p["result"] or {}
    models = sorted((res.get("modelUsage") or {}).keys())
    rec = {"t": now(), "kind": kind, "name": name, "ms": int((time.time() - t0) * 1000), "models": models,
           "notional_usd": res.get("total_cost_usd"), "usage": res.get("usage"), "outcome": None,
           "page_sha": sha(pathlib.Path(image).read_bytes()), "prompt_sha": sha(prompt)}
    init = p["init"] or {}
    tools = sorted(init.get("tools") or [])
    rp = rate_problem(p["rate"])
    try:
        if rp in ("overage in use", "overage not switched off"):
            raise Stop("Claude's plan could charge for extra usage: " + rp)
        if rp == "limit" or LIMIT_TEXT.search((err or "") + " " + str(res.get("result") or "")):
            raise Limit("usage limit")
        if init and tools != ["Read", "StructuredOutput"]:
            raise Stop(f"tools offered were {tools}, not only Read and the structured answer")
        if init and (init.get("mcp_servers") or []):
            raise Stop("an MCP server was loaded")
        for u in p["tool_uses"]:
            if u["name"] == "StructuredOutput":
                continue
            fp = str(u["input"].get("file_path") or "")
            if u["name"] != "Read" or pathlib.Path(fp).name != "doc.png" or (fp.startswith("/") and pathlib.Path(fp).parent.resolve() != workdir.resolve()):
                raise Stop(f"a tool call outside the page: {u['name']} {fp[:80]}")
        if timed_out:
            raise Retry("timed out")
        if code != 0 or not p["result"] or res.get("is_error"):
            raise Retry(f"error result (exit {code})")
        if not p["rate"]:
            raise Stop("no rate-limit event, so overage can't be checked")
        if cfg["model"] not in models:
            raise Stop(f"reported models {models}, not {cfg['model']}")
        if not any(u["name"] == "Read" for u in p["tool_uses"]) and cfg.get("route") == "read_tool":
            raise Retry("the page was never opened")
        so = res.get("structured_output")
        if not so:
            raise Retry("no structured output")
        rec["outcome"] = "ok"
        return so, rec
    except Limit:
        rec["outcome"] = "limit"
        raise
    except Retry as e:
        rec["outcome"] = f"retry: {e}"
        raise
    except Stop as e:
        rec["outcome"] = f"stop: {e}"
        raise
    finally:
        log_call(rec)
        shutil.rmtree(workdir, ignore_errors=True)


# ------------------------------------------------------------------ Codex

class CodexHome:
    """One throwaway Codex home for a run, holding only a copy of the existing sign-in. If Codex refreshes the copy,
    the new file is copied back atomically (the old one kept beside it). Removed on exit."""

    def __init__(self, root):
        self.root = pathlib.Path(root)
        self.home = self.root / "home"
        self.codex_home = self.root / "codex-home"
        self.real = pathlib.Path.home() / ".codex" / "auth.json"

    def __enter__(self):
        for d in (self.home, self.codex_home):
            d.mkdir(parents=True, exist_ok=True)
        self.copy = self.codex_home / "auth.json"
        shutil.copyfile(self.real, self.copy)
        os.chmod(self.copy, 0o600)
        self.fp = sha(self.copy.read_bytes())
        self.real_fp = sha(self.real.read_bytes())
        return self

    def after_call(self):
        if (self.codex_home / "cache" / "codex_apps_tools").exists():
            raise Stop("Codex fetched the account's apps tool list")
        new = sha(self.copy.read_bytes())
        if new != self.fp:
            if sha(self.real.read_bytes()) != self.real_fp:
                raise Stop("both the Codex sign-in and the run's copy changed; nothing copied back")
            backup = self.real.with_name("auth.json.before-referral-desk")
            if not backup.exists():
                shutil.copyfile(self.real, backup)
                os.chmod(backup, 0o600)
            tmp = self.real.with_name("auth.json.referral-desk-tmp")
            shutil.copyfile(self.copy, tmp)
            os.chmod(tmp, 0o600)
            os.replace(tmp, self.real)
            self.fp = new
            self.real_fp = sha(self.real.read_bytes())

    def __exit__(self, *exc):
        try:
            if self.copy.exists():
                self.copy.unlink()
        finally:
            shutil.rmtree(self.root, ignore_errors=True)
        return False


def parse_codex(log):
    out = {"items": [], "answer": None, "usage": None, "failed": False, "messages": []}
    for line in log.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        t = ev.get("type")
        if t in ("turn.failed", "error"):
            out["failed"] = True
            e = ev.get("error") if isinstance(ev.get("error"), dict) else {}
            out["messages"].append(str(ev.get("message") or e.get("message") or ""))
        elif t == "turn.completed":
            out["usage"] = ev.get("usage")
        elif t == "item.completed":
            item = ev.get("item") or {}
            out["items"].append(item.get("type"))
            if item.get("type") == "agent_message":
                out["answer"] = item.get("text")
            elif item.get("type") == "error":
                out["messages"].append(str(item.get("message") or ""))
    return out


def codex_read(image, prompt, schema_path, workdir, home, kind, name):
    cfg = SETTINGS["double_read"]
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True)
    img = workdir.parent / f"{workdir.name}.png"
    shutil.copyfile(image, img)
    page_sha = sha(pathlib.Path(image).read_bytes())
    last = workdir.parent / f"{workdir.name}-last.txt"
    cmd = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
           "-s", "read-only", "-C", str(workdir), "-m", cfg["model"], "-c", f"model_reasoning_effort={cfg['effort']}",
           "--color", "never", "--output-schema", str(schema_path), "-o", str(last), f"--image={img}"]
    for f in cfg["disable"]:
        cmd += ["--disable", f]
    for c in cfg.get("config", []):
        cmd += ["-c", c]
    cmd += ["-"]
    env = {"PATH": PATH, "HOME": str(home.home), "CODEX_HOME": str(home.codex_home), "LANG": "en_US.UTF-8",
           "TERM": "dumb", "TZ": "UTC"}
    t0 = time.time()
    code, out, err, timed_out = run(cmd, prompt, env, workdir, cfg["timeout_s"])
    lastmsg = last.read_text() if last.exists() else None
    for f in (last, img):
        if f.exists():
            f.unlink()
    shutil.rmtree(workdir, ignore_errors=True)
    home.after_call()
    save_raw(name, {"stdout": out, "stderr": err, "exit": code, "last": lastmsg})
    p = parse_codex(out)
    rec = {"t": now(), "kind": kind, "name": name, "ms": int((time.time() - t0) * 1000), "usage": p["usage"],
           "model_requested": cfg["model"], "outcome": None, "page_sha": page_sha, "prompt_sha": sha(prompt)}
    try:
        extra = [i for i in p["items"] if i not in cfg["allowed_items"]]
        if extra:
            raise Stop(f"Codex used an item outside the allowed set: {sorted(set(extra))}")
        if p["failed"] or code != 0:
            if LIMIT_TEXT.search((err or "") + " " + " ".join(p["messages"])):
                raise Limit("usage limit")
            raise Retry(f"tool error (exit {code}): {' '.join(p['messages'])[:200]}")
        if timed_out:
            raise Retry("timed out")
        if (p["usage"] or {}).get("input_tokens", 0) > cfg["max_input_tokens"]:
            raise Stop("Codex read more input tokens than the ceiling")
        try:
            ans = json.loads(p["answer"] or "")
        except ValueError:
            raise Retry("no structured answer")
        rec["outcome"] = "ok"
        return ans, rec
    except Limit:
        rec["outcome"] = "limit"
        raise
    except Retry as e:
        rec["outcome"] = f"retry: {e}"
        raise
    except Stop as e:
        rec["outcome"] = f"stop: {e}"
        raise
    finally:
        log_call(rec)


def codex_plan():
    """The plan type in the existing Codex sign-in, read in code and never printed."""
    import base64
    d = json.loads((pathlib.Path.home() / ".codex" / "auth.json").read_text())
    tok = ((d.get("tokens") or {}).get("id_token") or "").split(".")
    if len(tok) < 2:
        return None
    pad = tok[1] + "=" * (-len(tok[1]) % 4)
    claims = json.loads(base64.urlsafe_b64decode(pad))
    return (claims.get("https://api.openai.com/auth") or {}).get("chatgpt_plan_type")


def preflight_codex():
    if codex_plan() != "free":
        raise Stop("Codex's sign-in isn't on a free plan; a run could use paid credits")
