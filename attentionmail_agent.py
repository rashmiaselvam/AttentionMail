
import json
from pathlib import Path

PRIORITY_RANK = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}
REPLY_STYLES = ["Professional", "Friendly", "Concise"]


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def choose_reply_style(email_id, evaluations):
    """Select the highest-scoring available reply style."""
    email_scores = evaluations.get(str(email_id), {})

    candidates = []
    for style in REPLY_STYLES:
        result = email_scores.get(style, {})
        score = result.get("overall_quality")

        if isinstance(score, (int, float)):
            candidates.append((score, style))

    if not candidates:
        return None, None

    # Stable tie-break: Professional, then Friendly, then Concise.
    style_order = {s: i for i, s in enumerate(REPLY_STYLES)}
    score, style = max(
        candidates,
        key=lambda item: (item[0], -style_order[item[1]])
    )
    return style, score


def detect_calendar_candidate(email):
    """Flag possible calendar relevance; do not create events."""
    text = (
        str(email.get("subject", "")) + " " +
        str(email.get("analysis", ""))
    ).lower()

    signals = [
        "meeting", "calendar", "appointment", "presentation",
        "demo", "scheduled", "event", "at 11:00", "tomorrow"
    ]
    return any(signal in text for signal in signals)


def build_action_plan(pipeline, gemma):
    combined = pipeline.get("combined_attention", [])
    replies = pipeline.get("reply_results", {})
    evaluations = gemma.get("results", {})

    draft_data = pipeline.get("gmail_draft_results", {})
    verification = draft_data.get("verification_results", [])

    # Map original email index to verified draft metadata.
    drafts_by_index = {
        str(item.get("index")): item
        for item in verification
        if isinstance(item, dict)
    }

    plans = []

    for email_id, email in enumerate(combined):
        if not isinstance(email, dict):
            continue

        email_key = str(email_id)
        priority = str(email.get("content_priority", "LOW")).upper()
        action_required = (
            str(email.get("action_required", "NO")).upper() == "YES"
        )

        reply_options = replies.get(email_key, {})
        available_styles = [
            style for style in REPLY_STYLES
            if isinstance(reply_options, dict)
            and isinstance(reply_options.get(style), str)
            and reply_options[style].strip()
        ]

        best_style, best_score = choose_reply_style(
            email_key, evaluations
        )

        if best_style not in available_styles:
            best_style, best_score = None, None

        draft_info = drafts_by_index.get(email_key, {})
        draft_verified = (
            str(draft_info.get("status", "")).upper() == "VERIFIED"
            and bool(draft_info.get("draft_id"))
        )

        if not action_required:
            action = "MONITOR"
            reason = "No response action was identified by the existing analysis."
        elif draft_verified:
            action = "REVIEW_EXISTING_DRAFT"
            reason = "An existing Gmail draft is verified; review it before sending."
        elif available_styles:
            action = "REVIEW_REPLY_OPTIONS"
            reason = "Reply options exist; review the preferred draft before creating or sending."
        else:
            action = "REVIEW_EMAIL"
            reason = "Action is required, but no saved reply option is available."

        unread_days = email.get("unread_days", 0)
        try:
            unread_days = float(unread_days or 0)
        except (TypeError, ValueError):
            unread_days = 0.0

        calendar_candidate = detect_calendar_candidate(email)

        plans.append({
            "email_index": email_id,
            "subject": email.get("subject", "(No subject)"),
            "priority": priority,
            "priority_rank": PRIORITY_RANK.get(priority, 0),
            "action_required": action_required,
            "unread_days": round(unread_days, 2),
            "recommended_action": action,
            "reason": reason,
            "available_reply_styles": available_styles,
            "recommended_reply_style": best_style,
            "gemma_overall_quality": best_score,
            "verified_draft_exists": draft_verified,
            "draft_id": draft_info.get("draft_id") if draft_verified else None,
            "calendar_candidate": calendar_candidate,
            "calendar_note": (
                "Possible calendar relevance; inspect the email and confirm details."
                if calendar_candidate else None
            ),
            "requires_user_confirmation": True,
        })

    # Highest priority first, then emails requiring action, then older unread.
    plans.sort(
        key=lambda p: (
            p["priority_rank"],
            p["action_required"],
            p["unread_days"]
        ),
        reverse=True
    )

    return plans


def run_agent(project_dir):
    project_dir = Path(project_dir)

    pipeline = load_json(
        project_dir / "attentionmail_pipeline_results_with_drafts.json"
    )
    gemma = load_json(
        project_dir / "attentionmail_gemma_evaluations.json"
    )

    plans = build_action_plan(pipeline, gemma)

    output_path = project_dir / "attentionmail_agent_action_plan.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(plans, f, indent=2, ensure_ascii=False)

    return plans, output_path
