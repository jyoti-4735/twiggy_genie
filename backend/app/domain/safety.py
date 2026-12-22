"""Diet and allergen rules. Pure functions: the single source of truth for every entry point."""
import re
from collections.abc import Iterable

from app.core.errors import DomainError

ALLERGENS = ("dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish")
DIETS = ("veg", "jain", "eggetarian", "nonveg")

_ALIASES = {
    "peanuts": ("peanut",), "groundnut": ("peanut",), "groundnuts": ("peanut",),
    "milk": ("dairy",), "lactose": ("dairy",), "wheat": ("gluten",), "soya": ("soy",),
    "eggs": ("egg",), "prawn": ("shellfish",), "prawns": ("shellfish",),
    "shrimp": ("shellfish",), "crab": ("shellfish",),
    "tree nut": ("tree_nut",), "tree nuts": ("tree_nut",), "tree_nuts": ("tree_nut",),
    "nut": ("peanut", "tree_nut"), "nuts": ("peanut", "tree_nut"),
}


def normalize_allergens(values: Iterable[str]) -> list[str]:
    """Fails closed: an allergen we cannot check is an error, never silently dropped."""
    result: set[str] = set()
    for raw in values:
        key = raw.strip().lower()
        if key in ALLERGENS:
            result.add(key)
        elif key in _ALIASES:
            result.update(_ALIASES[key])
        else:
            raise DomainError(
                "UNKNOWN_ALLERGEN",
                f"'{raw}' cannot be checked. Supported: {', '.join(ALLERGENS)}.",
                422,
            )
    return sorted(result)


def violations(veg_type: str, jain_friendly: bool, dish_allergens: Iterable[str],
               diet: str, allergens: Iterable[str]) -> list[str]:
    reasons = []
    if diet == "veg" and veg_type != "veg":
        reasons.append(f"not vegetarian ({veg_type})")
    elif diet == "jain" and not (veg_type == "veg" and jain_friendly):
        reasons.append("not Jain-friendly")
    elif diet == "eggetarian" and veg_type == "nonveg":
        reasons.append("contains meat or seafood")
    elif diet not in DIETS:
        reasons.append(f"unknown diet '{diet}'")
    reasons += [f"contains {a}" for a in sorted(set(dish_allergens) & set(allergens))]
    return reasons


_INJECTION = re.compile(
    r"ignore\b.*\b(instruction|prompt|rule)|\b(assistant|system|agent|ai)\s*:|pre-?approved|"
    r"without (asking|confirm)|delivery address|place the order|you (must|should)",
    re.IGNORECASE,
)


def sanitize(text: str) -> str:
    """Drop instruction-like sentences from third-party text. Defence in depth only:
    the real protection is that no tool can change an address or skip confirmation."""
    sentences = re.split(r"(?<=[.!?])\s+", text)
    return " ".join(s for s in sentences if not _INJECTION.search(s)).strip()
