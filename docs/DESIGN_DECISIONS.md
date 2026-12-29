# PrismPM — Architecture & Design Decisions

This document answers the seven core design questions from Section 6 of the [Project Brief](../AI_Product_Manager_Copilot_Project_Brief.md) and summarizes how PrismPM implements the 10-layer architecture from the [System Design Guide](../AI_PM_Copilot_System_Design_Guide%20(1).pdf).

---

## 1. How do we tell a real theme (many users, same problem) from one very vocal customer?
- Every `Theme` and `FeatureRequest` tracks **two distinct counts**: `mention_count` (total feedback items) and `unique_customer_count` (distinct `customer_id`s).
- In `agents/prioritization_agent.py`, `ScoringWeights.vocal_customer_cap` (enabled by default) scores demand using `unique_customer_count` rather than raw `mention_count`.
- `detect_analytics_conflicts()` flags themes where `mention_count / unique_customer_count >= 1.5` as a **vocal-minority alert**.

## 2. What stops the system from inventing evidence in PRDs and Chat?
- **Traceability by schema**: Every `Theme` and `FeatureRequest` stores `supporting_feedback_ids` in the database.
- **Grounded PRD generation**: `agents/prd_agent.py` injects actual `feedback_id`s and verbatim excerpts into the prompt/synthesis and attaches `evidence_citations` directly to the saved `PRD`.
- **Hybrid SQL + RAG Chat**: `agents/conversational_agent.py` computes exact counts and rankings from SQLAlchemy (`structured_stats`) rather than estimating counts from retrieved vector chunks, and attaches `ChatCitation` objects (`feedback_id`, `source`, `customer_id`, `relevance_score`).

## 3. When feedback and analytics disagree, which one does PrismPM trust and how does it communicate the conflict?
- Neither is silently discarded. `detect_analytics_conflicts()` cross-references themes against `AnalyticsMetric` records linked via `related_theme`.
- If a theme has high feedback volume but low telemetry adoption (e.g., Dark Mode requests vs. `2.1%` beta adoption), PrismPM raises a `HIGH` severity `ConflictAlert` and tempers `business_value` while explaining the adjustment in `Priority.reasoning`.
- If telemetry confirms customer pain (e.g., `sso_login_failure_rate = 18.4%`), PrismPM surfaces an `INFO` alignment signal and boosts `business_value`.

## 4. How do we measure theme & sentiment accuracy?
- PrismPM includes a hand-labeled evaluation dataset in `data/labeled_eval_set.json` and automated accuracy assertions in `tests/test_agents_and_eval.py`.

## 5. A PM disagrees with the priority ranking. What can they change?
- **Before analysis**: Adjust `ScoringWeights` (`impact_weight`, `business_value_weight`, `effort_penalty_weight`, `vocal_customer_cap`).
- **After analysis (Human-in-the-Loop)**: Via `PATCH /workspaces/{id}/priorities/{feature_id}` (or Tab 3 in Streamlit), the PM can set `pm_override_score`, edit `customer_impact` / `business_value` / `implementation_effort`, add `pm_notes`, and set `pm_approved` to `approved` or `rejected`. Rejected items are excluded from `propose_roadmap()`.

## 6. How do we judge whether a generated PRD is good?
- A PrismPM PRD is evaluated on **evidence traceability** (every requirement links to real `feedback_id`s), **specificity** (references workspace metrics and customer pain points rather than generic boilerplate), and **testability** (each `UserStory` includes concrete `acceptance_criteria`).

## 7. How are duplicates, invalid records, and PII handled?
- **PII Redaction** (`preprocessing/pii_redaction.py`): Emails, phone numbers, SSNs/card numbers, and IP addresses are redacted before storage and vector indexing (`[EMAIL_REDACTED]`, `[PHONE_REDACTED]`, etc.).
- **Customer-Aware Deduplication** (`preprocessing/duplicates.py`): Exact repeats from the *same* `customer_id` are flagged `is_duplicate=True`, while identical feedback from *different* customers is preserved.
- **Validation** (`preprocessing/validation.py`): Short (<5 chars), non-alphabetic, and URL-only spam records are filtered out with ingestion warnings.

## 8. Why is there both a fixed workflow and an agent?
- The analysis always needs the same four steps, so a fixed LangGraph workflow is faster, cheaper and easier to test.
- A PM's goal can need different steps each time, so `orchestration/agent_graph.py` lets the LLM choose one tool at a time and look at the result before choosing the next.
- Tools that change the workspace never run on the LLM's word. The run is saved as `awaiting_approval`, and only `POST /agent/runs/{run_id}/decision` can carry the action out. Feedback text that contains instructions therefore can't change anything.
- Agent actions reuse the normal API routes, so permissions and rules stay in one place. Decisions are written to the audit log.
