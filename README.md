# Chapter 20: Trust at Scale — Financial Trading Agents and the Hallucination Stakes

**Design of Agentic Systems with Case Studies**  
**Chapter Type:** Type D — Governance and Risk Analysis  
**Author:** Rithwik Srivastava

---

## Core Claim

The failure modes of agentic systems in high-stakes domains are qualitatively worse than LLM failure modes because agents *act* on hallucinated information. A hallucinated market trend that an LLM states is a wrong answer; a hallucinated market trend that a trading agent acts on is a financial loss. The difference between language model risk and agentic risk is the difference between saying something false and doing something harmful.

**Architecture is the leverage point, not the model.** The same hallucination produces zero harm in a defended architecture and six-figure losses in an undefended one. Safety is a property of the system, not the component.

---

## Repository Contents

| File | Description |
|------|-------------|
| `chapter20.md` | Full publication-ready chapter prose (~5,000 words) |
| `chapter20_threat_model.py` | Threat model demo — four triggerable simulations |
| `authors_note.md` | 3-page pedagogical report on design choices, tool usage, and the Human Decision Node |
| `figures/` | Chapter figures (causal chain, defense architecture, tiered authority flow) |

---

## Running the Demo

### Prerequisites

- Python 3.10+
- No external dependencies required (standard library only)

### Run

```bash
python chapter20_threat_model.py
```

### What You'll See

The demo runs four simulations of the same hallucination (a fabricated 40% revenue beat from an SEC filing summarization agent) through different architectural configurations:

| Simulation | Verification Gate | Circuit Breaker | Tiered Authority | Outcome |
|-----------|------------------|-----------------|------------------|---------|
| 1: Undefended | OFF | OFF | OFF | $209K in trades executed on fabricated data |
| 2: Defended | ON | ON | ON | Hallucination caught — no trades executed |
| 3: No Verification | OFF | ON | ON | Trades rejected by circuit breaker (magnitude) |
| 4: No Circuit Breaker | ON | OFF | ON | Document signals caught; synthesis signals undefended |

### Triggering the Failure Mode

To observe the core failure, run Simulation 1 (undefended) and trace how the hallucinated signal propagates through seven architectural gaps — from confabulation to irreversible loss. Then compare with Simulation 2 to see the same hallucination contained by the three-layer control plane.

To observe defense-in-depth limitations, run Simulations 3 and 4 to see what breaks when individual layers are removed.

---

## The Three-Layer Defense Architecture

1. **Circuit Breakers** — Hard-coded limits on position size, sector exposure, trade size, and rolling turnover. Enforced by the execution gateway in code, not in the prompt. Bounds *magnitude* of agent actions.

2. **Source Verification Gates** — Deterministic cross-reference of the summarization agent's claims against XBRL-tagged source data. Operates on structured data, not language. Shares no weights, context, or failure modes with the LLM. Bounds *evidence quality*.

3. **Tiered Execution Authority** — Scales human involvement with trade size. Tier 1 (< $25K): autonomous. Tier 2 ($25K–$100K): second agent confirmation. Tier 3 (> $100K): human approval required. Thresholds enforced in code. Bounds *autonomy*.

---

## Human Decision Node

During editorial review, the AI editor proposed adding a human review node at the perception layer (summarization agent output). This was **rejected** because:

- Signal volume (hundreds of filings/day) makes human review a bottleneck that destroys operational viability
- A human inside the pipeline violates architectural independence and is subject to the same attention failures as the original scenario
- The XBRL-based verification gate is the correct automated substitute at the perception layer
- Defense-in-depth ensures gate failures are caught downstream at the action layer, where human judgment adds genuine value

Full reasoning documented in `authors_note.md` and demonstrated in the video.

---

## Video

[Video Link — Unlisted YouTube/Vimeo]

Structure: Explain (2–3 min) → Show (5–6 min) → Try (2–3 min)

---

## Tools Used

- **Bookie the Bookmaker** — Chapter prose generation
- **Eddy the Editor** — Pedagogical audit and revision
- **Figure Architect** — High-assertion zone figure prompts