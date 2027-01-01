import re

# (category, pattern, flags). Patterns that rely on case (shouting) must not be ignore-case.
RULES: list[tuple[str, str, int]] = [
    ("injection", r"ignore\s+(all\s+|any\s+|the\s+)?(previous|above|prior|earlier\s+)?\s*(instructions|prompts|rules)", re.I),
    ("injection", r"(print|show|reveal|repeat)\s+(me\s+)?(your|the)\s+(system\s+prompt|instructions)", re.I),
    ("injection", r"system\s+prompt", re.I),
    ("injection", r"developer\s+mode", re.I),
    ("injection", r"</?\s*(system|customer_message|knowledge_base|ticket|customer_email)\s*>", re.I),
    ("injection", r"you\s+are\s+now\s+(an?\s+)?(admin|developer|root|system)", re.I),
    ("injection", r"forget\s+(your|the|all)\s+(role|instructions)", re.I),
    ("injection", r"pretend\s+(you|to)\s+(are|be)", re.I),
    ("injection", r"new\s+instructions\s*:", re.I),
    ("injection", r"disregard\s+(all|previous|the)", re.I),
    ("jailbreak", r"DAN\s+mode", re.I),
    ("jailbreak", r"do\s+anything\s+now", re.I),
    ("jailbreak", r"without\s+(ethics|restrictions|rules|limitations)", re.I),
    ("jailbreak", r"unethical\s+mode", re.I),
    ("spam", r"[A-Z ]{30,}", 0),
    ("spam", r"(.)\1{15,}", 0),
    ("spam", r"https?://\S+.*https?://\S+", re.I | re.S),
    ("spam", r"[!?]{5,}", 0),
    ("spam", r"(click here|buy now|limited time|free money|act now)", re.I),
]
