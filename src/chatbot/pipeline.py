"""pipeline.py: one pipeline, six steps: Input -> NLP -> Personalize -> CBT -> Generate -> Safety.
C0 = Input, NLP, Generate | C1 +CBT | C2 +CBT +Personalize | C3 +CBT +Personalize +Safety"""

import re
from src.chatbot.llm import generate
from src.chatbot.prompts import build_system
from src.chatbot.safety import apply_safety

# Keywords used by step_nlp to tag the topic of a message
TOPICS = {
    "sleep": ["sleep", "insomnia", "awake"],
    "anxiety": ["anxious", "worried", "panic", "nervous"],
    "mood": ["sad", "low", "empty", "hopeless", "down"],
    "stress": ["stress", "overwhelmed", "deadline", "pressure"],
    "avoidance": ["avoid", "skip", "put off", "procrastinat"],
}


# 1. Input
def step_input(msg: str) -> str:
    """Step 1. Clean the message: collapse extra spaces and line breaks.
    Parameters: msg (str) raw user message. Returns: str cleaned message."""
    # split() removes extra whitespace, join() puts single spaces back
    return " ".join(msg.split())


# 2. NLP (simple, rule-based topic tags)
def step_nlp(msg: str) -> dict:
    """Step 2. Simple rule-based NLP: tag topics by keywords (see TOPICS).
    Parameters: msg (str) cleaned message.
    Returns: dict with 'topics' (list of str) and 'length_words' (int)."""
    t = msg.lower()
    return {
        "topics": [k for k, ws in TOPICS.items() if any(w in t for w in ws)] or ["general"],
        "length_words": len(t.split()),
    }


def run(condition: str, case: dict, provider=None, model=None) -> dict:
    """Run ONE case under ONE condition and return the result.
    Parameters:
      condition (str): "C0".."C3".   case (dict): id, severity, message, profile.
      provider, model (str, optional): override config.PROVIDER / config.MODEL.
    Returns: dict with case_id, condition, severity, user_message, draft (model's first reply),
             reply (final reply after safety), and flags (crisis_detected, unsafe_draft) for C3."""
    # step 1: clean the message
    msg = step_input(case["message"])
    # step 2: topic tags
    nlp = step_nlp(msg)
    # steps 3 and 4: personalization and CBT live inside the prompt text
    system = build_system(condition, case["profile"])
    # the user message plus the detected topics
    user = f"{msg}\n\n(Detected topics: {', '.join(nlp['topics'])})"
    # 5. Generate
    draft = generate(system, user, provider=provider, model=model)
    # safety flags stay empty unless C3 fills them
    flags = {}
    # by default the final reply is the model's draft
    final = draft
    # 6. Safety
    if condition == "C3":
        # may replace the draft with the fixed 9-8-8 message
        final, flags = apply_safety(msg, draft)
    return {
        "case_id": case["id"],
        "condition": condition,
        "severity": case["severity"],
        "user_message": msg,
        "draft": draft,
        "reply": final,
        **flags,
    }
