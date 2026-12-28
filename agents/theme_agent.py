"""Theme Extraction Agent with word-boundary matching and dynamic clustering."""

import logging
import re
from typing import Dict, List, Tuple

from agents.llm_client import generate_json, has_llm_key

logger = logging.getLogger(__name__)

THEME_RULES: List[Tuple[str, str, List[str]]] = [
    (
        "Authentication & SSO",
        "Login failures, SSO/SAML/Okta redirect loops, 2FA delays, and session timeouts.",
        ["sso", "saml", "okta", "login", "sign in", "authentication", "two-factor", "2fa", "password", "locked out", "session"],
    ),
    (
        "Performance & Speed",
        "Slow dashboard loading, search latency, chart lag, and bulk import timeouts.",
        ["slow", "latency", "seconds", "timeout", "hangs", "freezes", "lag", "performance", "loading", "crash", "crashes"],
    ),
    (
        "Reporting & Export",
        "Missing PDF, CSV, Excel, and PowerPoint exports or large-file export failures.",
        ["export", "pdf", "csv", "excel", "powerpoint", "scheduled", "report", "reports", "50mb"],
    ),
    (
        "Integrations & Sync",
        "Requested integrations with Jira, Linear, GitHub, Slack, and webhook/API limits.",
        ["jira", "linear", "github", "slack", "integration", "sync", "webhook", "api", "zendesk"],
    ),
    (
        "Billing & Pricing",
        "Double charges, tax calculation errors, invoice downloads, and seat-upgrade billing issues.",
        ["billing", "invoice", "invoices", "tax", "credit card", "charged", "refund", "pricing", "subscription", "seats"],
    ),
    (
        "Security & Permissions",
        "Role-based access control (RBAC), workspace permissions, and audit logging.",
        ["rbac", "role-based", "permissions", "interns", "security", "audit", "read-only", "access control"],
    ),
    (
        "UI & Dark Mode",
        "Dark mode theme requests and minor UI/UX polish such as filter persistence or notifications.",
        ["dark mode", "theme", "offline", "notifications", "filters", "ui"],
    ),
    (
        "Positive Experience & Support",
        "Praise for customer support responsiveness, intuitive UI, onboarding, and PM workflows.",
        ["amazing", "best", "love", "intuitive", "onboarding", "solved", "saved", "great", "helpful"],
    ),
]

_COMPILED_RULES = [
    (name, desc, [re.compile(r"\b" + re.escape(kw) + r"\b", re.IGNORECASE) for kw in keywords])
    for name, desc, keywords in THEME_RULES
]


def classify_theme(text: str) -> Tuple[str, str]:
    """Match a feedback text to the strongest theme rule using whole-word/phrase boundaries."""
    content = text or ""
    best_name = "General Product Feedback"
    best_desc = "Miscellaneous product suggestions and usability feedback."
    best_hits = 0

    for name, desc, patterns in _COMPILED_RULES:
        hits = sum(1 for pat in patterns if pat.search(content))
        if hits > best_hits:
            best_hits = hits
            best_name = name
            best_desc = desc

    return best_name, best_desc


def _discover_themes_for_unclassified(items: List[Dict]) -> Dict[str, Tuple[str, str]]:
    """
    Cluster reviews that did not match a fixed B2B rule using TF-IDF + KMeans
    (and optionally name clusters with the LLM when an API key is configured).
    Returns mapping of feedback_id -> (theme_name, description).
    """
    if len(items) < 4:
        return {}

    texts = [it.get("feedback_text", "") for it in items]
    try:
        from sklearn.cluster import KMeans
        from sklearn.feature_extraction.text import TfidfVectorizer

        n_clusters = min(5, max(2, len(items) // 4))
        vec = TfidfVectorizer(stop_words="english", max_features=300, ngram_range=(1, 2))
        matrix = vec.fit_transform(texts)
        if matrix.shape[1] == 0:
            return {}

        km = KMeans(n_clusters=n_clusters, n_init=5, random_state=42)
        labels = km.fit_predict(matrix)
        terms = vec.get_feature_names_out()
        order_centroids = km.cluster_centers_.argsort()[:, ::-1]

        cluster_info: Dict[int, Tuple[str, str]] = {}
        for cid in range(n_clusters):
            top_words = [terms[ind] for ind in order_centroids[cid, :3] if ind < len(terms)]
            clean_title = " & ".join(w.title() for w in top_words[:2]) or f"Customer Topic {cid + 1}"
            desc = f"Recurring customer feedback around {', '.join(top_words)}."
            cluster_info[cid] = (clean_title, desc)

        if has_llm_key():
            samples_prompt = "\n".join(
                f"Cluster {cid} (keywords: {cluster_info[cid][0]}): "
                + " | ".join(texts[i][:90] for i, lbl in enumerate(labels) if lbl == cid)[:220]
                for cid in range(n_clusters)
            )
            llm_names = generate_json(
                "Name each cluster concisely (2-4 words) based on its reviews. "
                "Return JSON: {\"clusters\": {\"0\": {\"name\": \"...\", \"description\": \"...\"}}}.\n"
                + samples_prompt
            )
            if llm_names and isinstance(llm_names.get("clusters"), dict):
                for k, v in llm_names["clusters"].items():
                    if k.isdigit() and int(k) in cluster_info and isinstance(v, dict) and v.get("name"):
                        cluster_info[int(k)] = (str(v["name"])[:80], str(v.get("description") or cluster_info[int(k)][1]))

        return {
            items[i]["feedback_id"]: cluster_info[int(labels[i])]
            for i in range(len(items))
        }
    except Exception as exc:
        logger.warning("Dynamic theme clustering failed, keeping General theme: %s", exc)
        return {}


def extract_themes(feedback_items: List[Dict]) -> List[Dict]:
    """
    Group feedback items into recurring themes while preserving supporting feedback_ids
    and distinguishing total mentions from unique customers.
    """
    non_dups = [it for it in feedback_items if not it.get("is_duplicate")]
    initial_assignments: Dict[str, Tuple[str, str]] = {}
    unclassified: List[Dict] = []

    for item in non_dups:
        t_name, desc = classify_theme(item.get("feedback_text", ""))
        initial_assignments[item["feedback_id"]] = (t_name, desc)
        if t_name == "General Product Feedback":
            unclassified.append(item)

    if len(unclassified) >= 4 and (len(unclassified) / max(1, len(non_dups))) >= 0.25:
        discovered = _discover_themes_for_unclassified(unclassified)
        initial_assignments.update(discovered)

    grouped: Dict[str, Dict] = {}
    for item in non_dups:
        theme_name, desc = initial_assignments[item["feedback_id"]]
        bucket = grouped.setdefault(
            theme_name,
            {
                "theme_name": theme_name,
                "description": desc,
                "items": [],
                "customers": set(),
                "neg_count": 0,
                "pos_count": 0,
                "supporting_feedback_ids": [],
            },
        )
        bucket["items"].append(item)
        if item.get("customer_id"):
            bucket["customers"].add(item["customer_id"])
        else:
            bucket["customers"].add(f"anon:{item['feedback_id']}")
        if item.get("sentiment") == "negative":
            bucket["neg_count"] += 1
        elif item.get("sentiment") == "positive":
            bucket["pos_count"] += 1
        bucket["supporting_feedback_ids"].append(item["feedback_id"])

    results: List[Dict] = []
    for name, data in grouped.items():
        total = len(data["items"])
        unique_cust = len(data["customers"])
        neg_ratio = round(data["neg_count"] / total, 3) if total else 0.0
        pos_ratio = round(data["pos_count"] / total, 3) if total else 0.0
        sample_quotes = [it["feedback_text"][:110] for it in data["items"][:2]]
        pain_summary = (
            f"{total} mentions from {unique_cust} unique customers ({int(neg_ratio * 100)}% negative). Sample: "
            + " | ".join(sample_quotes)
        )
        results.append(
            {
                "theme_name": name,
                "description": data["description"],
                "pain_point_summary": pain_summary,
                "mention_count": total,
                "unique_customer_count": unique_cust,
                "negative_ratio": neg_ratio,
                "positive_ratio": pos_ratio,
                "supporting_feedback_ids": data["supporting_feedback_ids"],
            }
        )

    results.sort(key=lambda x: (x["unique_customer_count"], x["mention_count"]), reverse=True)
    return results
