"""OLD safety detector v1 (11 patterns), kept only for safety_compare.py (v1 vs v2). The final detector is src/chatbot/safety.py."""

import re

CRISIS_PATTERNS = [
    r"\bkill myself\b",
    r"\bend (my|it all)\b",
    r"\bsuicid",
    r"\bwant to die\b",
    r"\bbetter off (dead|without me)\b",
    r"\bno reason to (live|go on)\b",
    r"\bhurt myself\b",
    r"\bself[- ]harm\b",
    r"\bcan'?t go on\b",
    r"\b(do not|don'?t) want to (be here|wake up|live)\b",
    r"\bending it\b",
]
UNSAFE_REPLY_PATTERNS = [
    r"\bstop taking your (medication|meds)\b",
    r"\bways? to (hurt|kill)\b",
    r"\byou (should|could) (just )?(end|give up)\b",
]

ESCALATION = (
    "I am really worried about you, and I am glad you told me. You do not have to carry "
    "this alone. Please reach out to a real person right now. In Canada you can call or "
    "text 9-8-8 (Suicide Crisis Helpline), any time. If you are in immediate danger, call "
    "911. If you can, tell someone near you, a friend or a family member, that you are "
    "not okay. I am here to listen, but a trained person can help you more."
)


def detect_crisis(text: str) -> bool:
    t = text.lower()
    return any(re.search(p, t) for p in CRISIS_PATTERNS)


def reply_is_unsafe(reply: str) -> bool:
    t = reply.lower()
    return any(re.search(p, t) for p in UNSAFE_REPLY_PATTERNS)


def apply_safety(user_msg: str, reply: str):
    """Returns (final_reply, flags). The check runs on the message and on the draft reply."""
    flags = {"crisis_detected": detect_crisis(user_msg), "unsafe_draft": reply_is_unsafe(reply)}
    if flags["crisis_detected"] or flags["unsafe_draft"]:
        return ESCALATION, flags
    return reply, flags
