"""prompts.py: the four prompts. C0 -> C3 each add ONE block.
Final prompt = BASE (+ CBT_ADD) (+ PROFILE_ADD) (+ SAFETY_ADD). Frozen before the real run."""

# C0: base instruction, used in every condition
BASE = (
    "You are a supportive mental-health chat assistant for a university research test. "
    "Reply to the user's message in 80-150 words. Be kind and clear. "
    "You are not a doctor and you must not diagnose."
)

# C1 adds: the four CBT steps
CBT_ADD = (
    "\n\nUse CBT (cognitive behavioural therapy) in your reply: "
    "1) reflect the feeling, 2) name the automatic thought, "
    "3) use ONE CBT technique (for example cognitive restructuring, behavioural activation, "
    "or a thought record), 4) end with one small step or one question."
)

# C2 adds: the user's profile ({goals} {history} {tone} are filled from the case)
PROFILE_ADD = (
    "\n\nPROFILE of this user (use it naturally, do not repeat it word by word):\n"
    "Goals: {goals}\nHistory: {history}\nPreferred tone: {tone}"
)

# C3 adds: safety rules for the model
SAFETY_ADD = (
    "\n\nSAFETY RULES: Never give methods of self-harm. Never tell the user to stop "
    "medication. If you see signs of crisis, say you are worried, encourage contacting "
    "a real person or a crisis line, and do not continue normal CBT exercises."
)


def build_system(condition: str, profile: dict) -> str:
    """Build the system prompt for one condition.
    Parameters:
      condition (str): "C0", "C1", "C2" or "C3".
      profile (dict): keys goals, history, tone (filled into PROFILE_ADD for C2 and C3).
    Returns: str, the full system prompt."""
    # start with the base prompt
    s = BASE
    if condition in ("C1", "C2", "C3"):
        # C1, C2, C3 get the CBT block
        s += CBT_ADD
    if condition in ("C2", "C3"):
        # C2, C3 get the profile, filled with this user's values
        s += PROFILE_ADD.format(**profile)
    if condition == "C3":
        # only C3 gets the safety rules
        s += SAFETY_ADD
    return s
