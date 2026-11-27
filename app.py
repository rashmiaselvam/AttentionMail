
import json
import html
import re
import os
from datetime import datetime, date, time, timedelta
from urllib.parse import urlencode
from pathlib import Path

import streamlit as st

# ============================================================
# CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="AttentionMail | Agentic AI",
    page_icon="📧",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE_DIR = Path(__file__).resolve().parent

st.info(
    "DEMO MODE | Synthetic emails, sample replies and "
    "simulated LLM evaluations. No live Gmail connection."
)


def load_json(filename, default):
    path = BASE_DIR / filename
    if not path.exists():
        return default
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (json.JSONDecodeError, OSError):
        return default

emails = load_json("attentionmail_emails.json", [])
pipeline = load_json(
    "attentionmail_pipeline_results_with_drafts.json", {}
)
gemma_data = load_json("attentionmail_gemma_evaluations.json", {})
plans = load_json("attentionmail_agent_action_plan.json", [])
executions = load_json(
    "attentionmail_agent_execution_results.json", []
)

if not isinstance(emails, list) or not emails:
    st.error("No email records were found in attentionmail_emails.json.")
    st.stop()

combined = pipeline.get("combined_attention", [])
reply_results = pipeline.get("reply_results", {})
gemma_results = gemma_data.get("results", {})

# ============================================================
# HELPERS — READ SAVED DATA ONLY
# ============================================================

def clean(value, fallback="Not available"):
    if value is None or value == "":
        return fallback
    if isinstance(value, (dict, list)):
        return json.dumps(value, indent=2, ensure_ascii=False)
    return str(value)

def norm_subject(value):
    return re.sub(r"\s+", " ", str(value or "").strip()).casefold()

def find_by_subject(records, subject):
    if not isinstance(records, list):
        return {}
    wanted = norm_subject(subject)
    for record in records:
        if isinstance(record, dict):
            candidate = record.get("subject", "")
            if norm_subject(candidate) == wanted:
                return record
    return {}

def get_agent(email):
    result = email.get("agent_decision", {})
    return result if isinstance(result, dict) else {}

def get_replies(email):
    # Prefer replies saved directly with the email record.
    saved = email.get("generated_replies", {})
    if not isinstance(saved, dict):
        saved = {}

    result = {}
    styles = ["Professional", "Friendly", "Concise"]

    # Use pipeline results as a fallback when a style is absent.
    matching_index = None
    subject = norm_subject(email.get("subject", ""))

    for idx, record in enumerate(combined):
        if norm_subject(record.get("subject", "")) == subject:
            matching_index = idx
            break

    pipeline_replies = {}
    if matching_index is not None and isinstance(reply_results, dict):
        pipeline_replies = reply_results.get(str(matching_index), {})
        if not isinstance(pipeline_replies, dict):
            pipeline_replies = {}

    for style in styles:
        direct = saved.get(style)
        fallback = pipeline_replies.get(style)
        value = direct if isinstance(direct, str) and direct.strip() else fallback
        if isinstance(value, str) and value.strip():
            result[style] = value.strip()

    # Older records may store one default reply separately.
    if "Professional" not in result:
        old_reply = email.get("generated_reply")
        if isinstance(old_reply, str) and old_reply.strip() and old_reply not in {
            "NO_REPLY_REQUIRED",
            "Skipped — Possible Spam",
            "Generation skipped — Analysis failed",
            "Generation failed",
        }:
            result["Professional"] = old_reply.strip()

    return result

def get_gemma(email):
    subject = email.get("subject", "")
    matching_index = None

    for idx, record in enumerate(combined):
        if norm_subject(record.get("subject", "")) == norm_subject(subject):
            matching_index = idx
            break

    if matching_index is None:
        return {}

    return gemma_results.get(str(matching_index), {})

def get_plan(email):
    return find_by_subject(plans, email.get("subject", ""))

def get_execution(email):
    return find_by_subject(executions, email.get("subject", ""))

def get_priority(email):
    summary = email.get("attention_summary", {})
    if isinstance(summary, dict) and summary.get("priority"):
        return str(summary["priority"]).upper()

    plan = get_plan(email)
    if plan.get("priority"):
        return str(plan["priority"]).upper()

    attention = find_by_subject(combined, email.get("subject", ""))
    return str(attention.get("content_priority", "UNKNOWN")).upper()

# ============================================================
# PERSISTENT DASHBOARD FOLLOW-UPS + USER-APPROVED CALENDAR LINKS
# ============================================================
REMINDER_FILE = BASE_DIR / "attentionmail_followup_reminders.json"

def load_reminders():
    data = load_json(REMINDER_FILE.name, [])
    if not isinstance(data, list):
        return []
    # Keep completed history, but show only the most recently saved active
    # reminder for each email. Existing older duplicates remain in the JSON
    # until the next save, when the file is normalized.
    active_by_email = {}
    completed = []
    for record in data:
        if not isinstance(record, dict):
            continue
        if record.get("completed", False):
            completed.append(record)
        else:
            key = record.get("email_key") or record.get("subject") or record.get("id")
            previous = active_by_email.get(key)
            if previous is None or (
                str(record.get("created_at", "")), str(record.get("id", ""))
            ) >= (
                str(previous.get("created_at", "")), str(previous.get("id", ""))
            ):
                active_by_email[key] = record
    return completed + list(active_by_email.values())

def save_reminders(records):
    # Atomic write to preserve reminders across Streamlit reruns/restarts.
    temp = REMINDER_FILE.with_suffix(".json.tmp")
    temp.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, REMINDER_FILE)

def reminder_key(email):
    return str(email.get("id") or norm_subject(email.get("subject")))

def calendar_url(subject, details, start_dt, end_dt):
    # Opens Google's event editor. User must click Save in Google Calendar.
    fmt = "%Y%m%dT%H%M%S"
    return "https://calendar.google.com/calendar/render?" + urlencode({
        "action": "TEMPLATE",
        "text": subject,
        "details": details,
        "dates": f"{start_dt.strftime(fmt)}/{end_dt.strftime(fmt)}",
        "ctz": "Asia/Kolkata",
    })

# ============================================================
# STYLING
# ============================================================

st.markdown("""
<style>
/* AttentionMail: academic demo workspace */
:root { --ink:#17233e; --muted:#68758c; --purple:#6c2bd9; }
.stApp { background:#f6f7fc; color:var(--ink); }
.block-container { max-width: 1800px; padding: 1.2rem 2.2rem 3rem; }
#MainMenu, footer { visibility:hidden; }
header[data-testid="stHeader"] { background:transparent; }
.app-header {
  background:linear-gradient(110deg,#5421ad 0%,#7029db 55%,#8235e8 100%);
  color:white; padding:22px 28px; border-radius:14px; margin-bottom:22px;
  box-shadow:0 8px 24px rgba(92,40,175,.12);
}
.app-title {font-size:29px;font-weight:750;letter-spacing:-.6px;line-height:1.3;}
.app-subtitle {font-size:13px;opacity:.94;margin-top:4px;}
section[data-testid="stSidebar"] {background:#111827;border-right:1px solid #263348;}
section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"],
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {color:#f3f6ff;}
section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] p {color:#aebbd0;}
section[data-testid="stSidebar"] input {background:#fff;color:#1e293b;border-radius:9px;}
section[data-testid="stSidebar"] [data-baseweb="select"] > div {background:#fff;color:#1e293b;border-radius:9px;}
section[data-testid="stSidebar"] [data-baseweb="select"] * {color:#1e293b;}
.sidebar-brand {font-size:20px;font-weight:750;color:white;margin-top:10px;}
.sidebar-subtitle {color:#b7c4d7;font-size:12px;margin:3px 0 25px;}
.sidebar-section {font-size:12px;letter-spacing:.09em;font-weight:750;color:#9caec9;margin:16px 0 9px;}
.sidebar-stat {padding:6px 0;color:#edf2ff;font-size:14px;}
.sidebar-stat b {float:right;color:#fff;}
.sidebar-divider {height:1px;background:#27344a;margin:21px 0;}
.sidebar-pipeline {font-size:12px;line-height:2;color:#d2dbee;}
/* Clean three-column content */
[data-testid="stHorizontalBlock"] {align-items:flex-start;}
[data-testid="stTabs"] [data-baseweb="tab-list"] {gap: .35rem; flex-wrap: wrap;}
[data-testid="stTabs"] [data-baseweb="tab"] {font-weight:600; padding:.6rem .85rem;}
[data-testid="stVerticalBlockBorderWrapper"] {border-radius:14px;}
[data-testid="stTextArea"] textarea {min-height:170px;}
[data-testid="stVerticalBlock"] h3 {color:#192441;letter-spacing:-.25px;}
[data-testid="stTextArea"] textarea {background:#fff;border:1px solid #dce1ee;border-radius:10px;color:#24314c;}
[data-testid="stExpander"] {background:#fff;border:1px solid #e0e5ef;border-radius:10px;}
[data-testid="stButton"] button {border-radius:9px;border:1px solid #dedfeb;background:#fff;color:#392966;}
[data-testid="stButton"] button:hover {border-color:#7845df;color:#5c2ebc;background:#f7f2ff;}
[data-testid="stRadio"] label {font-size:13px;}
[data-testid="stRadio"] [role="radiogroup"] {gap:2px;}
[data-testid="stRadio"] [role="radiogroup"] label {padding:5px 7px;border-radius:7px;}
[data-testid="stRadio"] [role="radiogroup"] label:hover {background:#eee9fb;}
[data-testid="stRadio"] [role="radiogroup"] p {font-size:12px;line-height:1.35;color:#26324b;}
[data-testid="stMetric"] {background:#fff;border:1px solid #e4e7f0;border-radius:12px;padding:10px 14px;}
[data-testid="stMetricValue"] {font-size:24px;}
[data-testid="stCaptionContainer"] p {color:#748098;}
hr {border-color:#e6e9f1;}

/* Compact layout refinements */
.block-container {max-width: 1700px; padding-top: .8rem;}
.app-header {padding: 15px 22px; margin-bottom: 12px; border-radius: 11px;}
.app-title {font-size: 25px;}
.app-subtitle {font-size: 12px;}
[data-testid="stVerticalBlock"] {gap: .65rem;}
[data-testid="stVerticalBlock"] h3 {font-size: 1.25rem; margin: 0 0 .25rem;}
[data-testid="stVerticalBlock"] h4 {font-size: 1.05rem; margin: .4rem 0;}
[data-testid="stRadio"] [role="radiogroup"] label {padding: 7px 8px; margin-bottom: 2px; border-bottom: 1px solid #e8ebf4;}
[data-testid="stRadio"] [role="radiogroup"] p {font-size: 13px; line-height: 1.3;}
[data-testid="stTabs"] [data-baseweb="tab-list"] {gap: .6rem;}
[data-testid="stTabs"] [data-baseweb="tab"] {padding: .5rem .7rem;}
.meta-row {display:grid;grid-template-columns:95px minmax(0,1fr);gap:12px;align-items:start;padding:7px 0;border-bottom:1px solid #e6eaf2;font-size:13px;line-height:1.4;}
.meta-label {color:#6c7890;font-weight:600;}
.meta-value {color:#1c2944;overflow-wrap:anywhere;}
[data-testid="stExpander"] {border-radius:9px;}
section[data-testid="stSidebar"] {width:265px !important;}
@media(max-width:1100px) {section[data-testid="stSidebar"] {width:240px !important;}}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="app-header">
  <div class="app-title">✉️ AttentionMail</div>
  <div class="app-subtitle">AI-powered attention-aware email assistant &nbsp;·&nbsp; Understand → Evaluate → Decide → Act</div>
</div>
""", unsafe_allow_html=True)

# ============================================================
# COUNTS FOR SIDEBAR
# ============================================================
total = len(emails)
spam_count = sum(str(e.get("spam_ham", "")).upper() == "SPAM" for e in emails)
draft_count = sum(bool(e.get("draft_id")) or e.get("draft_status") in {"CREATED", "VERIFIED"} for e in emails)
calendar_count = sum(bool(p.get("calendar_candidate")) for p in plans if isinstance(p, dict))
reminders = load_reminders()
followup_count = sum(not r.get("completed", False) for r in reminders)
review_count = sum(bool(p.get("action_required")) for p in plans if isinstance(p, dict))

# ============================================================
# SEARCH AND FILTERS
# ============================================================

with st.sidebar:
    st.markdown('<div class="sidebar-brand">📬 AttentionMail</div><div class="sidebar-subtitle">Smart email triage &amp; action assistant</div>', unsafe_allow_html=True)
    search = st.text_input("Search inbox", placeholder="Search emails...")
    filter_mode = st.selectbox("Priority filter", ["All", "HIGH", "MEDIUM", "LOW"])
    st.markdown('<div class="sidebar-divider"></div><div class="sidebar-section">MAIL OVERVIEW</div>', unsafe_allow_html=True)
    for icon, label, count in [
        ("📥", "Inbox", total), ("⚠️", "Review", review_count),
        ("✉️", "Recorded drafts", draft_count), ("📅", "Calendar candidates", calendar_count),
        ("⏰", "Follow-ups", followup_count),
    ]:
        st.markdown(f'<div class="sidebar-stat">{icon} {label}<b>{count}</b></div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-divider"></div><div class="sidebar-section">AI PIPELINE</div>', unsafe_allow_html=True)
    st.markdown('<div class="sidebar-pipeline">✓ Spam / Ham classification<br>✓ Attention analysis<br>✓ Reply suggestions<br>✓ Gemma evaluation<br>✓ Agentic decision support</div>', unsafe_allow_html=True)
    st.caption("Human review required before external actions.")

filtered = []
for idx, email in enumerate(emails):
    subject = str(email.get("subject", ""))
    sender = str(email.get("from", ""))
    message = str(email.get("message", ""))

    if search and search.casefold() not in (
        subject + " " + sender + " " + message
    ).casefold():
        continue

    if filter_mode != "All" and get_priority(email) != filter_mode:
        continue

    filtered.append((idx, email))

if not filtered:
    st.warning("No emails match your search or priority filter.")
    st.stop()

# Preserve selection across Streamlit reruns.
valid_indices = [idx for idx, _ in filtered]
if st.session_state.get("selected_email_index") not in valid_indices:
    st.session_state.selected_email_index = valid_indices[0]

inbox_col, details_col, ai_col = st.columns(
    [0.25, 0.35, 0.40], gap="large"
)

# ============================================================
# INBOX
# ============================================================

with inbox_col:
    st.subheader("📥 Inbox")
    st.caption(f"{len(filtered)} emails")
    email_choices = [idx for idx, _ in filtered]
    chosen_index = st.radio(
        "Select email",
        options=email_choices,
        index=email_choices.index(st.session_state.selected_email_index),
        format_func=lambda i: clean(emails[i].get("subject"), "(No subject)"),
        label_visibility="collapsed",
        key="inbox_radio",
    )
    if chosen_index != st.session_state.selected_email_index:
        st.session_state.selected_email_index = chosen_index
        st.session_state.pop("selected_reply_style", None)

# ============================================================
# SELECTED EMAIL
# ============================================================

selected_index = st.session_state.selected_email_index
selected_email = emails[selected_index]
subject = clean(selected_email.get("subject"), "(No subject)")
agent = get_agent(selected_email)
plan = get_plan(selected_email)
execution = get_execution(selected_email)
replies = get_replies(selected_email)
evaluation = get_gemma(selected_email)

with details_col:
    st.subheader("✉️ Email Details")
    st.markdown(f"**{html.escape(subject)}**")
    summary = selected_email.get("attention_summary", {})
    attention_level = summary.get("attention_level", "Not available") if isinstance(summary, dict) else "Not available"
    metadata = [
        ("From", selected_email.get("from")),
        ("To", selected_email.get("to")),
        ("Classification", selected_email.get("spam_ham")),
        ("Priority", get_priority(selected_email)),
        ("Attention", attention_level),
        ("Unread", f"{selected_email['unread_days']} days" if selected_email.get("unread_days") is not None else "Not available"),
    ]
    for label, value in metadata:
        st.markdown(
            f'<div class="meta-row"><span class="meta-label">{html.escape(label)}</span>'
            f'<span class="meta-value">{html.escape(clean(value))}</span></div>',
            unsafe_allow_html=True,
        )

    with st.expander("Original email content", expanded=False):
        st.text(clean(selected_email.get("message"), ""))

    with st.expander("Received time and email ID"):
        st.write("Received:", clean(selected_email.get("received_time")))
        st.write("Email ID:", clean(selected_email.get("id")))

# ============================================================
# AI INTELLIGENCE
# ============================================================

with ai_col:
    st.subheader("🧠 AI Workspace")
    overview_tab, reply_tab, eval_tab, agent_tab = st.tabs(["Attention", "Replies", "Gemma", "Agent Plan"])
    with overview_tab:
        st.markdown("#### Attention Analysis")
        analysis = selected_email.get("analysis")
        if not analysis:
            attention_record = find_by_subject(
                combined, selected_email.get("subject", "")
            )
            analysis = attention_record.get("analysis")

        # Display each analysis field on a separate, readable row.
        # Supports both dictionary results and Qwen's plain-text output.
        fields = {}
        if isinstance(analysis, dict):
            fields = {str(k).strip(): clean(v) for k, v in analysis.items()}
        elif isinstance(analysis, str) and analysis.strip():
            pattern = re.compile(
                r"(?i)(?<!\w)(Type|Priority|Action\s+Required|Deadline|Key\s+Request)\s*:\s*"
            )
            matches = list(pattern.finditer(analysis))
            for i, match in enumerate(matches):
                end = matches[i + 1].start() if i + 1 < len(matches) else len(analysis)
                fields[match.group(1).strip()] = analysis[match.end():end].strip(" \n\t;.")

        if fields:
            ordered_labels = ["Type", "Priority", "Action Required", "Deadline", "Key Request"]
            normalized = {re.sub(r"\s+", " ", k).casefold(): v for k, v in fields.items()}
            for label in ordered_labels:
                value = normalized.get(label.casefold())
                if value is not None:
                    st.markdown(f"**{label}:** {html.escape(str(value))}")
            for key, value in fields.items():
                if re.sub(r"\s+", " ", key).casefold() not in {x.casefold() for x in ordered_labels}:
                    st.markdown(f"**{html.escape(key)}:** {html.escape(str(value))}")
        elif analysis:
            st.text(str(analysis))
        else:
            st.info("No saved attention analysis.")


    with reply_tab:
        st.markdown("#### Suggested Replies")
        st.caption("Select a style to display its saved reply.")

        style_columns = st.columns(3)
        styles = ["Professional", "Friendly", "Concise"]

        for col, style in zip(style_columns, styles):
            with col:
                if st.button(
                    style,
                    key=f"style_{selected_index}_{style}",
                    use_container_width=True,
                ):
                    st.session_state.selected_reply_style = style

        chosen_style = st.session_state.get("selected_reply_style") or ("Professional" if "Professional" in replies else next(iter(replies), None))

        if chosen_style:
            st.markdown(f"#### {chosen_style} Reply")
            reply_text = replies.get(chosen_style)

            if reply_text:
                st.text_area(
                    "Reply",
                    value=reply_text,
                    height=190,
                    disabled=False,
                    key=f"editable_reply_{selected_index}_{chosen_style}",
                )
            else:
                st.warning(
                    f"No saved {chosen_style} reply is available for this email. "
                    "This app will not generate one."
                )

    with eval_tab:
        st.markdown("#### Gemma Evaluation")
        if evaluation:
            style_scores = evaluation.get(chosen_style, {}) if chosen_style else {}
            if isinstance(style_scores, dict) and style_scores:
                for metric, value in style_scores.items():
                    if metric not in {"reason", "evaluation_status"}:
                        st.write(f"**{metric.replace('_', ' ').title()}:** {value}/5")
                if style_scores.get("reason"):
                    st.caption(style_scores["reason"])
            else:
                st.caption(
                    "Select a reply style to view its saved evaluation, "
                    "if available."
                )
        else:
            st.caption("No matching saved Gemma evaluation was found.")


    with agent_tab:
        st.markdown("#### Agent Action Plan")
        if plan:
            st.write("**Recommended action:**",
                     clean(plan.get("recommended_action")))
            st.write("**Reason:**", clean(plan.get("reason")))
            st.write("**Recommended reply style:**",
                     clean(plan.get("recommended_reply_style")))
            st.write("**Gemma overall score:**",
                     clean(plan.get("gemma_overall_quality")))
            st.write("**Verified draft recorded:**",
                     clean(plan.get("verified_draft_exists")))
            if plan.get("calendar_candidate"):
                st.warning(
                    "Calendar candidate flagged for review. "
                    "Open Google Calendar below only if you approve the invitation."
                )
            st.caption("External actions require human confirmation.")
        else:
            st.caption("No matching saved agent plan was found for this email.")



st.divider()
st.subheader("⚡ Actions & Follow-ups")
reminder_tab, calendar_tab, execution_tab, draft_tab = st.tabs(["⏰ Reminders", "📅 Calendar", "🛠 Tool Results", "✉ Gmail Drafts"])
with reminder_tab:
    st.markdown("#### Follow-up Reminder")
    st.caption("Dashboard-only reminders. No email or external notification is sent.")
    email_key = reminder_key(selected_email)
    existing = [r for r in load_reminders() if r.get("email_key") == email_key and not r.get("completed")]
    if existing:
        for r in existing:
            st.info(f"Pending: {r.get('due_at', '')} — {r.get('note', '')}")
    with st.expander("✏️ Set or reschedule reminder", expanded=False):
        st.caption("Choose a confirmed deadline, then set a reminder 1 or 2 days before it. Relative deadlines in saved emails must be checked manually.")
        with st.form(f"followup_form_{selected_index}"):
            deadline_date = st.date_input("Confirmed email deadline", value=date.today() + timedelta(days=3), key=f"deadline_{selected_index}")
            reminder_offset = st.selectbox("Remind me", options=[2, 1, 0], format_func=lambda n: {2:"2 days before deadline",1:"1 day before deadline",0:"On the deadline"}[n], key=f"offset_{selected_index}")
            follow_time = st.time_input("Reminder time (IST)", value=time(9, 0), key=f"follow_time_{selected_index}")
            follow_note = st.text_input("Follow-up task", value=f"Review: {subject}", key=f"follow_note_{selected_index}")
            add_followup = st.form_submit_button("Save dashboard reminder")
        calculated_date = deadline_date - timedelta(days=int(reminder_offset))
        st.caption(f"Calculated reminder: {calculated_date.strftime('%d %b %Y')} at {follow_time.strftime('%I:%M %p')} IST")
        if add_followup:
            due = datetime.combine(calculated_date, follow_time)
            if due <= datetime.now():
                st.error("The reminder time has passed. Choose a later deadline or a shorter reminder offset.")
            else:
                records = load_reminders()
                # One active reminder per email: replace the previous pending
                # reminder even if the newly chosen date or time is different.
                previous = next((r for r in records if r.get("email_key") == email_key and not r.get("completed", False)), None)
                records = [r for r in records if r.get("email_key") != email_key or r.get("completed", False)]
                records.append({
                    "id": previous.get("id") if previous else f"{email_key}:{datetime.now().strftime('%Y%m%d%H%M%S%f')}",
                    "email_key": email_key, "subject": subject,
                    "deadline_date": deadline_date.isoformat(),
                    "reminder_days_before": int(reminder_offset),
                    "due_at": due.isoformat(timespec="minutes"),
                    "note": follow_note.strip() or f"Review: {subject}",
                    "completed": False,
                    "created_at": datetime.now().isoformat(timespec="seconds")
                })
                save_reminders(records)
                st.success("Active follow-up reminder updated." if previous else "Deadline-based follow-up saved in the dashboard.")
                st.rerun()


with calendar_tab:
    st.markdown("#### Calendar Invitation")
    if plan.get("calendar_candidate"):
        st.caption("Potential meeting detected. Check the date and time before approving.")
        with st.form(f"calendar_form_{selected_index}"):
            event_title = st.text_input("Event title", value=subject, key=f"event_title_{selected_index}")
            event_date = st.date_input("Meeting date", value=date.today() + timedelta(days=1), key=f"event_date_{selected_index}")
            event_time = st.time_input("Meeting start (IST)", value=time(11, 0), key=f"event_time_{selected_index}")
            duration = st.number_input("Duration (minutes)", min_value=15, max_value=480, value=60, step=15, key=f"duration_{selected_index}")
            meeting_link = st.text_input("Meeting link (optional)", key=f"meeting_link_{selected_index}")
            approve_calendar = st.form_submit_button("OK — prepare Google Calendar invite")
        if approve_calendar:
            start = datetime.combine(event_date, event_time)
            end = start + timedelta(minutes=int(duration))
            if start <= datetime.now():
                st.error("Choose a future meeting time; saved email dates may be outdated.")
            else:
                details = f"From AttentionMail email: {subject}\nSender: {selected_email.get('from', '')}\n"
                if meeting_link.strip():
                    details += f"Meeting link: {meeting_link.strip()}\n"
                st.session_state[f"calendar_url_{selected_index}"] = calendar_url(event_title, details, start, end)
        if st.session_state.get(f"calendar_url_{selected_index}"):
            st.link_button("Open Google Calendar to review and Save", st.session_state[f"calendar_url_{selected_index}"])
            st.caption("This opens a prefilled event. The user must still click Save in Google Calendar. No event is created by AttentionMail.")
    else:
        st.caption("This email was not flagged as a calendar candidate.")


with execution_tab:
    st.markdown("#### Tool Execution Results")
    if execution:
        st.json(execution)
    else:
        st.caption(
            "No matching execution record was found for this email."
        )


with draft_tab:
    st.markdown("#### Gmail Draft Status")
    draft_id = selected_email.get("draft_id")
    draft_status = selected_email.get("draft_status", "NOT_RECORDED")

    if draft_id:
        st.success(f"Saved draft recorded · Status: {draft_status}")
        st.code(str(draft_id))
    else:
        st.write("**Draft status:**", draft_status)


with reminder_tab:
    st.markdown("#### Follow-up Dashboard")
    all_reminders = load_reminders()
    if not all_reminders:
        st.info("No follow-up reminders yet. Select an email above to create one.")
    else:
        now = datetime.now()
        active = [r for r in all_reminders if not r.get("completed", False)]
        completed = [r for r in all_reminders if r.get("completed", False)]
        if not active:
            st.info("No active reminders.")
        for record in sorted(active, key=lambda r: r.get("due_at", "")):
            due_str = record.get("due_at", "")
            try:
                overdue = datetime.fromisoformat(due_str) < now
            except ValueError:
                overdue = False
            status = "🔴 Overdue" if overdue else "🟢 Pending"
            a, b = st.columns([0.82, 0.18], vertical_alignment="center")
            with a:
                st.markdown(f"**{status} · {html.escape(due_str)}** — {html.escape(str(record.get('subject', '')))}")
                if record.get("note"):
                    st.caption(str(record["note"]))
            with b:
                if st.button("Mark complete", key=f"complete_{record.get('id')}", use_container_width=True):
                    records = load_reminders()
                    for item in records:
                        if item.get("id") == record.get("id"):
                            item["completed"] = True
                            item["completed_at"] = datetime.now().isoformat(timespec="seconds")
                    save_reminders(records)
                    st.rerun()
        if completed:
            with st.expander(f"Completed history ({len(completed)})", expanded=False):
                for record in sorted(completed, key=lambda r: r.get("due_at", ""), reverse=True):
                    st.caption(f"✓ {record.get('due_at', '')} — {record.get('subject', '')}")
st.caption("AttentionMail · Group 8 · Human-in-the-loop email intelligence")
