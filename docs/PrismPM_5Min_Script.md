# PrismPM — 5-Minute Presentation Script (14 Slides)

> **Target Pacing:** ~145–150 words/minute (~730 words total = **5:00 minutes**).  
> **Deck:** `docs/PrismPM_Minimal_Deck.pptx`

---

### Slide 1 — Title (0:00 – 0:20 | ~45 words)
"Hello everyone. Today I am presenting **PrismPM**, an AI-powered Product Manager Copilot. Its core goal is simple: **turn unstructured customer feedback and product telemetry into evidence-grounded product decisions**, built with FastAPI, Streamlit, LangGraph, ChromaDB, and an autonomous PM Agent with human approval checkpoints."

### Slide 2 — Agenda (0:20 – 0:35 | ~30 words)
"Over the next five minutes, I'll cover the problem Product Managers face, our objectives, the proposed solution, system architecture, implementation, a quick look at the live product, test results, and future work."

### Slide 3 — Problem Statement (0:35 – 1:05 | ~70 words)
"Product Managers receive hundreds of reviews, support tickets, and call notes every week. Reading them manually doesn't scale. Worse, four problems happen: first, loud-customer bias—one vocal user sending ten tickets can overshadow twenty quiet users. Second, feedback-versus-telemetry conflicts—users ask for features they rarely use. And third, generic AI tools often hallucinate evidence, leak personal data, or overwrite human decisions."

### Slide 4 — Objectives (1:05 – 1:30 | ~55 words)
"So we designed PrismPM around four objectives: **Understand** multi-format feedback while masking PII; **Decide** using configurable weights and unique-customer scoring; **Produce** PRDs, User Stories, and Roadmaps where every claim cites real feedback IDs; and **Control**, meaning strict workspace isolation and human approval before any data changes."

### Slide 5 — Proposed Solution (1:30 – 2:05 | ~80 words)
"Our solution is a **Copilot, not an Autopilot**. A key highlight on the `pm-agent` branch is our goal-driven **PM Agent**: when you ask it to *'Find the top problem and write a PRD for it'*, it chooses its own steps, checks citations, and **pauses for the PM to Approve or Decline** before writing to the database. It also uses SQL for exact counts, ChromaDB for semantic quotes, and includes an offline fallback if no API key is set."

### Slide 6 — Architecture Diagram (2:05 – 2:35 | ~65 words)
"Architecturally, PrismPM has four clean layers: a **Streamlit and Plotly** frontend; a **FastAPI** backend with PBKDF2 authentication, JWT tokens, and strict `workspace_id` isolation; a **LangGraph and ChromaDB** AI layer running sentiment, theme extraction, prioritization, and the PM Agent; and a **SQLAlchemy** database layer storing feedback, themes, priorities, PRDs, and a full audit log."

### Slide 7 — Implementation Summary (2:35 – 3:05 | ~70 words)
"In implementation, we support six file formats—CSV, Excel, PDF, Word, JSON, and TXT—and automatically redact emails, Indian `+91` and US phone numbers, IPs, names, and street addresses before storage. Our theme engine combines whole-word matching with TF-IDF KMeans clustering so non-B2B datasets don't get dumped into generic buckets, and our prioritization matrix supports bulk approval and score overrides."

### Slide 8 — Live Product Demo (3:05 – 3:35 | ~65 words)
"Here are three screens from the live app: on the left is the **Home Dashboard** showing workflow progress, KPIs, and weekly sentiment trends. In the center is the **Impact-versus-Effort Matrix** where PMs can inspect AI reasoning and approve features. On the right is the **AI Assistant**, answering natural-language questions with exact SQL statistics and clickable feedback citations."

### Slide 9 — Results (3:35 – 4:00 | ~60 words)
"On verification, **33 automated pytest cases pass** with zero failures—including **11 dedicated PM Agent safety tests** covering approval gates, step limits, prompt-injection defense, and audit logging. We achieve over **85% theme accuracy** on our labeled evaluation set, enforce **100% workspace isolation**, and preserve all PM approvals and PRDs when re-running analysis."

### Slide 10 — Challenges & Learnings (4:00 – 4:25 | ~55 words)
"We solved several real engineering challenges: preventing prompt injection inside customer reviews from hijacking the agent, handling raw newlines inside Gemini JSON responses using `strict=False` with retry logic, tuning PII regexes so product names like Slack or ratings aren't masked, and fixing Plotly binary serialization in Streamlit."

### Slide 11 — Future Work (4:25 – 4:40 | ~35 words)
"Looking ahead, we plan to add two-way Jira and Linear sync for approved user stories, live Zendesk and Intercom webhooks, role-based access control, and automated release-note generation when roadmap items ship."

### Slide 12 — Conclusion (4:40 – 4:52 | ~30 words)
"In summary, PrismPM turns scattered customer noise into **evidence-grounded, human-in-the-loop, and thoroughly tested** product intelligence."

### Slides 13 & 14 — Questions & Thank You (4:52 – 5:00 | ~20 words)
"Thank you for your time. I'd be happy to take your questions or walk through the live PM Agent demo."
