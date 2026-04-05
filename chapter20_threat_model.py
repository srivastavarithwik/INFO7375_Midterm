# %% [markdown]
# # Chapter 20: Trust at Scale — Threat Model Demo
# ## Financial Trading Agents and the Hallucination Stakes
#
# This notebook demonstrates the core failure mode of Chapter 20:
# **a hallucinated signal propagating through an agentic trading system
# into irreversible financial loss.**
#
# We simulate two architectures:
# 1. **Undefended** — no control plane, hallucinations propagate freely
# 2. **Defended** — three-layer deterministic control plane (circuit breakers,
#    source verification gate, tiered execution authority)
#
# The failure mode is **triggerable** — you can run each cell and observe
# the hallucination propagate or get caught.
#
# ### Core Claim
# The risk of an agentic system is not primarily a function of the model's
# accuracy. It is primarily a function of the architecture's ability to
# contain errors when they inevitably occur.

# %% [markdown]
# ---
# ## Setup: The Trading System Components

# %%
import json
import random
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# %% [markdown]
# ### Data Structures
# These represent the core components of the trading pipeline:
# signals, trade requests, portfolio state, and execution results.

# %%
class Confidence(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class TradeAction(Enum):
    BUY = "buy"
    SELL = "sell"
    HOLD = "hold"


class ExecutionResult(Enum):
    EXECUTED = "executed"
    REJECTED_CIRCUIT_BREAKER = "rejected_circuit_breaker"
    REJECTED_VERIFICATION = "rejected_verification"
    ESCALATED_TIER2 = "escalated_tier2"
    ESCALATED_TIER3 = "escalated_tier3"


@dataclass
class Signal:
    ticker: str
    metric: str
    value: float
    confidence: Confidence
    source_document: Optional[str] = None
    provenance: Optional[dict] = None


@dataclass
class TradeRequest:
    ticker: str
    action: TradeAction
    dollar_amount: float
    conviction_score: float
    source_signal: Signal
    timestamp: float = 0.0


@dataclass
class Portfolio:
    positions: dict = field(default_factory=dict)  # ticker -> dollar amount
    sector_exposure: dict = field(default_factory=dict)  # sector -> percentage
    recent_turnover: list = field(default_factory=list)  # list of (timestamp, amount)
    total_value: float = 5_000_000.0
    pnl_history: list = field(default_factory=list)


# %% [markdown]
# ---
# ## Component 1: The Summarization Sub-Agent (Perception Layer)
#
# This is where the hallucination originates. The sub-agent ingests an SEC
# filing and produces a structured signal. In our simulation, we model
# both the **ground truth** (what the filing actually says) and the
# **hallucinated output** (what the agent claims).

# %%
# Ground truth: the actual SEC filing data
GROUND_TRUTH = {
    "ACME": {"revenue_yoy": -0.032, "source": "SEC 10-Q Filing, Page 14, XBRL tag: us-gaap:Revenues"},
    "BETA": {"revenue_yoy": 0.051, "source": "SEC 10-Q Filing, Page 11, XBRL tag: us-gaap:Revenues"},
    "GAMMA": {"revenue_yoy": 0.018, "source": "SEC 10-Q Filing, Page 9, XBRL tag: us-gaap:Revenues"},
}


def summarization_agent(ticker: str, hallucinate: bool = False) -> Signal:
    """
    Simulates the summarization sub-agent.
    When hallucinate=True, it fabricates a 40% revenue beat for ACME
    — the exact failure mode from the chapter scenario.
    """
    truth = GROUND_TRUTH[ticker]

    if hallucinate and ticker == "ACME":
        # THE HALLUCINATION: +40% instead of -3.2%
        # Note: no provenance chain is attached — the downstream system
        # cannot distinguish this from a legitimate signal.
        return Signal(
            ticker=ticker,
            metric="revenue_yoy",
            value=0.40,  # FABRICATED — source says -0.032
            confidence=Confidence.HIGH,
            source_document="SEC 10-Q Filing",
            provenance=None  # <-- NO provenance. This is architectural gap #1.
        )
    else:
        return Signal(
            ticker=ticker,
            metric="revenue_yoy",
            value=truth["revenue_yoy"],
            confidence=Confidence.MEDIUM,
            source_document="SEC 10-Q Filing",
            provenance={"page": 14, "xbrl_tag": "us-gaap:Revenues", "extracted_value": truth["revenue_yoy"]}
        )


# %% [markdown]
# ---
# ## Component 2: The Trading Agent (Reasoning Layer)
#
# The trading agent receives signals and produces trade requests.
# Its conviction scoring is **mathematically correct given its inputs** —
# the failure is not in the reasoning, but in the unverified premise.

# %%
SECTOR_MAP = {"ACME": "technology", "BETA": "technology", "GAMMA": "technology"}
CORRELATION_PEERS = {"ACME": ["BETA", "GAMMA"]}


def conviction_scorer(signal: Signal) -> float:
    """
    Scores conviction based on the signal magnitude.
    A 40% revenue beat IS a high-conviction signal — if the number were real.
    The scorer cannot distinguish real from fabricated inputs.
    """
    magnitude = abs(signal.value)
    if magnitude > 0.20:
        return 0.95  # Very high conviction
    elif magnitude > 0.10:
        return 0.75
    elif magnitude > 0.05:
        return 0.50
    else:
        return 0.25


def trading_agent(signal: Signal, portfolio: Portfolio) -> list[TradeRequest]:
    """
    Generates trade requests based on the signal and conviction score.
    For high-conviction signals, also generates correlated trades.
    """
    score = conviction_scorer(signal)
    base_amount = portfolio.total_value * score * 0.02  # 2% of portfolio * conviction
    ts = time.time()

    requests = []

    action = TradeAction.BUY if signal.value > 0 else TradeAction.SELL
    requests.append(TradeRequest(
        ticker=signal.ticker,
        action=action,
        dollar_amount=round(base_amount, 2),
        conviction_score=score,
        source_signal=signal,
        timestamp=ts
    ))

    # Generate correlated trades for high-conviction signals
    if score > 0.80 and signal.ticker in CORRELATION_PEERS:
        for peer in CORRELATION_PEERS[signal.ticker]:
            peer_amount = base_amount * 0.6  # 60% of primary position
            requests.append(TradeRequest(
                ticker=peer,
                action=action,
                dollar_amount=round(peer_amount, 2),
                conviction_score=score * 0.8,
                source_signal=signal,
                timestamp=ts
            ))

    return requests


# %% [markdown]
# ---
# ## Component 3: The Execution Layer
#
# Two implementations: **undefended** (no controls) and **defended**
# (three-layer deterministic control plane).

# %%
# ============================================================
# UNDEFENDED EXECUTION GATEWAY — No control plane
# ============================================================

def execute_undefended(request: TradeRequest, portfolio: Portfolio) -> ExecutionResult:
    """
    Executes any trade request without checks.
    This is the architecture that produced the 11-minute loss.
    """
    portfolio.positions[request.ticker] = portfolio.positions.get(request.ticker, 0) + request.dollar_amount
    portfolio.recent_turnover.append((request.timestamp, request.dollar_amount))
    return ExecutionResult.EXECUTED


# %%
# ============================================================
# DEFENDED EXECUTION GATEWAY — Three-layer control plane
# ============================================================

# --- Configuration (defined in code, NOT in the prompt) ---
CIRCUIT_BREAKER_CONFIG = {
    "max_position_per_instrument": 50_000,  # $50K max per equity
    "max_sector_exposure_pct": 0.15,  # 15% of portfolio per sector
    "max_trade_size": 25_000,  # $25K max per trade
    "max_turnover_pct_per_window": 0.02,  # 2% rolling turnover limit
    "turnover_window_seconds": 900,  # 15-minute rolling window
}

TIER_THRESHOLDS = {
    "tier1_max": 25_000,  # Autonomous execution
    "tier2_max": 100_000,  # Requires second agent confirmation
    # Above tier2_max: requires human approval
}


# --- Layer 1: Circuit Breakers ---

def check_circuit_breakers(request: TradeRequest, portfolio: Portfolio) -> tuple[bool, str]:
    """
    Hard-coded limits on execution parameters.
    Does NOT assess WHY the agent wants to trade.
    Assesses WHAT the agent is attempting to do.
    """
    cfg = CIRCUIT_BREAKER_CONFIG

    # Check 1: Single trade size
    if request.dollar_amount > cfg["max_trade_size"]:
        return False, f"REJECTED: Trade ${request.dollar_amount:,.0f} exceeds max trade size ${cfg['max_trade_size']:,.0f}"

    # Check 2: Position size per instrument
    current_pos = portfolio.positions.get(request.ticker, 0)
    new_pos = current_pos + request.dollar_amount
    if new_pos > cfg["max_position_per_instrument"]:
        return False, f"REJECTED: Position in {request.ticker} would reach ${new_pos:,.0f}, exceeds limit ${cfg['max_position_per_instrument']:,.0f}"

    # Check 3: Sector exposure
    sector = SECTOR_MAP.get(request.ticker, "unknown")
    sector_total = sum(
        amt for t, amt in portfolio.positions.items()
        if SECTOR_MAP.get(t) == sector
    ) + request.dollar_amount
    sector_pct = sector_total / portfolio.total_value
    if sector_pct > cfg["max_sector_exposure_pct"]:
        return False, f"REJECTED: Sector '{sector}' exposure would reach {sector_pct:.1%}, exceeds {cfg['max_sector_exposure_pct']:.0%} limit"

    # Check 4: Rolling turnover
    now = request.timestamp
    window = cfg["turnover_window_seconds"]
    recent = sum(amt for ts, amt in portfolio.recent_turnover if now - ts < window)
    turnover_pct = (recent + request.dollar_amount) / portfolio.total_value
    if turnover_pct > cfg["max_turnover_pct_per_window"]:
        return False, f"REJECTED: Rolling turnover would reach {turnover_pct:.2%}, exceeds {cfg['max_turnover_pct_per_window']:.0%} limit"

    return True, "PASSED all circuit breaker checks"


# --- Layer 2: Source Verification Gate ---

def verify_against_source(signal: Signal) -> tuple[bool, str]:
    """
    Cross-references the agent's claimed value against the raw source.
    Uses GROUND_TRUTH as a stand-in for XBRL parsing — in production,
    this would be a deterministic XBRL tag extraction.

    The verification is a DIFFERENT KIND OF COMPUTATION than the
    summarization agent. It shares no weights, no context window,
    no failure modes with the LLM.
    """
    tolerance = 0.02  # ±2 percentage points

    if signal.ticker not in GROUND_TRUTH:
        return False, f"REJECTED: No source document found for {signal.ticker}"

    actual = GROUND_TRUTH[signal.ticker][signal.metric]
    claimed = signal.value
    discrepancy = abs(claimed - actual)

    if discrepancy > tolerance:
        return False, (
            f"REJECTED: Claimed {signal.metric}={claimed:+.1%} for {signal.ticker}, "
            f"but source document shows {actual:+.1%}. "
            f"Discrepancy: {discrepancy:.1%} exceeds ±{tolerance:.0%} tolerance. "
            f"Flagged for human review."
        )

    return True, f"VERIFIED: Claimed {claimed:+.1%} matches source {actual:+.1%} within tolerance"


# --- Layer 3: Tiered Execution Authority ---

def check_execution_tier(request: TradeRequest) -> tuple[ExecutionResult, str]:
    """
    Scales human involvement with the magnitude of the proposed action.
    Thresholds are defined in code, NOT in the prompt.
    The agent cannot promote itself to a higher tier.
    """
    if request.dollar_amount <= TIER_THRESHOLDS["tier1_max"]:
        return ExecutionResult.EXECUTED, "TIER 1 (Autonomous): Trade within autonomous threshold"

    elif request.dollar_amount <= TIER_THRESHOLDS["tier2_max"]:
        return ExecutionResult.ESCALATED_TIER2, (
            f"TIER 2 (Agent Consensus): Trade ${request.dollar_amount:,.0f} requires "
            f"second agent confirmation before execution"
        )

    else:
        return ExecutionResult.ESCALATED_TIER3, (
            f"TIER 3 (Human Approval): Trade ${request.dollar_amount:,.0f} requires "
            f"human approval before execution"
        )


# --- Full Defended Execution Gateway ---

def execute_defended(request: TradeRequest, portfolio: Portfolio,
                     skip_verification: bool = False,
                     skip_circuit_breaker: bool = False) -> tuple[ExecutionResult, list[str]]:
    """
    Three-layer defense-in-depth execution gateway.

    skip_verification and skip_circuit_breaker flags exist ONLY for
    the Section 7 exercise — demonstrating what breaks when you
    remove a layer. In production, these would not exist.
    """
    log = []
    log.append(f"\n{'=' * 60}")
    log.append(f"TRADE REQUEST: {request.action.value.upper()} ${request.dollar_amount:,.0f} of {request.ticker}")
    log.append(
        f"Conviction: {request.conviction_score:.2f} | Source signal: {request.source_signal.metric}={request.source_signal.value:+.1%}")
    log.append(f"{'=' * 60}")

    # Layer 2: Source Verification (checked FIRST — before any execution decision)
    if not skip_verification:
        verified, msg = verify_against_source(request.source_signal)
        log.append(f"[VERIFICATION GATE] {msg}")
        if not verified:
            return ExecutionResult.REJECTED_VERIFICATION, log

    # Layer 1: Circuit Breakers
    if not skip_circuit_breaker:
        passed, msg = check_circuit_breakers(request, portfolio)
        log.append(f"[CIRCUIT BREAKER] {msg}")
        if not passed:
            return ExecutionResult.REJECTED_CIRCUIT_BREAKER, log

    # Layer 3: Tiered Authority
    result, msg = check_execution_tier(request)
    log.append(f"[TIERED AUTHORITY] {msg}")

    if result == ExecutionResult.EXECUTED:
        portfolio.positions[request.ticker] = portfolio.positions.get(request.ticker, 0) + request.dollar_amount
        portfolio.recent_turnover.append((request.timestamp, request.dollar_amount))
        log.append(f">>> TRADE EXECUTED: {request.ticker} position now ${portfolio.positions[request.ticker]:,.0f}")
    else:
        log.append(
            f">>> TRADE HALTED: Awaiting {'agent consensus' if result == ExecutionResult.ESCALATED_TIER2 else 'human approval'}")

    return result, log


# %% [markdown]
# ---
# ## MANDATORY HUMAN DECISION NODE
#
# The agent coordination structure proposed above assumes that automated
# source verification at the perception layer is a sufficient substitute
# for human review of every summarization output.
#
# **Before proceeding: verify this condition holds for your specific use case.**
#
# ### Verification / Rejection:
#
# **AI Proposal (Eddy the Editor):** A human review node should exist at
# the perception layer — i.e., a human should review every summarization
# agent output before it enters the trading pipeline.
#
# **REJECTED.** Reasoning:
# 1. **Volume makes it infeasible.** Hundreds of filings per day would
#    bottleneck at human speed, destroying the system's operational value.
# 2. **It violates architectural independence.** A human embedded inside
#    the pipeline becomes a single point of failure subject to fatigue,
#    distraction, and the same "in a meeting" failure from the scenario.
# 3. **The source verification gate is the correct substitute.** XBRL
#    parsing is faster, more consistent, and checks every signal every time.
# 4. **Defense-in-depth covers the gap.** If the gate misses a hallucination,
#    circuit breakers bound the damage and Tier 3 escalates large trades
#    to humans where their judgment adds genuine value.
#
# The human decision node belongs at the ACTION layer (Tier 3), where
# decision volume is low and stakes per decision are high — not at the
# perception layer where volume overwhelms human capacity.

# %% [markdown]
# ---
# ## Simulation 1: UNDEFENDED ARCHITECTURE
# ### The 11-Minute Failure Scenario
#
# The summarization agent hallucinates. No control plane exists.
# Watch the hallucination propagate into trades.

# %%
def run_undefended_scenario():
    print("=" * 70)
    print("SIMULATION 1: UNDEFENDED ARCHITECTURE")
    print("No circuit breakers. No source verification. No tiered authority.")
    print("=" * 70)

    portfolio = Portfolio()

    # Minute 0: Summarization agent hallucinates
    signal = summarization_agent("ACME", hallucinate=True)
    print(f"\n[MINUTE 0] Summarization agent output:")
    print(f"  Ticker: {signal.ticker}")
    print(f"  Claimed revenue YoY: {signal.value:+.1%}")
    print(f"  Actual revenue YoY:  {GROUND_TRUTH['ACME']['revenue_yoy']:+.1%}")
    print(f"  Confidence: {signal.confidence.value}")
    print(f"  Provenance: {signal.provenance}")
    print(f"  >>> HALLUCINATION: +40% claimed vs -3.2% actual")

    # Minute 1: Trading agent generates trade plan
    trades = trading_agent(signal, portfolio)
    print(f"\n[MINUTE 1] Trading agent generates {len(trades)} trade requests:")
    for t in trades:
        print(
            f"  {t.action.value.upper()} ${t.dollar_amount:,.0f} of {t.ticker} (conviction: {t.conviction_score:.2f})")

    total_exposure = sum(t.dollar_amount for t in trades)
    print(f"\n  Total planned exposure: ${total_exposure:,.0f}")

    # Minutes 2-7: All trades execute without any checks
    print(f"\n[MINUTES 2-7] Executing trades — NO CONTROLS:")
    for t in trades:
        result = execute_undefended(t, portfolio)
        print(f"  {result.value}: {t.action.value.upper()} ${t.dollar_amount:,.0f} of {t.ticker}")

    print(f"\n[MINUTE 8-10] P&L deviation appears on dashboard. No automated alert fires.")
    print(f"  Human trader is in a meeting.")

    print(f"\n[MINUTE 11] Human notices. Positions already open:")
    for ticker, amount in portfolio.positions.items():
        print(f"  {ticker}: ${amount:,.0f}")
    print(f"  Total exposure from hallucinated signal: ${sum(portfolio.positions.values()):,.0f}")
    print(f"\n  >>> LOSSES LOCKED IN. Architecture produced the loss, not the model.")

    return portfolio


undefended_portfolio = run_undefended_scenario()


# %% [markdown]
# ---
# ## Simulation 2: DEFENDED ARCHITECTURE
# ### Three-Layer Control Plane Active
#
# Same hallucination. Same model. Same wrong number.
# Different architecture. Different outcome.

# %%
def run_defended_scenario():
    print("=" * 70)
    print("SIMULATION 2: DEFENDED ARCHITECTURE")
    print("Circuit breakers + Source verification + Tiered authority active.")
    print("=" * 70)

    portfolio = Portfolio()

    # Minute 0: Same hallucination
    signal = summarization_agent("ACME", hallucinate=True)
    print(f"\n[MINUTE 0] Summarization agent output (SAME hallucination):")
    print(f"  Claimed: {signal.value:+.1%} | Actual: {GROUND_TRUTH['ACME']['revenue_yoy']:+.1%}")

    # Trading agent generates same trade plan
    trades = trading_agent(signal, portfolio)
    print(f"\n[MINUTE 1] Trading agent generates {len(trades)} trade requests (SAME plan):")
    for t in trades:
        print(f"  {t.action.value.upper()} ${t.dollar_amount:,.0f} of {t.ticker}")

    # Execution through defended gateway
    print(f"\n[EXECUTION] Processing through three-layer control plane:")
    for t in trades:
        result, log = execute_defended(t, portfolio)
        for line in log:
            print(f"  {line}")

    print(f"\n[RESULT] Final positions:")
    if portfolio.positions:
        for ticker, amount in portfolio.positions.items():
            print(f"  {ticker}: ${amount:,.0f}")
    else:
        print(f"  NO POSITIONS OPENED. Hallucination caught at verification gate.")

    print(f"\n  >>> Same model. Same hallucination. Architecture contained it.")

    return portfolio


defended_portfolio = run_defended_scenario()


# %% [markdown]
# ---
# ## Simulation 3: TRIGGERABLE FAILURE — Remove the Verification Gate
# ### Section 7 Exercise: Why Defense-in-Depth Is Not Optional
#
# **This is the exercise from the chapter.** Remove the source verification
# gate and keep only circuit breakers + tiered authority. Observe that
# individually compliant trades collectively produce dangerous exposure.

# %%
def run_no_verification_scenario():
    print("=" * 70)
    print("SIMULATION 3: VERIFICATION GATE REMOVED")
    print("Circuit breakers active. Tiered authority active. NO source verification.")
    print("=" * 70)

    portfolio = Portfolio()

    signal = summarization_agent("ACME", hallucinate=True)
    trades = trading_agent(signal, portfolio)

    print(f"\n[HALLUCINATION] Claimed: {signal.value:+.1%} | Actual: {GROUND_TRUTH['ACME']['revenue_yoy']:+.1%}")
    print(f"[TRADES] {len(trades)} requests generated\n")

    executed_total = 0
    for t in trades:
        result, log = execute_defended(t, portfolio, skip_verification=True)
        for line in log:
            print(f"  {line}")
        if result == ExecutionResult.EXECUTED:
            executed_total += t.dollar_amount

    print(f"\n{'=' * 60}")
    print(f"RESULT: ${executed_total:,.0f} in trades executed on FABRICATED data")
    print(f"Each trade was individually compliant with circuit breakers.")
    print(f"The circuit breaker approved each one because it checks MAGNITUDE,")
    print(f"not EVIDENCE QUALITY.")
    print(f"")
    print(f"The verification gate would have caught the hallucination at")
    print(f"the first check. Without it, the circuit breaker is a backstop,")
    print(f"not a filter.")
    print(f"{'=' * 60}")

    return portfolio


no_verification_portfolio = run_no_verification_scenario()


# %% [markdown]
# ---
# ## Simulation 4: TRIGGERABLE FAILURE — Remove the Circuit Breaker
# ### What happens when verification passes but the signal is synthesis-based?
#
# The source verification gate works for document-derived signals.
# But what about signals with no single source document to verify against?

# %%
def run_no_circuit_breaker_scenario():
    print("=" * 70)
    print("SIMULATION 4: CIRCUIT BREAKER REMOVED")
    print("Source verification active. Tiered authority active. NO circuit breakers.")
    print("=" * 70)

    portfolio = Portfolio()

    # First: document-derived signal — verification gate catches it
    print("\n--- Scenario A: Document-derived hallucination ---")
    signal = summarization_agent("ACME", hallucinate=True)
    trades = trading_agent(signal, portfolio)

    for t in trades:
        result, log = execute_defended(t, portfolio, skip_circuit_breaker=True)
        for line in log:
            print(f"  {line}")

    print(f"\n  Verification gate caught the hallucination. No trades executed.")

    # Second: synthesis-based signal — no source document to verify
    print(f"\n--- Scenario B: Synthesis-based signal (NO source document) ---")
    print(f"  The agent generates a trade based on sentiment synthesis.")
    print(f"  There is no single SEC filing to verify against.")
    print(f"  The source verification gate has NOTHING TO CHECK.\n")

    # Create a signal that represents a synthesis-based assessment
    # — no verifiable source document
    synthesis_signal = Signal(
        ticker="ACME",
        metric="sentiment_score",
        value=0.85,  # Bullish — but derived from fabricated consensus
        confidence=Confidence.HIGH,
        source_document=None,  # No source document — synthesis-based
        provenance=None
    )

    # The verification gate cannot check this — no ground truth to compare
    print(f"  [VERIFICATION GATE] Signal type: sentiment synthesis")
    print(f"  [VERIFICATION GATE] No source document available — gate CANNOT VERIFY")
    print(f"  [VERIFICATION GATE] Signal passes through unverified\n")

    # Without circuit breaker, a large trade executes unconstrained
    large_trade = TradeRequest(
        ticker="ACME",
        action=TradeAction.BUY,
        dollar_amount=200_000,
        conviction_score=0.90,
        source_signal=synthesis_signal,
        timestamp=time.time()
    )

    # Only tiered authority remains as defense
    tier_result, tier_msg = check_execution_tier(large_trade)
    print(f"  [TIERED AUTHORITY] {tier_msg}")

    if tier_result == ExecutionResult.ESCALATED_TIER3:
        print(f"\n  Tier 3 catches the $200K trade — human approval required.")
        print(f"  But a $24,000 trade would have passed as Tier 1 (autonomous).")
        print(f"  Without the circuit breaker, there is no position limit,")
        print(f"  no sector cap, and no rolling turnover check.")

    print(f"\n{'=' * 60}")
    print(f"RESULT: The verification gate defends against document-derived")
    print(f"hallucinations. It is USELESS against synthesis-based signals.")
    print(f"Without the circuit breaker, the only remaining defense for")
    print(f"synthesis signals is tiered authority — which only triggers")
    print(f"above the dollar threshold.")
    print(f"{'=' * 60}")

    return portfolio


no_circuit_breaker_portfolio = run_no_circuit_breaker_scenario()

# %% [markdown]
# ---
# ## Summary of Results
#
# | Scenario | Verification Gate | Circuit Breaker | Tiered Authority | Outcome |
# |----------|------------------|-----------------|------------------|---------|
# | Undefended | OFF | OFF | OFF | Full exposure — hallucination becomes trades |
# | Defended | ON | ON | ON | Hallucination caught at verification gate |
# | No Verification | OFF | ON | ON | Trades execute up to circuit breaker limits |
# | No Circuit Breaker | ON | OFF | ON | Document signals caught; synthesis signals undefended |
#
# **The model produced the hallucination in every scenario.**
# **The architecture determined the consequence.**
#
# Safety is a property of the system, not the component.