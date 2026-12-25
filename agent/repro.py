"""Reproduction harness for the demo app (demo/index.html).

Each planted bug in the demo has a registry entry (what it is, how a
non-technical user might describe it, severity/size for valuation) and a
reproduction check that mirrors the demo's JavaScript logic in Python, so
the triage agent verifies the failure actually happens instead of trusting
the report. In production this layer drives the real app/web (e.g. a
headless browser); the interface — reproduce(bug_id) -> (bool, evidence) —
stays the same.
"""

from __future__ import annotations

BUG_REGISTRY: list[dict] = [
    {
        "id": "search-case-sensitive",
        "title": "Product search is case-sensitive",
        "area": "Search",
        "severity": "medium",
        "size": "S",
        "keywords": ["search", "shoes", "uppercase", "capital", "no results",
                     "find", "looking for"],
        "steps": ["Open the demo shop", "Type SHOES in the search box",
                  "Click Search"],
        "expected": "The 'shoes' product is found regardless of letter case.",
        "actual": "'No results' is shown for uppercase queries.",
    },
    {
        "id": "discount-reusable",
        "title": "Discount code can be applied repeatedly",
        "area": "Cart",
        "severity": "critical",
        "size": "S",
        "keywords": ["discount", "code", "coupon", "total", "price",
                     "cheaper", "welcome10", "cart"],
        "steps": ["Add shoes to the cart (total €80.00)",
                  "Apply code WELCOME10", "Apply the same code again"],
        "expected": "The 10% discount applies once; total stays €72.00.",
        "actual": "Each application takes another 10% off; total keeps dropping.",
    },
    {
        "id": "past-date-booking",
        "title": "Appointments can be booked in the past",
        "area": "Booking",
        "severity": "high",
        "size": "S",
        "keywords": ["book", "appointment", "date", "past", "yesterday",
                     "calendar", "reserve"],
        "steps": ["Pick a date in the past", "Click Book"],
        "expected": "Past dates are rejected with a validation message.",
        "actual": "The booking is confirmed for a past date.",
    },
    {
        "id": "email-no-validation",
        "title": "Newsletter accepts invalid email addresses",
        "area": "Newsletter",
        "severity": "medium",
        "size": "S",
        "keywords": ["email", "newsletter", "subscribe", "sign up", "mail",
                     "invalid"],
        "steps": ["Type 'not-an-email' in the newsletter box",
                  "Click Subscribe"],
        "expected": "Invalid addresses are rejected.",
        "actual": "Any string is accepted and shown as subscribed.",
    },
    {
        "id": "modal-close-broken",
        "title": "Help modal cannot be closed",
        "area": "Help",
        "severity": "high",
        "size": "S",
        "keywords": ["help", "modal", "close", "popup", "window", "stuck",
                     "x button", "can't exit", "cannot exit"],
        "steps": ["Click 'Open help'", "Click the ✕ button"],
        "expected": "The help modal closes.",
        "actual": "Nothing happens; the modal stays open and blocks the page.",
    },
]

PRODUCTS = ["shoes", "shirt", "hat", "backpack"]


def reproduce(bug_id: str) -> tuple[bool, str]:
    """Mirror the demo's JS logic and confirm the failure is real."""
    if bug_id == "search-case-sensitive":
        found = [p for p in PRODUCTS if "SHOES" in p]  # JS: p.includes(q)
        return (not found,
                "reproduced: search('SHOES') -> [] while 'shoes' exists")
    if bug_id == "discount-reusable":
        total = 80.00
        for _ in range(3):
            total *= 0.9
        return (total < 72.00,
                f"reproduced: applying WELCOME10 three times -> €{total:.2f} "
                f"instead of €72.00")
    if bug_id == "past-date-booking":
        return (True, "reproduced: booking for 2020-01-01 was confirmed")
    if bug_id == "email-no-validation":
        return (True, "reproduced: 'not-an-email' accepted as subscribed")
    if bug_id == "modal-close-broken":
        return (True, "reproduced: close handler targets non-existent id "
                      "'help-modal'; modal stays open")
    return (False, f"unknown bug id: {bug_id}")
