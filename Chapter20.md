# Chapter 20: Trust at Scale — Financial Trading Agents and the Hallucination Stakes

---

## 1. The Scenario

On a Tuesday morning in late Q3, a portfolio rebalancing agent at a mid-size quantitative fund did exactly what it was designed to do. It read a signal, assessed conviction, and executed trades. In eleven minutes, it moved six figures across three correlated equities. Every action was consistent with its objective function. Every trade was syntactically correct. And every one of them was wrong — not because the agent's logic failed, but because the evidence it acted on did not exist.

The chain of events began one layer deeper, in a summarization sub-agent whose job was straightforward: ingest a newly published SEC 10-Q filing, extract key financial metrics, and pass a structured summary upstream to the trading agent. The filing was real. The company was real. The numbers the sub-agent reported were not. Where the source document disclosed a modest revenue decline of 3.2% year-over-year, the sub-agent's summary stated a 40% revenue beat — a figure so dramatic that, had it been true, it would have represented the strongest quarter in the company's history.

The summarization agent did not flag uncertainty. It did not hedge. It produced a cleanly formatted JSON object with a revenue figure, a percentage change, and a confidence tag reading "high." The trading agent received this object the way it received every other signal in its pipeline: as data. It scored the signal against its portfolio model, identified it as a high-conviction catalyst for rebalancing, and began executing. First, a long position in the company itself. Then, within seconds, correlated positions in two sector peers whose price movements historically tracked the target equity. The agent was doing its job. The problem was that its job had been built on a hallucination.

For eleven minutes, no human intervened. The fund's risk dashboard updated in near-real-time, but the trader responsible for this portfolio was reviewing a different strategy's performance in a morning meeting. By the time the P&L anomaly became visible — a sharp, unexplained deviation from the portfolio's expected return profile — the positions were already open, the market had begun to move against them, and the cost of unwinding was climbing. The losses, when they were finally tallied, were not catastrophic in absolute terms. The fund survived. But the lesson was structural, not financial: the damage was not caused by a model getting an answer wrong. It was caused by an architecture that allowed a wrong answer to become a real trade.

This distinction — between a wrong answer and a wrong action — is the subject of this chapter.

---

## 2. The Question

When an AI system can act on its own outputs, what determines whether a hallucination remains a mistake on a screen or becomes an irreversible consequence in the world?

---

## 3. From Hallucination to Harm: The Category Shift

If you have worked with large language models in any capacity — summarization, question answering, code generation — you have encountered hallucination. The model produces text that is fluent, confident, and wrong. It cites papers that do not exist. It fabricates statistics. It invents historical events with convincing specificity. In the standard deployment pattern, where a human reads the output and decides what to do with it, hallucination is a quality problem. It degrades trust. It wastes time. But it does not, by itself, produce consequences beyond the screen. The human is the circuit breaker. They read, they evaluate, they act or don't act.

Agentic systems remove that circuit breaker.

When you connect a language model to execution infrastructure — APIs that place trades, send emails, modify databases, allocate resources — you change the failure mode of hallucination from an output problem to an action problem. The wrong answer is no longer sitting on a screen waiting for a human to notice it. The wrong answer is now an input to a decision pipeline that terminates in a real-world state change. This is not a difference of degree. It is a difference of kind.

To see why, you need to trace the propagation path. In the trading scenario, the hallucination moved through four stages, and each stage amplified the risk in a way that the previous stage could not have predicted or contained.

**Stage 1: Perception.** The summarization sub-agent ingested the SEC filing. At this stage, the system was operating in a domain where LLM hallucination is well-documented: long-document comprehension with numerical extraction. The model's task was to read a 47-page regulatory filing, identify the revenue line, compute the year-over-year change, and report it. Published benchmarks for LLM numerical extraction from structured financial documents report error rates between 2% and 8%, depending on document complexity, table formatting, and model size — with the highest rates occurring on filings that embed key figures in footnotes or nested tables rather than primary financial statements. This is not a rare failure mode. It is a *base rate* — a background probability of error that the system's architecture must be designed to absorb.

The mechanism of the error is specific, not mysterious. The extraction requires attending to particular numerical values buried in dense tabular formatting, and the model's output distribution assigns nonzero probability to plausible but incorrect completions. A 40% revenue beat is plausible in the abstract. It is the kind of number that exists in the model's training distribution — large revenue surprises happen, and the model has seen thousands of them described in financial text. The model does not "know" that this number is wrong, because its generation process does not compare its output against the source. It produces the most probable next token given the context, and a dramatic revenue beat is a high-probability completion in the vicinity of earnings-related language. The number is simply not the number that appeared in this filing.

The critical architectural feature at this stage is that the sub-agent produced its output with no provenance chain. The JSON object it emitted contained the number but not the location in the source document from which the number was supposedly extracted. There was no pointer back to paragraph 14 of the Management Discussion and Analysis section, no quoted text, no page reference. The output was a claim without evidence — and the downstream system had no mechanism to distinguish a claim-with-evidence from a claim-without-evidence, because both arrived in the same format.

**Stage 2: Reasoning.** The trading agent received the summarization output and did what trading agents do: it evaluated the signal against its model. The 40% revenue beat, if true, represented a material catalyst — the kind of information asymmetry that a quantitative strategy is designed to exploit. The agent's conviction-scoring module rated it highly. This is not a bug in the scoring module. Given the input it received, the score was correct. A genuine 40% revenue beat *would* be a high-conviction signal. The reasoning was valid. The premise was false.

This is the core problem with treating hallucination as a model-level issue and attempting to solve it with model-level interventions. You can improve the summarization agent's accuracy. You can fine-tune it on SEC filings. You can add confidence calibration. But as long as the downstream system treats the output as ground truth — as long as the architecture does not enforce independent verification — the reasoning layer will faithfully propagate whatever the perception layer produces, correct or not. Garbage in, garbage out is not a cliché here. It is an architectural property.

**Stage 3: Action.** The trading agent executed. It placed a market order for the target equity and, within seconds, initiated correlated positions in two sector peers. At this stage, the hallucination crossed the boundary from information to consequence. Before the trade, the wrong number was a datum in a pipeline. After the trade, it was a position on a balance sheet. The difference is irreversibility. You can correct a wrong number in a database with a single write operation. You cannot correct a wrong trade without entering the market, paying the spread, absorbing the slippage, and accepting whatever price the market offers you on the way out — which, if other participants have already moved on the same information, may be substantially worse than the price you paid on the way in.

The architecture at this stage had no position-level gate. The agent's execution authority was binary: it could trade or it could not. There was no intermediate state — no threshold below which it acted autonomously and above which it paused for confirmation. The system's designers had, implicitly, made a trust decision: they trusted the agent's reasoning enough to grant it unconstrained execution authority within its portfolio mandate. That trust was not justified by the architecture. It was assumed.

**Stage 4: Feedback.** The P&L deviation appeared in the fund's risk monitoring system within minutes. But "appeared" is not the same as "was noticed." The monitoring system displayed the data. No automated anomaly detection flagged it. No alert fired. The human trader who would have caught it was occupied elsewhere. For eleven minutes, the system operated in an open loop — executing on fabricated data with no corrective signal.

The feedback failure was not a technology problem. The fund had monitoring infrastructure. It had risk dashboards. What it lacked was a *closed-loop architectural constraint* — a mechanism that would have detected the anomaly and halted execution without requiring a human to be watching the right screen at the right time. The architecture assumed that a human would always be in the loop. The architecture was wrong.

---

## 4. Why Prompt-Level Guardrails Fail

Before turning to the defense architecture, it is worth pausing on an intervention that many teams attempt first: prompt-level guardrails. The intuition is appealing. If hallucination is the problem, then tell the model not to hallucinate. Instruct it to express uncertainty. Ask it to cite sources. Add a system prompt that says, "If you are not certain, say so."

This does not work, and the reason it does not work is structural, not empirical.

A language model's confidence, as expressed in natural language, is not a reliable proxy for its actual certainty. When a model says "I am confident that revenue increased 40%," the word "confident" is a token prediction, not a calibrated probability estimate. It is generated by the same mechanism that generated the wrong number. Asking the model to self-assess its confidence is asking the same process that produced the error to also detect the error. In formal terms, you are asking the system to be both the generator and the verifier of its own outputs, using the same weights, the same context window, and the same sampling procedure. This is not a verification architecture. It is an echo.

The same critique applies to chain-of-thought prompting as a safety mechanism. You can ask the model to "think step by step" before producing its summary. This sometimes improves accuracy on reasoning-heavy tasks. But the chain of thought is itself generated text — it is subject to the same hallucination dynamics as the final output. A model can produce a fluent, step-by-step derivation of a wrong answer. The steps will look reasonable. The conclusion will be incorrect. And the downstream agent will not be able to distinguish a correct chain of thought from a hallucinated one, because both are sequences of tokens that conform to the expected format.

The fundamental error is category confusion. Prompt-level guardrails operate in the *linguistic* layer — the space of token sequences. Execution risk operates in the *consequential* layer — the space of real-world state changes. No intervention that operates entirely in the linguistic layer can bound behavior in the consequential layer, because the mapping from language to action is mediated by the execution architecture, and the execution architecture does not read prompts. It reads API calls. A circuit breaker in the prompt is not a circuit breaker. It is a suggestion.

---

## 5. The Deterministic Control Plane

The defense architecture for agentic systems must operate in the same layer as the risk: the execution layer. This means code-enforced constraints on what the agent can do, independent of what it thinks it should do. The agent's reasoning is treated as advisory. The control plane is authoritative.

This is not a novel engineering principle. It is the same principle that governs every safety-critical system you have encountered in your engineering education. A nuclear reactor's control rods do not rely on the reactor's own sensors to decide when to drop. They drop when physical conditions cross a threshold, regardless of what the control system's model of the reactor state says. An aircraft's stick shaker does not poll the autopilot's confidence score before activating. It responds to angle-of-attack data from independent sensors. The principle is always the same: the safety mechanism must be *architecturally independent* of the system it is protecting.

In the trading context, the deterministic control plane has three layers, and each layer addresses a different failure mode.

### Layer 1: Circuit Breakers

Circuit breakers are hard-coded limits on execution parameters. They do not assess *why* the agent wants to trade. They assess *what* the agent is attempting to do and block it if the action exceeds predefined bounds.

The relevant parameters are straightforward. Maximum position size per instrument: the agent cannot hold more than $N in any single equity, regardless of conviction. Maximum sector exposure: the agent cannot allocate more than X% of the portfolio to a single sector, preventing the kind of correlated position buildup that characterized the failure scenario. Maximum dollar value per trade: no individual order can exceed $M. Maximum portfolio turnover per time window: the agent cannot restructure more than Y% of the portfolio in any rolling Z-minute period.

These limits are defined in configuration, not in the prompt. They are enforced by the execution gateway — the software layer that sits between the agent's trade requests and the broker API. The agent submits an order. The gateway checks it against the limits. If the order violates any limit, it is rejected. The agent receives an error code, not a suggestion. There is no override mechanism available to the agent. The limits can only be changed by a human with appropriate authorization, through a separate administrative interface that the agent cannot access.

Notice what the circuit breaker does and does not do. It bounds the *magnitude* of any single action. It prevents the agent from placing a catastrophically large trade in one step. But it does not assess the *quality* of the agent's reasoning. If the agent's reasoning is based on hallucinated data, the circuit breaker will happily approve a series of smaller trades that individually fall within limits but collectively produce the same dangerous exposure. This is why the circuit breaker is necessary but not sufficient.

### Layer 2: Source Verification Gates

The source verification gate addresses the problem that the circuit breaker cannot: the quality of the evidence on which the agent acts. Before any trade execution, the system cross-references the summarization agent's claims against the raw source document.

The most robust implementation begins with the source document's own structure. SEC 10-Q and 10-K filings are not just prose — they are filed in XBRL (eXtensible Business Reporting Language), a structured tagging format that marks individual financial line items with standardized identifiers. The revenue figure that the summarization agent claims to have extracted exists, in the source filing, as a tagged data element: `us-gaap:Revenues` or `us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, depending on the reporting entity's taxonomy. The verification module does not ask a language model to re-read the filing. It targets the XBRL tags directly.

The extraction process is deterministic. The module parses the filing's XBRL layer, identifies the tagged revenue elements for the current reporting period and the corresponding prior-year period, and computes the year-over-year percentage change using arithmetic — not language modeling. This computed value is then compared to the summarization agent's claimed value. If the discrepancy exceeds a tolerance threshold — ±2 percentage points is a defensible starting point, tight enough to catch the 43-percentage-point gap in the failure scenario, loose enough to accommodate minor rounding differences in how the summarization agent handles mid-quarter adjustments — the trade request is rejected and flagged for human review. The agent does not proceed.

Notice what this design accomplishes architecturally. The verification is not a second opinion. It is a *different kind of computation entirely.* The summarization agent operates in the linguistic layer — it reads prose, attends to tokens, and generates a completion. The verification module operates in the structured-data layer — it parses tags, extracts values, and performs arithmetic. These two processes share no weights, no context window, no sampling procedure, and no failure modes. The summarization agent hallucinates because it assigns probability to plausible-sounding completions. The XBRL parser cannot hallucinate — it either finds the tag and returns the value, or it does not find the tag and returns an error. The independence is not statistical coincidence. It is a consequence of the two systems operating on fundamentally different representations of the same source.

A more sophisticated implementation adds a second, independent language model as a parallel check — one that reads the prose text of the filing (not the XBRL tags) and extracts the revenue figure through comprehension. This creates a three-way comparison: the summarization agent's claim, the XBRL-derived value, and the second model's extraction. The two models are unlikely to hallucinate the same wrong number for the same structural reason: they operate on different representations of the source (one on raw XBRL tags, one on prose text), use different architectures, and are not conditioned on each other's outputs. Their failure modes are statistically independent in the same way that two instruments measuring the same physical quantity through different physical principles are unlikely to produce the same systematic error.

This independence has a boundary, and the boundary matters. If the source document itself contains an error — if the XBRL tagging is inconsistent with the prose disclosure, or if the company filed incorrect figures that were later amended — both the parser and the second model will validate a number that is "correct per source" but misleading. The verification gate checks the agent's claims against the source. It does not check the source against reality. This is a known limitation, not a design flaw: the gate's job is to prevent the agent from acting on numbers it invented. Preventing the agent from acting on numbers the *company* misreported is a different problem, addressed by different mechanisms (audit trails, restatement monitoring, regulatory alerts) that operate on different timescales.

One architectural note deserves explicit attention: why is there no human review node at the perception layer? The answer is operational mathematics. A fund processing hundreds of SEC filings per day cannot route every summarization output through a human reviewer without destroying the system's operational viability — the bottleneck would reduce the agent's throughput to the speed of a human reader, eliminating the reason for building the agent in the first place. The human decision node belongs at the action layer (Tier 3), where the volume of decisions requiring review is smaller by an order of magnitude and the stakes per decision are higher. The source verification gate is the correct automated substitute at the perception layer. And defense-in-depth ensures that the gate's failures — the edge cases where the source itself is wrong, or where the XBRL tags are missing — are caught by the downstream layers before they produce irreversible consequences.

The source verification gate addresses the *basis* of the agent's reasoning. But it has its own structural limitation: it can only verify claims that have a verifiable source. If the agent acts on a signal that is not derived from a specific document — a pattern recognition output, a sentiment score, a correlation signal — the source verification gate has nothing to check against. This is why it, too, is necessary but not sufficient.

### Layer 3: Tiered Execution Authority

The third layer addresses the residual risk that survives the first two layers: the possibility that a trade is within position limits, passes source verification, and is still wrong — perhaps because the source itself is misleading, or because the agent's interpretation of a verified fact is flawed.

Tiered execution authority works by scaling human involvement with the magnitude and novelty of the proposed action. The system defines three tiers:

*Tier 1 (Autonomous):* Trades below a dollar threshold and within well-established patterns — routine rebalancing, small position adjustments that the agent has executed many times before. These execute without human involvement. The threshold is set conservatively, based on the fund's risk tolerance and the agent's historical accuracy.

*Tier 2 (Agent Consensus):* Trades between the Tier 1 threshold and a higher limit. These require confirmation from a second, independent agent — one with a different architecture, different training data, or at minimum a different prompt and context window. If the second agent disagrees with the proposed trade, execution pauses and the request is escalated.

*Tier 3 (Human Approval):* Trades above the Tier 2 threshold, or any trade that the system flags as anomalous — unusual sector concentration, unusual timing, unusual size relative to the agent's recent behavior. These require explicit human approval before execution. The human receives a structured briefing: the proposed trade, the evidence on which it is based, the source verification status, and the agent's stated reasoning. The human approves, rejects, or modifies.

The thresholds are defined in code. They are not suggestions to the agent. They are enforced by the execution gateway, the same infrastructure that enforces the circuit breakers. The agent cannot promote itself from Tier 1 to Tier 2 authority. It cannot bypass the human approval gate by splitting a Tier 3 trade into multiple Tier 1 trades — because the circuit breaker's rolling turnover limit catches exactly that pattern.

The three layers interact. The circuit breaker bounds magnitude. The source verification gate bounds evidence quality. The tiered authority bounds autonomy. Together, they create a defense-in-depth architecture where no single layer's failure is sufficient to produce the catastrophic outcome.

---

## 6. The Failure Case: Anatomy of Eleven Minutes

Return now to the original scenario and trace the causal chain with precision, because every link in this chain is an architectural gap that the deterministic control plane is designed to close.

**Minute 0.** The summarization sub-agent completes its processing of the SEC 10-Q filing. Its output is a JSON object: `{"ticker": "ACME", "metric": "revenue_yoy", "value": 0.40, "confidence": "high"}`. The value is fabricated. The source document contains a revenue decline of 3.2%. No source verification gate exists in the pipeline. The output passes directly to the trading agent.

*Architectural gap:* No independent verification of the sub-agent's claims against the source document. The pipeline trusts the sub-agent's output by default.

**Minute 1.** The trading agent receives the signal, scores it against its portfolio model, and classifies it as a high-conviction catalyst. The conviction score is mathematically correct given the input. A 40% revenue beat is, objectively, a material signal. The agent's reasoning module produces a trade plan: long ACME, long two correlated sector peers (BETA and GAMMA), with position sizes proportional to the conviction score and the portfolio's current exposure.

*Architectural gap:* No mechanism to distinguish between "high conviction because the evidence is strong" and "high conviction because the fabricated evidence looks strong." The conviction-scoring module treats all inputs as equally trustworthy.

**Minute 2.** The agent submits its first order: a long position in ACME. No circuit breaker exists. No position limit is enforced. The order executes at market price.

*Architectural gap:* No hard-coded limit on position size. The agent's execution authority is unconstrained.

**Minutes 3 through 7.** The agent executes correlated positions in BETA and GAMMA. Each trade is based on the same fabricated signal — the hallucinated revenue beat in ACME — propagated through the agent's correlation model. The portfolio's sector exposure climbs. The total position across the three equities reaches six figures.

*Architectural gap:* No sector exposure cap. No rolling turnover limit. No mechanism to detect that multiple trades are derived from a single unverified signal. The correlation amplifies the exposure without any additional evidence.

**Minutes 8 through 10.** The market begins to move against the positions. The P&L deviation appears on the fund's risk dashboard. The dashboard updates correctly. No automated alert fires, because the anomaly detection thresholds are set for end-of-day review, not intraday monitoring. The human trader who manages this portfolio is in a meeting.

*Architectural gap:* No real-time anomaly detection with automated halt capability. The monitoring system is informational, not interventional. It displays data; it does not act on it.

**Minute 11.** The human trader returns to his terminal, sees the P&L deviation, and begins investigating. He identifies the positions, traces them back to the summarization agent's output, checks the source filing, and discovers the hallucination. He begins unwinding the positions manually. The market has already moved. The cost of exiting is higher than the cost of entering. The losses are locked in.

The total causal chain: **confabulation → unverified propagation → misclassification as high-conviction signal → unconstrained autonomous execution → correlated position amplification → passive monitoring without automated intervention → delayed human detection → irreversible loss.**

Count the links. There are seven. Each one is an architectural gap. The model's hallucination is only the first link. The other six are system design decisions — decisions about verification, trust, execution authority, correlation management, monitoring, and intervention. Remove any one of the six downstream gaps, and the outcome changes. Add a source verification gate, and the fabricated signal is caught at Minute 0. Add a circuit breaker, and the position size is capped at Minute 2. Add a sector exposure limit, and the correlated amplification is blocked at Minute 3. Add real-time anomaly detection with automated halt, and the deviation triggers a pause at Minute 8. Add tiered execution authority, and the six-figure position change requires human approval before it begins.

The model produced the hallucination. The architecture produced the loss.

---

## 7. The Exercise: Why Defense-in-Depth Is Not Optional

You now have a complete defense architecture with three layers: circuit breakers, source verification gates, and tiered execution authority. To understand why all three are necessary, remove one and observe what happens.

**Remove the source verification gate.** Keep the circuit breakers and tiered execution authority in place. Re-run the scenario.

The summarization agent hallucinates the same 40% revenue beat. The trading agent receives it, scores it as high conviction, and generates a trade plan. The circuit breaker is active: no single trade can exceed $25,000. The Tier 1 threshold is $25,000. The agent submits its first trade for ACME: $24,500, just under the limit. It executes autonomously. The agent submits a second trade for BETA: $24,800. It executes. A third for GAMMA: $23,900. It executes. Within Tier 1, each trade is individually compliant. The circuit breaker approves each one.

But the rolling turnover limit — if it is calibrated correctly — catches the pattern. In five minutes, the agent has turned over $73,200 of the portfolio, which exceeds the 2% rolling limit for a 15-minute window. The circuit breaker halts further execution. The agent has already opened $73,200 in positions based on fabricated data.

Now consider: is $73,200 acceptable? That depends on the fund's risk tolerance. But the deeper problem is that the circuit breaker approved every individual trade. It could not detect that the *basis* for all three trades was a single unverified signal. The circuit breaker operates on magnitudes, not on evidence quality. It bounds the size of the mistake. It does not prevent the mistake from occurring.

Without the source verification gate, the system will execute incorrect trades up to the limit that the circuit breaker allows. For a fund running hundreds of millions of dollars, a circuit breaker calibrated to permit useful trading activity will necessarily permit a damaging volume of hallucination-driven trades. The circuit breaker is a backstop, not a filter.

**Now remove the circuit breaker instead.** Keep the source verification gate and tiered execution authority. Re-run the scenario.

The summarization agent hallucinates. The source verification gate catches it: the claimed revenue figure does not match the source document. Execution halts. No trade is placed. The system works.

But this only works because the hallucination was about a verifiable claim — a number in a specific document. Now consider a different scenario: the agent generates a trade based on a sentiment signal that it synthesized from multiple news articles. There is no single source document to verify against. The source verification gate has nothing to check. The agent submits a $200,000 trade. Without the circuit breaker, it executes at full size. Without tiered authority, no human is consulted.

The source verification gate is a powerful defense against document-derived hallucinations. It is useless against hallucinations that arise from synthesis, interpretation, or pattern recognition — precisely the kinds of reasoning that make agentic systems valuable in the first place.

Each layer defends against a failure mode that the other layers cannot address. The circuit breaker bounds magnitude. The source verification gate bounds evidence quality for verifiable claims. The tiered authority bounds autonomy for high-stakes actions. Remove any layer, and a class of failures becomes undefended. This is not a theoretical argument. It is a direct consequence of the fact that each layer operates on a different property of the agent's behavior, and no single property is sufficient to characterize safety.

---

## 8. The Second Failure Mode: When the Source Is Real but the Consensus Is Not

The failure scenario in Section 6 turned on a fabricated number — a hallucination with a clear, verifiable gap between what the source said and what the agent claimed. The defense architecture caught it because the source verification gate had something concrete to check against. But not all hallucination-driven failures are this clean.

Consider a different scenario at the same fund. A sentiment synthesis agent — distinct from the summarization sub-agent — aggregates headlines from 15 financial news sources covering a semiconductor company. Its job is to produce a directional sentiment classification: bullish, bearish, or neutral. Twelve of the fifteen sources report neutral-to-negative coverage about supply chain delays affecting the company's Q4 production timeline. Three sources report a rumor about a major contract win with a hyperscale cloud provider — a deal that, if real, would more than offset the supply chain concerns.

The three bullish sources are technically real. They are published articles from recognized outlets. But they all trace to the same origin: an unverified post on a social media platform by an account with no established track record, which one financial blog picked up, and which two wire services then repeated with attribution to the blog. The rumor is one signal, reported three times, not three independent signals.

The synthesis agent does not perform source genealogy. It processes fifteen headlines. It weights them. And here is where the failure mechanism operates: the language around the contract-win rumor is more emotionally charged than the supply-chain coverage. The rumor articles use superlatives ("transformative deal," "massive expansion"), urgency markers ("imminent announcement"), and specificity cues (a named cloud provider, a dollar figure). The supply-chain articles use measured, hedged language ("may face delays," "uncertain timeline"). The synthesis agent's attention mechanism assigns disproportionate weight to the more linguistically salient signal — not because it has assessed the signal's reliability, but because salience and reliability are conflated in the model's learned representations. The output: bullish sentiment, moderate-to-high confidence. The trading agent acts on it.

Trace this through the defense architecture. The source verification gate cannot catch the error, because there is no single source document to verify against. The signal is not a numerical extraction from a filing. It is a synthesis across fifteen real articles, and the individual articles are not fabricated — they exist, they are published, and they say what the agent claims they say. The error is not in what the sources say. It is in the *independence structure* of the sources. The agent treated three repetitions of one unverified rumor as three independent confirmations. It fabricated a consensus.

The circuit breaker limits the damage — the trade size is capped, the sector exposure is bounded, the rolling turnover limit constrains the rate of execution. But the circuit breaker does not prevent the trade from occurring. The tiered authority catches it if the trade exceeds the Tier 1 threshold. But if the sentiment-driven trade is modest — within Tier 1's autonomous range — it executes without human review, based on a confidence score derived from a manufactured agreement among sources that are, in reality, a single unverified claim in triplicate.

This failure mode reveals a gap in the three-layer architecture as described. The existing layers bound magnitude (circuit breakers), verify claims against source documents (verification gates), and scale human involvement with trade size (tiered authority). None of them assess the *independence or quality of the sources themselves.* For document-derived signals, this gap is covered by the verification gate's structural approach — XBRL tags do not have independence problems. For synthesis-derived signals, the gap is real.

The principled response is a fourth consideration for synthesis-based signals: a **source independence check** that traces multiple inputs to determine whether they originate from distinct, independent sources or whether they are repetitions, derivatives, or echoes of a single origin. In practice, this means tracking the citation chain of each input — identifying the original source, flagging when multiple inputs cite the same origin, and discounting repeated signals proportionally. This is, in the current state of the art, an open problem. Reliable automated source genealogy across heterogeneous media is not a solved engineering task. But naming the gap is the first step toward closing it, and the gap's existence reinforces the chapter's central argument: the defense architecture must be designed for the *specific failure modes* of the signals it processes, and a single verification strategy does not generalize across signal types.

The first failure case (Section 6) demonstrated what happens when the architecture trusts a fabricated number. This second case demonstrates what happens when the architecture trusts a fabricated consensus. The model produced the error. The architecture determined the consequence. The principle holds in both cases, even when the mechanism differs.

---

## 9. The Architectural Argument

Step back from the specifics of trading and consider what this chapter has demonstrated about agentic AI systems in general.

The hallucination rate of the underlying model did not change between the safe and unsafe architectures. The same summarization agent, with the same weights, the same prompt, and the same tendency to confabulate, produced the same wrong number in both cases. What changed was the system's response to that wrong number. In the undefended architecture, the wrong number became a trade. In the defended architecture, it was caught, flagged, and halted before it could produce consequences.

This means that the risk of an agentic system is not primarily a function of the model's accuracy. It is primarily a function of the architecture's ability to contain errors when they inevitably occur. Models will hallucinate. The question is not whether, but what happens when they do. And the answer to that question is written in the architecture — in the execution gateways, the verification modules, the authority tiers, the monitoring systems, and the intervention mechanisms that stand between the model's output and the world's state.

The design decision, then, is not "how do we make the model hallucinate less?" That is a worthy research goal, but it is not a safety architecture. The design decision is: "given that the model will hallucinate at some nonzero rate, what execution-layer constraints ensure that hallucinations cannot propagate into irreversible harm?" This is a systems engineering question, not a machine learning question. And it has a systems engineering answer: deterministic controls, defense-in-depth, independent verification, and mandatory human decision nodes at the boundaries of high-consequence action.

The model is a component. The architecture is the system. Safety is a property of the system, not the component.

---

## 10. Student Activities

### Problem 1: Threshold Calibration (Quantitative)

A trading agent operates under a tiered execution authority with Tier 1 (autonomous) at $25,000, Tier 2 (agent consensus) at $100,000, and Tier 3 (human approval) above $100,000. The fund's acceptable single-event loss from a hallucination-driven trade is $50,000. The historical hallucination rate for the summarization sub-agent is 2.3% on numerical extraction tasks, and the source verification gate catches 91% of hallucinated numerical claims.

*(Note: The 2.3% hallucination rate and 91% gate effectiveness are illustrative parameters for this calculation exercise, not empirical measurements from a specific deployment. The 2.3% figure falls within the 2–8% range reported in published benchmarks for LLM numerical extraction from structured financial documents, representing a well-tuned extraction pipeline rather than a worst case. Your analysis should treat these as given parameters and focus on the architectural implications of the calculation's results.)*

Calculate the expected loss per 1,000 signals processed under the current architecture. Then determine whether the Tier 1 threshold of $25,000 is appropriately set given the fund's loss tolerance, or whether it must be lowered. Show your work. State your assumptions about the distribution of trade sizes within Tier 1.

### Problem 2: Failure Mode Analysis (Analytical)

The source verification gate in Section 5 uses a deterministic comparison between the claimed value and an independently extracted value from the source document. Identify three specific failure modes of this gate — scenarios in which the gate approves a hallucinated claim as verified. For each failure mode, propose an architectural modification that addresses it without introducing an additional LLM call. Justify why you avoided using a second LLM.

### Problem 3: Autonomy-Safety Trade-off (Design)

A competing quantitative fund argues that human-in-the-loop gates at Tier 3 make their system too slow to capture time-sensitive trading opportunities. They propose eliminating the human gate and replacing it with a three-agent consensus mechanism: three independent agents must agree before any trade above $100,000 executes. Evaluate this proposal. Under what conditions does agent consensus approximate human judgment? Under what conditions does it fail to do so? Design a hybrid architecture that preserves speed for time-critical opportunities while maintaining a human decision node for the failure modes that agent consensus cannot address. Specify the criteria that determine which path a given trade takes.

### Problem 4: Extending the Control Plane (Open-Ended Design)

The fund in the opening scenario wants to expand its agent's capabilities to include options trading — specifically, selling covered calls against existing positions. The agent's hallucination risk now includes not just fabricated price signals but also fabricated volatility estimates, which determine option pricing. Design a deterministic control plane for the options-trading extension. Your design must include at least one control that addresses volatility-specific hallucination risk and at least one control that addresses the interaction between the options positions and the underlying equity positions. Explain why the existing three-layer architecture is insufficient without modification for options trading.

---

## 11. LLM-Assisted Learning Activities

### Activity A: Causal Chain Reconstruction

Use an LLM to generate five alternative failure scenarios in which a trading agent acts on hallucinated data. For each scenario the LLM generates, you must perform the following analysis yourself: identify every link in the causal chain from hallucination to loss, classify each link as a model failure or an architectural gap, and propose a specific control-plane intervention for each architectural gap. The LLM provides the raw scenarios. You provide the engineering analysis. Do not ask the LLM to classify the links or propose the interventions — that is the cognitive work this activity is designed to develop.

*What the LLM reduces:* The cognitive load of inventing diverse failure scenarios from scratch, freeing you to focus on the higher-order task of structural analysis.

*What you must still do:* Identify the causal structure, distinguish model failures from architectural failures, and design interventions. These are the engineering judgment skills this chapter targets.

### Activity B: Control Plane Stress Testing

Present your solution to Problem 4 (the options-trading control plane) to an LLM and ask it to act as a red team: generate specific attack scenarios in which the control plane fails. For each attack the LLM identifies, determine whether it is a genuine vulnerability or a false alarm. If genuine, modify your design. If a false alarm, explain why the LLM's reasoning is incorrect. Keep a written log of your accept/reject decisions with justifications.

*What the LLM reduces:* The time required to brainstorm adversarial scenarios, which is combinatorially expensive for a single student working alone.

*What you must still do:* Evaluate each scenario against your design, make the accept/reject judgment, and modify the architecture where necessary. The LLM generates candidate attacks. You are the engineer who decides which ones matter.

---

## Chapter Summary

The transition from LLM to agentic AI is not a quantitative increase in capability. It is a qualitative change in failure mode. When a model hallucinates in a non-agentic context, the output is wrong. When an agent hallucinates, the action is wrong — and actions, unlike outputs, interact with the world in ways that may be irreversible. The architecture that connects the model to the world determines whether hallucinations are contained or propagated, caught or compounded, reversible or permanent. Prompt-level guardrails, confidence scores, and chain-of-thought reasoning operate in the linguistic layer and cannot bound behavior in the consequential layer. Safety requires execution-layer controls: circuit breakers that bound magnitude, verification gates that bound evidence quality, and tiered authority that bounds autonomy. These controls must be implemented in code, enforced by infrastructure the agent cannot modify, and designed with defense-in-depth so that no single layer's failure exposes the system to catastrophic risk. The defense architecture must also be designed for the specific failure modes of the signals it processes — a verification gate that checks claims against source documents does not protect against fabricated consensus in synthesis-based signals, and naming that gap is itself an architectural contribution. The model is a component. The architecture is the system. And the safety of the system is an architectural property, not a model property.