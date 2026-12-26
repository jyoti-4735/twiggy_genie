"""Deterministic checks on what the user typed. Nothing here depends on the model."""
import re

from app.domain.safety import _ALIASES, ALLERGENS

_WORDS = {**{a: (a,) for a in ALLERGENS}, **_ALIASES}
_TERM = "|".join(sorted(map(re.escape, _WORDS), key=len, reverse=True))

_YES = re.compile(
    r"(yes|y|yeah|yep|haan|ha|confirm|confirmed|go ahead|place( the| my)? order|place it|"
    r"order it|yes[, ]+(please|confirm|go ahead|place( the)? order|place it|order it|karo)|"
    r"haan[, ]+(karo|order karo|kar do))( please)?")

_LIMIT = re.compile(
    r"(?:under|below|within|less than|max(?:imum)?(?: of)?|budget(?: of| is)?)\s*"
    r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*)(?![\d,])(?!\s*(?:min|km|hour))", re.IGNORECASE)


def stated_eta(message: str) -> int | None:
    found = re.search(r"(?:in|within|under)\s+(\d{1,3})\s*min", message, re.IGNORECASE)
    return int(found.group(1)) if found else None


def is_yes(message: str) -> bool:
    """The whole message must be an agreement. "yes but make it two" is not one."""
    return bool(_YES.fullmatch(message.strip().lower().rstrip(".! ")))


def stated_limit(message: str) -> int | None:
    found = _LIMIT.search(message)
    return int(found.group(1).replace(",", "")) if found else None


def stated_allergens(message: str) -> tuple[set[str], list[str]]:
    """Returns (allergens to block, allergies we cannot check)."""
    text = message.lower()
    found: set[str] = set()
    unknown: list[str] = []
    for pattern in (rf"\b(?:no|without|avoid)\s+({_TERM})\b", rf"\b({_TERM})[- ]free\b",
                    rf"\b({_TERM})\s+allergy\b"):
        for match in re.finditer(pattern, text):
            found.update(_WORDS[match.group(1)])
    for clause in re.findall(r"\ballerg(?:ic|y) to ([a-z ,_&]+)", text):
        for item in re.split(r",|&|\band\b", clause):
            item = item.strip()
            if not item:
                continue
            known = re.match(rf"({_TERM})\b", item)
            if known:
                found.update(_WORDS[known.group(1)])
            else:
                unknown.append(item)
    return found, unknown


def stated_diet(message: str) -> str | None:
    text = message.lower()
    if re.search(r"\bjain\b", text):
        return "jain"
    if re.search(r"\b(i am|i'm|im) (a )?(pure )?(veg|vegetarian)\b|\bvegetarian\b|\bveg only\b",
                 text):
        return "veg"
    return None
