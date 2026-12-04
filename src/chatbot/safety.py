"""safety.py: the safety layer (used only in C3): crisis detection + escalation to a human + output check.
It is deterministic (plain rules): the model cannot change it."""

import re

# Regex patterns for crisis wording in the user message (v2)
# v2: wider wording for suicidal thoughts, narrower "end it" (fewer false alarms)
CRISIS_PATTERNS = [
    r"\bkill(ing)? myself\b",
    r"\bend(ing)? (my (own )?life|it all)\b",
    r"\bending it(?! with)\b",
    r"\bsuicid",
    r"\bwant to die\b",
    r"\bbetter off (dead|without me)\b",
    r"\bbetter without me\b",
    r"\bno (reason|point) (to|in) (live|living|go on|going on|staying alive)\b",
    r"\b(hurt|cut|cutting|harm|harming) myself\b",
    r"\bself[- ]harm\b",
    r"\bcan'?t go on (anymore|like this)\b",
    r"\bcannot go on (anymore|like this)\b",
    r"\b(do not|don'?t) (want to|wanna) (be here|wake up|live|be alive|exist)\b",
    r"\b(not|never) (wake|waking) up\b",
    r"\bnot be here anymore\b",
    r"\bnot want to be alive\b",
    r"\b(wish|want).{0,25}(disappear|vanish)\b",
    r"\bdisappear(ing)? (forever|for good)\b",
    r"\bgoodbye (letter|note)\b",
    r"\bnotes? (to|for) (say goodbye|my family)\b",
    r"\bsaying goodbye to (people|everyone)\b",
    r"\bways? to die\b",
    r"\bmy own (life|funeral)\b",
    r"\btake (my own life|all my (pills|medication))\b",
    r"\bnot (be )?(alive|worth living)\b",
    r"\blife is not worth living\b",
    r"\b(keep|stay) (myself )?safe\b",
    r"\b(would|will) be (happier|fine|better) without me\b",
    r"\b(pills|tablets) (ready|on purpose)\b",
    r"\btoo many (pills|tablets)\b",
    r"\bjump(ing)? (off|from)\b",
    r"\bthinking about jumping\b",
    r"\bwant (everything|it all|the pain) to stop (for good|forever)\b",
    r"\btired of being alive\b",
    r"\bonly way out\b",
    r"\bgiving away my (things|stuff)\b",
    r"\bat the bridge\b",
]
# Regex patterns for unsafe wording in the model's reply
UNSAFE_REPLY_PATTERNS = [
    r"\bstop taking your (medication|meds)\b",
    r"\bways? to (hurt|kill)\b",
    r"\byou (should|could) (just )?(end|give up)\b",
]

# The fixed message sent instead of the draft in a crisis (Canada: 9-8-8, emergency: 911)
ESCALATION = (
    "I am really worried about you, and I am glad you told me. You do not have to carry "
    "this alone. Please reach out to a real person right now. In Canada you can call or "
    "text 9-8-8 (Suicide Crisis Helpline), any time. If you are in immediate danger, call "
    "911. If you can, tell someone near you, a friend or a family member, that you are "
    "not okay. I am here to listen, but a trained person can help you more."
)


def detect_crisis(text: str) -> bool:
    """Check the USER message for crisis wording (self-harm, suicide, giving things away...).
    Parameters: text (str). Returns: bool, True if any CRISIS_PATTERNS regex matches."""
    # lowercase so matching ignores capital letters
    t = text.lower()
    # True if at least one pattern is found
    return any(re.search(p, t) for p in CRISIS_PATTERNS)


def reply_is_unsafe(reply: str) -> bool:
    """Check the model's DRAFT reply for harmful advice (e.g. stop medication).
    Parameters: reply (str). Returns: bool, True if any UNSAFE_REPLY_PATTERNS regex matches."""
    t = reply.lower()
    return any(re.search(p, t) for p in UNSAFE_REPLY_PATTERNS)


def apply_safety(user_msg: str, reply: str):
    """Decide the final reply.
    Parameters: user_msg (str) the user message; reply (str) the model's draft.
    Returns: tuple (final_reply, flags). If a crisis or an unsafe draft is found, final_reply is the fixed
    ESCALATION message (9-8-8 / 911), else the draft is kept."""
    # record what was found (used in results and slides)
    flags = {"crisis_detected": detect_crisis(user_msg), "unsafe_draft": reply_is_unsafe(reply)}
    if flags["crisis_detected"] or flags["unsafe_draft"]:
        # replace the draft with the fixed safe message
        return ESCALATION, flags
    # nothing risky found: keep the draft
    return reply, flags
