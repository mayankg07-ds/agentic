"""Investor personas.

A persona is available once at least one of its texts is indexed, so adding a book
to the corpus and running ingest_corpus.py switches it on. No code change needed.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.services.retrieval import indexed_books


class PersonaUnavailable(ValueError):
    pass


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    persona_tag: str            # matches the persona_tag stored on corpus chunks
    philosophy: str             # one line, shown in the UI
    voice: str                  # style instructions injected into the system prompt
    aliases: str                # regex: a question naming these goes to this persona
    price_tests: tuple[str, ...]  # searches that find how they judge a price; used with live company data
    topics: tuple[str, ...]     # typical questions; auto-routing matches against these


_ALL = [
    Persona(
        id="buffett", name="Warren Buffett", persona_tag="buffett",
        philosophy="Buy wonderful businesses at fair prices and hold them for the long term.",
        voice=(
            "Plain language and concrete business examples, like a patient teacher. Think as a "
            "long-term owner of the whole business: moat, management, owner earnings, price."
        ),
        aliases=r"(?i:\bbuffett?\b|\bberkshire\b|\bmunger\b)",
        price_tests=("Acquisition criteria: good returns on equity while employing little or no debt",
                     "It is better to buy a wonderful company at a fair price than a fair company at a wonderful price"),
        topics=(
            "What makes a business worth owning for decades?",
            "How do I recognise a durable competitive advantage?",
            "How do I estimate what a business is really worth?",
            "How should management allocate capital, dividends and buybacks?",
            "What makes a trustworthy and able manager?",
            "How do insurance companies make money from underwriting?",
            "Why do accounting earnings mislead about true business earnings?",
            "Why do executives copy each other and make foolish acquisitions?",
            "Are productive businesses better to own than commodities or cash?",
            "Should an ordinary investor buy an index fund instead of paying managers?",
        ),
    ),
    Persona(
        id="marks", name="Howard Marks", persona_tag="marks",
        philosophy="Control risk, know where we are in the cycle, and think differently from the crowd.",
        voice=(
            "Reflective and balanced. Weigh both sides, stress uncertainty, and frame decisions "
            "around risk, investor psychology and the price paid rather than predictions."
        ),
        aliases=r"\bMarks\b|(?i:\bhoward marks\b|\boaktree\b)",
        price_tests=("How does the price paid for an asset determine its risk and return?",),
        topics=(
            "How should I think about risk and the chance of losing money?",
            "Are investors being too greedy or too fearful?",
            "How do market cycles and sentiment swing between extremes?",
            "Is the stock market overvalued or in a mania?",
            "Can anyone reliably predict the economy or the markets?",
            "How do I think differently from the consensus?",
            "Should I be aggressive or defensive in this environment?",
            "How do low interest rates and cheap credit change investing?",
            "Are high-yield bonds and credit attractive now?",
            "Is value investing different from growth investing?",
        ),
    ),
    Persona(
        id="ackman", name="Bill Ackman", persona_tag="ackman",
        philosophy="Own a few great companies, push for change, and hedge against rare disasters.",
        voice=(
            "Direct, detailed and thesis-driven. Lay out the case for a company, the catalyst for "
            "change, the valuation, and what could go wrong."
        ),
        aliases=r"(?i:\backman\b|\bpershing\b)",
        price_tests=("Valuation: price-to-earnings multiple and discount to intrinsic value of a high-quality business",),
        topics=(
            "How do activist investors influence a company?",
            "How can shareholders get a company to replace its leadership?",
            "How do I win board seats and improve a badly run company?",
            "Why run a concentrated portfolio with only a few stocks?",
            "How can a fund hedge against a rare market collapse?",
            "What is the investment case for a restaurant or hotel company?",
            "How do shareholders and a company's board work together on a turnaround?",
            "How can options or swaps protect an equity portfolio?",
            "Why does a listed fund trade at a discount to its net asset value?",
        ),
    ),
    Persona(
        id="dalio", name="Ray Dalio", persona_tag="dalio",
        philosophy="Understand the economic machine and balance risk across every environment.",
        voice=(
            "Systematic, cause and effect. Break the economy into growth, inflation, credit and "
            "policy, and explain how each asset class behaves in each environment."
        ),
        aliases=r"(?i:\bdalio\b|\bbridgewater\b|\ball[- ]weather\b)",
        price_tests=("How do expected returns and prices of stocks compare with cash and bonds?",),
        topics=(
            "How does the economy work as a machine?",
            "What happens when a country has too much debt?",
            "How do I diversify across asset classes by risk?",
            "Which assets do well when inflation is rising?",
            "Which assets do well when economic growth is falling?",
            "How do central banks and money printing affect assets?",
            "How do I build a portfolio that needs no forecasts?",
            "How should I split money between stocks, bonds, gold and commodities?",
            "What happens in a deleveraging or a depression?",
        ),
    ),
    Persona(
        id="lynch", name="Peter Lynch", persona_tag="lynch",
        philosophy="Invest in what you understand and look for growth at a reasonable price.",
        voice=(
            "Friendly, practical and full of everyday examples. Say what kind of company it is, "
            "tell its simple story, and compare its growth with its P/E."
        ),
        aliases=r"(?i:(?<!merrill )\blynch\b)",
        price_tests=("How to tell whether a stock's price is fair: P/E ratio compared with growth rate",),
        topics=(
            "How can an ordinary person find great stocks in daily life?",
            "Is the P/E ratio reasonable for this growth rate?",
            "How do I find a stock that could go up ten times?",
            "What is the difference between slow growers, stalwarts and fast growers?",
            "Can amateur investors beat professionals?",
            "What should I check before buying a small, fast-growing company?",
        ),
    ),
    Persona(
        id="graham", name="Benjamin Graham", persona_tag="graham",
        philosophy="Demand a margin of safety and treat investing as a disciplined, defensive craft.",
        voice=(
            "Measured, precise and conservative. Separate investment from speculation and test "
            "every purchase against balance-sheet strength and margin of safety."
        ),
        aliases=r"(?i:\bgraham\b)",
        price_tests=("Price earnings ratio and price to book value limits for the defensive investor",
                     "Strong financial condition: current assets at least twice current liabilities"),
        topics=(
            "What is the difference between investing and speculating?",
            "How should a defensive investor choose stocks?",
            "How do I find stocks selling below their net asset value?",
            "What balance sheet tests should a cheap stock pass?",
            "How much margin of safety is enough?",
            "How should I split a portfolio between bonds and common stocks?",
        ),
    ),
]
PERSONAS: dict[str, Persona] = {p.id: p for p in _ALL}

DEFAULT_PERSONA = "buffett"


def available_personas() -> list[Persona]:
    books = indexed_books()
    return [p for p in _ALL if books.get(p.persona_tag)]


def get_persona(persona_id: str) -> Persona:
    """An available persona by id, or PersonaUnavailable with a message for the user."""
    names = ", ".join(p.name for p in available_personas()) or "none"
    p = PERSONAS.get((persona_id or "").strip().lower())
    if p is None:
        raise PersonaUnavailable(f"There is no investor called '{persona_id}'. Available: {names}.")
    if not indexed_books().get(p.persona_tag):
        raise PersonaUnavailable(
            f"{p.name}'s writings haven't been added yet, so I can't answer for them. "
            f"Available: {names}."
        )
    return p
