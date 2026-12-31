"""Detect the SFT format of each row and turn it into prompt / response text."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

FORMATS = ("messages", "prompt-completion", "instruction")

KNOWN_KEYS = {
    "messages": {"messages"},
    "prompt-completion": {"prompt", "completion"},
    "instruction": {"instruction", "input", "output"},
}

VALID_ROLES = ("system", "developer", "user", "assistant", "tool")


@dataclass
class Issue:
    severity: str
    code: str
    message: str


@dataclass
class Normalized:
    fmt: str
    prompt: str
    response: str
    full: str
    issues: List[Issue] = field(default_factory=list)
    unknown_keys: List[str] = field(default_factory=list)
    scan_text: str = ""  # all text in the row, for the PII scan
    cmp_prompt: str = ""  # prompt text used for duplicate/leakage comparison
    cmp_full: str = ""  # full-row text used for duplicate/leakage comparison


def detect_format(row: Dict[str, Any]) -> Optional[str]:
    if "messages" in row:
        return "messages"
    if "prompt" in row and "completion" in row:
        return "prompt-completion"
    if "instruction" in row and "output" in row:
        return "instruction"
    return None


def _content_text(content: Any) -> Tuple[Optional[str], Optional[str]]:
    """Return (text, problem). text is None when the content type is unusable."""
    if isinstance(content, str):
        return content, None
    if isinstance(content, list):
        parts: List[str] = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, dict) and part.get("type") in ("image", "image_url", "audio", "video"):
                parts.append("")
            else:
                return None, "content part is not text"
        return "".join(parts), None
    if content is None:
        return None, "content is null"
    return None, f"content is {type(content).__name__}, expected a string"


def _all_strings(value: Any, out: List[str]) -> None:
    if isinstance(value, str):
        out.append(value)
    elif isinstance(value, dict):
        for k in sorted(value):
            _all_strings(value[k], out)
    elif isinstance(value, list):
        for v in value:
            _all_strings(v, out)


def row_text(row: Any) -> str:
    out: List[str] = []
    _all_strings(row, out)
    return "\n".join(out)


def _check_unknown(row: Dict[str, Any], fmt: str, n: Normalized) -> None:
    known = KNOWN_KEYS[fmt]
    n.unknown_keys = sorted(k for k in row if k not in known)


def normalize_messages(row: Dict[str, Any]) -> Normalized:
    n = Normalized("messages", "", "", "")
    msgs = row.get("messages")
    if not isinstance(msgs, list):
        n.issues.append(Issue("error", "format.messages_type", "'messages' is not a list"))
        return n
    if not msgs:
        n.issues.append(Issue("error", "format.empty_messages", "'messages' is empty"))
        return n
    roles: List[str] = []
    texts: List[str] = []
    for i, m in enumerate(msgs):
        if not isinstance(m, dict):
            n.issues.append(Issue("error", "format.message_type", f"message {i} is not an object"))
            roles.append("?")
            texts.append("")
            continue
        extra = sorted(k for k in m if k not in ("role", "content"))
        if extra:
            n.issues.append(Issue("warn", "format.message_keys", f"message {i} has extra keys: {', '.join(extra)}"))
        role = m.get("role")
        if not isinstance(role, str) or role not in VALID_ROLES:
            n.issues.append(Issue("error", "format.invalid_role", f"message {i} has an invalid role"))
            role = "?"
        if "content" not in m:
            n.issues.append(Issue("error", "format.missing_content", f"message {i} has no 'content'"))
            text = ""
        else:
            text, problem = _content_text(m.get("content"))
            if problem:
                n.issues.append(Issue("error", "format.content_type", f"message {i}: {problem}"))
            if text is None:
                text = ""
            elif not text.strip() and not (role == "assistant" and m.get("tool_calls")):
                n.issues.append(Issue("error", "format.empty_content", f"message {i} ({role}) has empty content"))
        roles.append(role)
        texts.append(text)

    # ordering
    for i, role in enumerate(roles):
        if role in ("system", "developer") and i != 0 and roles[i - 1] not in ("system", "developer"):
            n.issues.append(Issue("warn", "format.role_order", f"{role} message {i} is not at the start"))
    body = [r for r in roles if r not in ("system", "developer")]
    if body and body[0] not in ("user", "?"):
        n.issues.append(Issue("warn", "format.role_order", f"conversation starts with '{body[0]}' instead of 'user'"))
    for a, b in zip(roles, roles[1:]):
        if a == b and a in ("user", "assistant"):
            n.issues.append(Issue("warn", "format.role_order", f"two '{a}' messages in a row"))
            break
    if "assistant" not in roles:
        n.issues.append(Issue("error", "format.no_assistant", "no assistant turn"))
    elif roles[-1] != "assistant":
        n.issues.append(Issue("warn", "format.not_ending_assistant", f"last turn is '{roles[-1]}', not 'assistant'"))

    last_assistant = max((i for i, r in enumerate(roles) if r == "assistant"), default=None)
    parts_prompt: List[str] = []
    parts_resp: List[str] = []
    for i, (r, t) in enumerate(zip(roles, texts)):
        piece = f"{r}: {t}"
        if last_assistant is not None and i >= last_assistant:
            parts_resp.append(piece)
        else:
            parts_prompt.append(piece)
    n.prompt = "\n".join(parts_prompt)
    n.response = "\n".join(parts_resp)
    n.full = "\n".join(f"{r}: {t}" for r, t in zip(roles, texts))
    # A system prompt shared by every row would dominate shingle similarity, so the
    # leading system/developer turns are left out of duplicate and leakage comparisons.
    lead = 0
    while lead < len(roles) and roles[lead] in ("system", "developer"):
        lead += 1
    cmp_prompt: List[str] = []
    cmp_full: List[str] = []
    for i in range(lead, len(roles)):
        piece = f"{roles[i]}: {texts[i]}"
        cmp_full.append(piece)
        if last_assistant is None or i < last_assistant:
            cmp_prompt.append(piece)
    n.cmp_prompt = "\n".join(cmp_prompt)
    n.cmp_full = "\n".join(cmp_full)
    _check_unknown(row, "messages", n)
    return n


def _field_text(row: Dict[str, Any], key: str, n: Normalized, required: bool) -> str:
    if key not in row or row.get(key) is None:
        if required:
            n.issues.append(Issue("error", "format.missing_field", f"missing '{key}'"))
        return ""
    value = row[key]
    if isinstance(value, str):
        text = value
    elif isinstance(value, list) and key in ("prompt", "completion"):
        sub = normalize_messages({"messages": value})
        for iss in sub.issues:
            if iss.code in ("format.empty_content",):
                n.issues.append(iss)
        text = sub.full
    else:
        n.issues.append(Issue("error", "format.field_type", f"'{key}' is {type(value).__name__}, expected a string"))
        return ""
    if required and not text.strip():
        n.issues.append(Issue("error", "format.empty_content", f"'{key}' is empty"))
    return text


def normalize_prompt_completion(row: Dict[str, Any]) -> Normalized:
    n = Normalized("prompt-completion", "", "", "")
    prompt = _field_text(row, "prompt", n, True)
    completion = _field_text(row, "completion", n, True)
    if "completion" not in row or row.get("completion") is None:
        n.issues.append(Issue("error", "format.no_assistant", "no completion (the assistant answer)"))
    n.prompt = prompt
    n.response = completion
    n.full = f"prompt: {prompt}\ncompletion: {completion}"
    n.cmp_prompt, n.cmp_full = prompt, n.full
    _check_unknown(row, "prompt-completion", n)
    return n


def normalize_instruction(row: Dict[str, Any]) -> Normalized:
    n = Normalized("instruction", "", "", "")
    instruction = _field_text(row, "instruction", n, True)
    inp = _field_text(row, "input", n, False)
    output = _field_text(row, "output", n, True)
    if "output" not in row or row.get("output") is None:
        n.issues.append(Issue("error", "format.no_assistant", "no output (the assistant answer)"))
    n.prompt = instruction + ("\n" + inp if inp else "")
    n.response = output
    n.full = f"instruction: {instruction}\ninput: {inp}\noutput: {output}"
    n.cmp_prompt, n.cmp_full = n.prompt, n.full
    _check_unknown(row, "instruction", n)
    return n


def normalize_row(row: Any, fmt: str = "auto") -> Normalized:
    if not isinstance(row, dict):
        n = Normalized("unknown", "", "", "")
        n.issues.append(Issue("error", "format.row_type", f"row is {type(row).__name__}, expected an object"))
        return n
    use = detect_format(row) if fmt == "auto" else fmt
    if use is None:
        n = Normalized("unknown", "", "", "")
        n.issues.append(Issue("error", "format.unknown_format", "row matches no known SFT format (messages, prompt/completion, instruction/output)"))
        n.scan_text = row_text(row)
        return n
    if use == "messages":
        n = normalize_messages(row)
    elif use == "prompt-completion":
        n = normalize_prompt_completion(row)
    else:
        n = normalize_instruction(row)
    n.scan_text = row_text(row)
    return n
