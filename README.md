# AttentionMail — Agentic AI Email Assistant

An intelligent email management assistant that combines
machine learning, generative AI and agentic decision-making
to prioritise emails, generate contextual replies and
recommend follow-up actions.

Developed as a group capstone project for the Applied Data
Science and Machine Learning programme at IITM Pravartak
and TalentSprint.

## Individual Contribution

Independently designed and implemented the end-to-end technical system, including spam classification, attention prioritisation, Qwen reply generation, Gemma evaluation, agentic decision-making, Gmail integration and Streamlit development. The project was presented in a group capstone setting.

## Key Features

- Spam classification using TF-IDF and machine learning.
- Attention prioritisation based on content, urgency and
  unread duration.
- Context-aware reply generation using Qwen2.5-3B-Instruct.
- Professional, Friendly and Concise reply styles.
- Gemma-based LLM-as-a-Judge evaluation.
- Agentic action planning and tool selection.
- Gmail draft integration in the original implementation.
- Calendar candidate detection.
- Dashboard-based deadline and follow-up reminders.
- Interactive Streamlit interface.
- Human-in-the-loop review before external actions.

## System Architecture

```mermaid
flowchart TD
    A[Email Input] --> B[Spam Classification]
    B --> C[Attention Analysis]
    C --> D[Priority and Action Detection]
    D --> E[Qwen Reply Generation]
    E --> F[Gemma LLM Evaluation]
    F --> G[Agentic Decision Engine]
    G --> H[Streamlit Dashboard]
    H --> I[Gmail Draft Review]
    H --> J[Calendar Candidates]
    H --> K[Follow-up Reminders]
```

## Technology Stack

Python, scikit-learn, TF-IDF, Hugging Face Transformers, PyTorch, Qwen2.5-3B-Instruct, Gemma, Gmail API and Streamlit.

## Run the Portfolio Demo

```bash
pip install -r requirements.txt
streamlit run app.py
```

**Live demo:** [attentionmail.streamlit.app](https://attentionmail.streamlit.app)

This standalone dashboard uses ten fictional emails with replies and Gemma scores saved from the original project run. Names, addresses and draft IDs are placeholders, and the newsletter text was rewritten for the demo. No live Gmail connection or model inference is required. The scores cover 18 replies to six emails and are illustrative, not a benchmark. Calendar links can open Google Calendar for manual review; the dashboard does not automatically send emails or create Gmail drafts. Reminders last for the current browser session only.

## Screenshots

### Dashboard
![Dashboard](dashboard.png)

### Reply generation and evaluation
![Reply generation](reply_generation.png)

### Agentic workflow
![Agentic workflow](agentic_workflow.png)

## Repository Scope

This public-facing demonstration contains the dashboard, decision engine and synthetic fixtures. The original experimental notebook, model weights, private email data and authentication configuration are excluded. Live model inference and Gmail integration are features of the original capstone, not this standalone demo.

## Acknowledgements

Developed and presented as part of Group 8's capstone project for the Applied Data Science and Machine Learning programme at IITM Pravartak and TalentSprint.

**Technical Design and Implementation:** Rashmi Ananda Selvam
