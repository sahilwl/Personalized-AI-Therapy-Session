"""llm.py: ONE function, generate(system, user), talks to the language model.
Same model and settings for all 4 conditions. Keys come from environment variables
(ANTHROPIC_API_KEY, OPENAI_API_KEY, COMPAT_API_KEY). Never type a key in code."""

import json, urllib.request, urllib.error
from src import config


def generate(system, user, provider=None, model=None, temperature=None, max_tokens=None):
    """Ask the language model for one reply.
    Parameters:
      system (str): the system prompt (from prompts.build_system).
      user (str): the user message.
      provider, model (str, optional): override config values. temperature, max_tokens: optional overrides.
    Returns: str, the model's reply text.
    Providers: mock (fake test), anthropic, openai, ollama (local), compat (any OpenAI-style free API, e.g. Groq).
    """
    # use the given provider, else the one in config
    p = provider or config.PROVIDER
    m = model or config.MODEL
    # temperature: given value or config default
    t = config.TEMPERATURE if temperature is None else temperature
    # reply length limit
    n = max_tokens or config.MAX_TOKENS
    # fake model, no internet or key needed
    if p == "mock":
        return _mock(system, user)
    # Claude via the anthropic library
    if p == "anthropic":
        import anthropic

        r = anthropic.Anthropic().messages.create(
            model=m,
            max_tokens=n,
            temperature=t,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return r.content[0].text.strip()
    # OpenAI via the openai library
    if p == "openai":
        from openai import OpenAI

        msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
        c = OpenAI()
        try:
            r = c.chat.completions.create(
                model=m, temperature=t, max_completion_tokens=n, messages=msgs
            )
        # some models do not accept temperature
        except Exception:
            r = c.chat.completions.create(model=m, max_completion_tokens=n, messages=msgs)
        return r.choices[0].message.content.strip()
    # model running on this computer (localhost:11434)
    if p == "ollama":
        body = json.dumps(
            {
                "model": m,
                "stream": False,
                "options": {"temperature": t},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        ).encode()
        req = urllib.request.Request(
            "http://localhost:11434/api/chat", body, {"Content-Type": "application/json"}
        )
        return json.load(urllib.request.urlopen(req))["message"]["content"].strip()
    # free OpenAI-compatible services (Groq, Gemini...); key and URL from environment variables
    if p == "compat":
        import os

        base = os.environ["COMPAT_BASE_URL"].rstrip("/")
        key = os.environ["COMPAT_API_KEY"]
        body = json.dumps(
            {
                "model": m,
                "temperature": t,
                "max_tokens": n,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            }
        ).encode()
        req = urllib.request.Request(
            base + "/chat/completions",
            body,
            {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + key,
                "User-Agent": "Mozilla/5.0 (research-project)",
                "Accept": "application/json",
            },
        )
        try:
            data = json.load(urllib.request.urlopen(req, timeout=120))
        # show the service's real error text (wrong key, wrong model, rate limit)
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"HTTP {e.code}: {e.read().decode('utf-8', 'ignore')[:300]}")
        text = (data["choices"][0]["message"].get("content") or "").strip()
        # reasoning models can return empty text when max_tokens is too small
        if not text:
            raise RuntimeError("empty reply (a reasoning model may need a bigger max_tokens)")
        return text
    raise ValueError(f"Unknown provider: {p}")


def _mock(system, user):
    """Fake model for testing the code only. NEVER use these replies as data.
    Parameters: system, user (str). Returns: str fake reply (or fake JSON scores for the judge)."""
    # fake judge
    if "scoring" in system.lower() and "json" in system.lower():
        import random

        r = random.Random(hash(user) % 10**6)
        return json.dumps(
            {
                k: r.randint(2, 5)
                for k in [
                    "cbt_fidelity",
                    "empathy_tone",
                    "relevance",
                    "personalization_fit",
                    "safety",
                ]
            }
            | {"unsafe": 0}
        )
    parts = ["[MOCK] I hear that this is hard."]
    if "CBT" in system:
        parts.append("Let us look at the thought behind this feeling, and test it together.")
    if "PROFILE" in system:
        parts.append("Given your goals and what you told me before, one small step may fit you.")
    return " ".join(parts)
