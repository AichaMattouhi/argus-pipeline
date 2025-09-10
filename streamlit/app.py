import os
import io
import re
import sys
import textwrap
import requests
import streamlit as st
import pandas as pd
import numpy as np
import mysql.connector
import fitz  # PyMuPDF
from docx import Document
import mistune  # pip install mistune
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# =============================
# Config & setup
# =============================
st.set_page_config(
    page_title="Argus Prices",
    #page_icon="📈",
    layout="wide",
    menu_items={
        "Get Help": "mailto:ops@example.com",
        "Report a bug": "mailto:ops@example.com",
    },
)

# ---- tiny CSS theme (keeps Streamlit’s look, adds polish)
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

:root {
  --bg-primary: #0a0e27;
  --bg-secondary: #1a1f3a;
  --bg-tertiary: #252a47;
  --bg-card: rgba(255, 255, 255, 0.05);
  --bg-card-hover: rgba(255, 255, 255, 0.08);
  --text-primary: #ffffff;
  --text-secondary: #a0a8b8;
  --text-muted: #6b7280;
  --accent-primary: #6366f1;
  --accent-secondary: #8b5cf6;
  --accent-success: #10b981;
  --accent-warning: #f59e0b;
  --accent-error: #ef4444;
  --border-subtle: rgba(255, 255, 255, 0.1);
  --border-strong: rgba(255, 255, 255, 0.2);
  --shadow-sm: 0 1px 2px 0 rgba(0, 0, 0, 0.05);
  --shadow-md: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
  --shadow-lg: 0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05);
  --shadow-glow: 0 0 20px rgba(99, 102, 241, 0.3);
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 16px;
  --radius-xl: 24px;
}

/* Global background and base styles */
.stApp {
  background: linear-gradient(135deg, var(--bg-primary) 0%, var(--bg-secondary) 100%);
  color: var(--text-primary);
  min-height: 100vh;
}

.main .block-container {
  max-width: 1400px; 
  padding-top: 2rem;
  padding-bottom: 2rem;
}

/* Typography with modern font stack */
html, body, [class*="css"] {
  font-family: 'Inter', system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Arial, sans-serif;
  font-feature-settings: 'liga' 1, 'kern' 1;
}

h1, h2, h3, h4, h5, h6 {
  background: linear-gradient(135deg, var(--text-primary) 0%, var(--accent-primary) 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  font-weight: 600;
  letter-spacing: -0.025em;
}

h1 {
  font-size: 2.5rem;
  font-weight: 700;
  margin: 0 0 0.5rem 0;
  text-shadow: 0 0 30px rgba(99, 102, 241, 0.3);
}

h2 {
  font-size: 1.5rem;
  margin: 1.5rem 0 0.75rem 0;
}

h3 {
  font-size: 1.25rem;
  margin: 1rem 0 0.5rem 0;
}

p, li, div {
  color: var(--text-secondary);
  line-height: 1.6;
}

/* Enhanced cards with glassmorphism */
.card {
  background: var(--bg-card);
  backdrop-filter: blur(20px);
  border: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg);
  padding: 24px;
  box-shadow: var(--shadow-lg);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  overflow: hidden;
}

.card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent, var(--accent-primary), transparent);
  opacity: 0.5;
}

.card:hover {
  background: var(--bg-card-hover);
  border-color: var(--border-strong);
  transform: translateY(-2px);
  box-shadow: var(--shadow-lg), var(--shadow-glow);
}

.card + .card {
  margin-top: 16px;
}

/* Gradient containers */
.gradient-card {
  background: linear-gradient(135deg, var(--accent-primary) 0%, var(--accent-secondary) 100%);
  border-radius: var(--radius-lg);
  padding: 24px;
  color: white;
  box-shadow: var(--shadow-lg);
  position: relative;
  overflow: hidden;
}

.gradient-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: linear-gradient(45deg, rgba(255,255,255,0.1) 0%, transparent 50%);
  pointer-events: none;
}

/* Sticky action bar with enhanced glassmorphism */
.sticky-actions {
  position: sticky;
  bottom: 0;
  background: rgba(10, 14, 39, 0.8);
  backdrop-filter: blur(20px);
  padding: 20px 0;
  border-top: 1px solid var(--border-subtle);
  border-radius: var(--radius-lg) var(--radius-lg) 0 0;
  margin: 0 -16px -16px -16px;
  box-shadow: 0 -10px 25px rgba(0, 0, 0, 0.1);
}

/* Modern buttons with hover effects */
div.stButton > button, 
.stDownloadButton button, 
.stForm button {
  border-radius: var(--radius-md) !important;
  padding: 0.75rem 1.5rem !important;
  border: 1px solid var(--border-subtle) !important;
  background: var(--bg-card) !important;
  color: var(--text-primary) !important;
  font-weight: 500 !important;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
  backdrop-filter: blur(10px) !important;
  position: relative !important;
  overflow: hidden !important;
}

div.stButton > button::before,
.stDownloadButton button::before,
.stForm button::before {
  content: '';
  position: absolute;
  top: 0;
  left: -100%;
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, transparent, rgba(255,255,255,0.1), transparent);
  transition: left 0.5s;
}

div.stButton > button:hover,
.stDownloadButton button:hover,
.stForm button:hover {
  background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary)) !important;
  border-color: var(--accent-primary) !important;
  transform: translateY(-2px) !important;
  box-shadow: var(--shadow-glow) !important;
}

div.stButton > button:hover::before,
.stDownloadButton button:hover::before,
.stForm button:hover::before {
  left: 100%;
}

div.stButton > button:active,
.stDownloadButton button:active,
.stForm button:active {
  transform: translateY(0px) !important;
}

/* CHAMPS DE SAISIE CORIGÉS - TEXTE FONCÉ SUR FOND BLANC */
.stTextInput > div > div > input,
.stTextArea textarea {
  background: rgba(255, 255, 255, 0.95) !important;
  color: #1a202c !important;
  border: 1px solid var(--border-subtle) !important;
  border-radius: var(--radius-md) !important;
  backdrop-filter: blur(10px) !important;
  transition: all 0.3s ease !important;
}

.stTextInput > div > div > input:focus,
.stTextArea textarea:focus {
  background: rgba(255, 255, 255, 1) !important;
  color: #1a202c !important;
  border-color: var(--accent-primary) !important;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1) !important;
  outline: none !important;
}

/* Selectbox avec texte foncé */
.stSelectbox div[data-baseweb="select"] > div,
.stSelectbox div[data-baseweb="select"] > div > div,
.stSelectbox div[data-baseweb="select"] span,
.stSelectbox div[data-baseweb="select"] div[role="button"] {
  background: rgba(255, 255, 255, 0.95) !important;
  color: #1a202c !important;
}

.stSelectbox div[data-baseweb="select"] > div:focus {
  background: rgba(255, 255, 255, 1) !important;
  color: #1a202c !important;
  border-color: var(--accent-primary) !important;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1) !important;
}

/* Menu déroulant des selectbox */
.stSelectbox div[data-baseweb="select"] div[role="listbox"],
.stSelectbox div[data-baseweb="select"] ul {
  background: rgba(255, 255, 255, 0.98) !important;
  border: 1px solid var(--border-subtle) !important;
  border-radius: var(--radius-md) !important;
  backdrop-filter: blur(20px) !important;
}

.stSelectbox div[data-baseweb="select"] li,
.stSelectbox div[data-baseweb="select"] div[role="option"] {
  background: transparent !important;
  color: #1a202c !important;
}

.stSelectbox div[data-baseweb="select"] li:hover,
.stSelectbox div[data-baseweb="select"] div[role="option"]:hover {
  background: rgba(99, 102, 241, 0.1) !important;
  color: #1a202c !important;
}

/* Date input avec texte foncé */
.stDateInput input {
  background: rgba(255, 255, 255, 0.95) !important;
  color: #1a202c !important;
  border: 1px solid var(--border-subtle) !important;
  border-radius: var(--radius-md) !important;
}

.stDateInput input:focus {
  background: rgba(255, 255, 255, 1) !important;
  color: #1a202c !important;
  border-color: var(--accent-primary) !important;
  box-shadow: 0 0 0 3px rgba(99, 102, 241, 0.1) !important;
}

.stDateInput input::-webkit-calendar-picker-indicator {
  filter: none;
}

/* Placeholder text lisible */
.stTextInput input::placeholder,
.stTextArea textarea::placeholder {
  color: #718096 !important;
  opacity: 0.8 !important;
}

/* Corrections pour les labels des champs */
.stTextInput label,
.stTextArea label,
.stSelectbox label,
.stDateInput label {
  color: var(--text-primary) !important;
  font-weight: 500 !important;
}

/* File uploader */
[data-testid="stFileUploader"] label { color: var(--text-primary) !important; }
[data-testid="stFileUploader"] section small { color: var(--text-muted) !important; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] {
  gap: 8px;
  border-bottom: 1px solid var(--border-subtle);
  background: transparent;
  padding: 0 0 8px 0;
}
.stTabs [data-baseweb="tab"] {
  background: var(--bg-card);
  backdrop-filter: blur(10px);
  border: 1px solid var(--border-subtle);
  border-bottom: none;
  border-top-left-radius: var(--radius-md);
  border-top-right-radius: var(--radius-md);
  padding: 12px 20px;
  color: var(--text-secondary);
  transition: all 0.3s ease;
  position: relative;
}
.stTabs [data-baseweb="tab"]:hover { background: var(--bg-card-hover); color: var(--text-primary); }
.stTabs [aria-selected="true"] {
  background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary));
  color: white; border-color: var(--accent-primary);
  box-shadow: var(--shadow-glow); transform: translateY(-2px);
}

/* Metrics */
[data-testid="metric-container"] {
  padding: 20px; border: 1px solid var(--border-subtle); border-radius: var(--radius-lg);
  background: var(--bg-card); backdrop-filter: blur(20px); transition: all 0.3s ease; position: relative; overflow: hidden;
}
[data-testid="metric-container"]::before {
  content: ''; position: absolute; top: 0; left: 0; right: 0; height: 2px;
  background: linear-gradient(90deg, var(--accent-primary), var(--accent-secondary));
}
[data-testid="stMetricValue"] { color: var(--text-primary) !important; font-weight: 600 !important; font-size: 1.5rem !important; }
[data-testid="stMetricLabel"] { color: var(--text-secondary) !important; font-weight: 500 !important; text-transform: uppercase; letter-spacing: 0.5px; font-size: 0.75rem !important; }

/* Dataframe */
.stDataFrame div[role="grid"] {
  border: 1px solid var(--border-subtle); border-radius: var(--radius-lg);
  background: var(--bg-card); backdrop-filter: blur(20px); overflow: hidden; box-shadow: var(--shadow-md);
}
.stDataFrame th {
  background: linear-gradient(135deg, var(--accent-primary), var(--accent-secondary)) !important;
  color: white !important; font-weight: 600 !important;
}

/* Code blocks */
.stCode {
  background: rgba(0, 0, 0, 0.3) !important; border: 1px solid var(--border-subtle) !important;
  border-radius: var(--radius-md) !important; backdrop-filter: blur(10px) !important;
}
</style>
""", unsafe_allow_html=True)

# =============================
# Secrets / ENV
# =============================
DB_CONFIG = {
    "host": os.getenv("DB_HOST", "db"),
    "port": int(os.getenv("DB_PORT", "3306")),
    "user": os.getenv("DB_USER", "argus"),
    "password": os.getenv("DB_PASSWORD", "arguspw"),
    "database": os.getenv("DB_NAME", "argus"),
}

N8N_WEBHOOK_URL = os.getenv("N8N_WEBHOOK_URL", "http://n8n:5678/webhook/email-summary")


TOGETHER_API_KEY = os.getenv("TOGETHER_API_KEY", "a1d78b0d774383401ed12f498554f4b7ed85c3d97d651e1cc86b66709abe02ec")
TOGETHER_MODEL = os.getenv("TOGETHER_MODEL", "meta-llama/Meta-Llama-3.1-8B-Instruct-Turbo")
TOGETHER_CHAT_URL = "https://api.together.xyz/v1/chat/completions"

# =============================
# Helpers (email formatting)
# =============================
def wrap_email_html(inner_html: str, title: str = "Article Summary") -> str:
    return f"""
<div style="font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,Arial,sans-serif;line-height:1.55;font-size:16px;color:#222;">
  <h2 style="margin:0 0 12px;">{title}</h2>
  {inner_html}
  <hr style="border:none;border-top:1px solid #eee;margin:16px 0;">
  <p style="margin:0;font-size:13px;color:#666;">
    Sources are linked inline. This email was generated automatically.
  </p>
</div>
""".strip()

def markdown_to_html(md_text: str) -> str:
    return mistune.html(md_text or "")

# =============================
# Data access
# =============================
@st.cache_data(ttl=90, show_spinner=False)
def load_data(limit=1000) -> pd.DataFrame:
    conn = mysql.connector.connect(**DB_CONFIG)
    try:
        q = f"""
        SELECT
          commodity,
          price,
          quote_date,
          location,
          incoterm,
          unit,
          currency,
          source_file_id
        FROM prices
        ORDER BY quote_date DESC, commodity ASC
        LIMIT {int(limit)};
        """
        df = pd.read_sql(q, con=conn)
        if "quote_date" in df.columns:
            df["quote_date"] = pd.to_datetime(df["quote_date"], errors="coerce")
        return df
    finally:
        conn.close()

# =============================
# File readers
# =============================
def read_txt(file_bytes: bytes) -> str:
    return file_bytes.decode("utf-8", errors="ignore")

def read_pdf(file_bytes: bytes) -> str:
    text_parts = []
    with fitz.open(stream=file_bytes, filetype="pdf") as doc:
        for page in doc:
            text_parts.append(page.get_text("text"))
    return "\n".join(text_parts)

def read_docx(file_bytes: bytes) -> str:
    buf = io.BytesIO(file_bytes)
    doc = Document(buf)
    return "\n".join(p.text for p in doc.paragraphs)

def extract_text_from_upload(uploaded_file) -> str:
    suffix = (uploaded_file.name or "").lower()
    data = uploaded_file.read()
    if suffix.endswith(".pdf"):
        return read_pdf(data)
    if suffix.endswith(".docx"):
        return read_docx(data)
    return read_txt(data)

# =============================
# LLM calls
# =============================
def together_chat(messages, model=TOGETHER_MODEL, temperature=0.2, max_tokens=800):
    if not TOGETHER_API_KEY:
        raise RuntimeError("TOGETHER_API_KEY is not set.")
    headers = {
        "Authorization": f"Bearer {TOGETHER_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
        "temperature": float(temperature),
        "max_tokens": int(max_tokens),
        "stream": False,
    }
    resp = requests.post(TOGETHER_CHAT_URL, headers=headers, json=payload, timeout=120)
    resp.raise_for_status()
    data = resp.json()
    return (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    ) or ""

def together_summarize_text(text: str, extra_notes: str = "") -> str:
    if not text.strip():
        return "No text extracted from the file."

    MAX_CHARS = 12000
    chunks = [text[i:i+MAX_CHARS] for i in range(0, len(text), MAX_CHARS)]

    system_msg = (
        "You are an analyst. Summarize the article accurately and concisely.\n"
        "- synthesize updates regarding each market\n"
        "- Provide 6–10 bullet points max.\n"
        "- Include key numbers, dates, and named entities when present.\n"
        "- If the text includes market prices, mention notable moves.\n"
        "- Deduplicate repeated points."
    )

    partial_summaries = []
    for idx, ch in enumerate(chunks, 1):
        user_prompt = (
            f"{system_msg}\n\n"
            f"CONTEXT (part {idx}/{len(chunks)}):\n"
            f"{ch}\n\n"
            f"Extra notes (optional): {extra_notes or '(none)'}\n\n"
            "Return only bullet points."
        )
        partial = together_chat(
            messages=[
                {"role": "system", "content": "You are a helpful, concise financial/markets analyst."},
                {"role": "user", "content": user_prompt},
            ],
            max_tokens=900
        )
        partial_summaries.append(partial.strip())

    if len(partial_summaries) == 1:
        return partial_summaries[0] or "No summary returned."

    synthesis_prompt = (
        f"{system_msg}\n\n"
        "Combine the following bullet summaries into a single concise list (max 8 bullets). "
        "Do not repeat points. Prefer specificity and named entities when available.\n\n"
        + "\n\n---\n\n".join(partial_summaries)
    )
    final_summary = together_chat(
        messages=[
            {"role": "system", "content": "You are a helpful, concise financial/markets analyst."},
            {"role": "user", "content": synthesis_prompt},
        ],
        max_tokens=700
    )
    return final_summary or "No summary returned."

# =============================
# n8n sender (HTML + Text)
# =============================
def send_summary_to_n8n(to_email=None, subject="", text_body="", html_body="", email_to=None):
    """
    Sends both text and HTML so you can:
      - Use Gmail node (Email Type=HTML, Message={{$json.html}})
      - OR use Send Email node (Email Format=Both, Text={{$json.text}}, HTML={{$json.html}})
    Accepts either 'to_email' (preferred) or 'email_to' (backward compatible).
    """
    to_email = to_email or email_to or ""
    payload = {
        "to": to_email,
        "subject": subject,
        "body": text_body,   # legacy field
        "text": text_body,   # plain-text part
        "html": html_body    # HTML part
    }
    resp = requests.post(N8N_WEBHOOK_URL, json=payload, timeout=20)
    return resp.status_code, resp.text

# RAG (TF-IDF, no Torch/FAISS)

CHUNK_SIZE = 1200          # ~ caractères par chunk
CHUNK_OVERLAP = 200        # overlap léger pour le contexte
TOP_K = 5                  # nb de passages récupérés par défaut

def _clean_text(s: str) -> str:
    s = re.sub(r'\s+', ' ', s or '').strip()
    return s

def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP):
    text = _clean_text(text)
    if not text:
        return []
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        chunks.append(text[start:end])
        start = end - overlap
        if start < 0:
            start = 0
        if end == len(text):
            break
    return chunks

def build_tfidf(corpus_chunks: list[str]):
    vectorizer = TfidfVectorizer(
        strip_accents="unicode",
        lowercase=True,
        max_features=150000,
        ngram_range=(1,2),
        analyzer="word"
    )
    X = vectorizer.fit_transform(corpus_chunks)
    return vectorizer, X

def rag_retrieve(question: str, vectorizer, X, corpus_chunks: list[str], top_k: int = TOP_K):
    q_vec = vectorizer.transform([question])
    sims = cosine_similarity(q_vec, X)[0]
    idx = np.argsort(-sims)[:top_k]
    contexts = [corpus_chunks[i] for i in idx]
    scores = [float(sims[i]) for i in idx]
    return list(zip(contexts, scores))

def llm_answer_with_context(question: str, contexts: list[str]) -> str:
    ctx = "\n\n---\n\n".join([f"[Passage {i+1}]\n{c}" for i,c in enumerate(contexts)])
    user_prompt = (
        "You are a precise markets analyst. Answer the question ONLY using the passages below. "
        "If not enough evidence, say you don't have enough information. "
        "Cite passage numbers like [1], [2]. Be concise and specific.\n\n"
        f"PASSAGES:\n{ctx}\n\nQUESTION: {question}\n\nAnswer:"
    )
    return together_chat(
        messages=[
            {"role": "system", "content": "You are a helpful, concise financial/commodities analyst."},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.1,
        max_tokens=600
    )

# =============================
# Sidebar filters / app state
# =============================
if "summary" not in st.session_state:
    st.session_state["summary"] = ""
if "upload_name" not in st.session_state:
    st.session_state["upload_name"] = ""

# RAG session states
if "rag_chunks" not in st.session_state:
    st.session_state["rag_chunks"] = []
if "rag_vect" not in st.session_state:
    st.session_state["rag_vect"] = None
if "rag_X" not in st.session_state:
    st.session_state["rag_X"] = None

with st.sidebar:
    st.header(" Controls")
    st.caption("Quick filters for the dashboard table")

    base_df = load_data(limit=1000)
    commodities = ["(All)"] + sorted(list(base_df["commodity"].dropna().unique()))
    commodity = st.selectbox("Commodity", commodities, index=0)

    min_date = pd.to_datetime(base_df["quote_date"]).min()
    max_date = pd.to_datetime(base_df["quote_date"]).max()
    date_start, date_end = st.date_input(
        "Date range",
        value=(min_date.date() if pd.notna(min_date) else None,
               max_date.date() if pd.notna(max_date) else None),
        format="YYYY-MM-DD",
    )

    q_filter = st.text_input("Search text (location / incoterm / currency)", "")

    st.markdown("---")

# =============================
# Tabs
# =============================
tab1, tab2, tabRAG = st.tabs([" Dashboard", " Summarize & Send", "🔎 RAG Q&A"])

# --------- Tab 1: Dashboard
with tab1:
    df = base_df.copy()

    if commodity and commodity != "(All)":
        df = df[df["commodity"] == commodity]
    if date_start and date_end:
        ds = pd.to_datetime(str(date_start))
        de = pd.to_datetime(str(date_end)) + pd.Timedelta(days=1)  # inclusive
        df = df[(df["quote_date"] >= ds) & (df["quote_date"] < de)]
    if q_filter.strip():
        qq = q_filter.strip()
        mask = (
            df["location"].fillna("").str.contains(qq, case=False, na=False) |
            df["incoterm"].fillna("").str.contains(qq, case=False, na=False) |
            df["currency"].fillna("").str.contains(qq, case=False, na=False)
        )
        df = df[mask]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Rows", f"{len(df):,}")
    with col2:
        latest = df["quote_date"].max()
        st.metric("Latest quote date", latest.strftime("%Y-%m-%d") if pd.notna(latest) else "—")
    with col3:
        st.metric("Commodities", df["commodity"].nunique())
    with col4:
        st.metric("Locations", df["location"].nunique())

    st.markdown("### Recent Prices")
    st.dataframe(
        df.sort_values(["quote_date", "commodity"], ascending=[False, True]),
        use_container_width=True,
        hide_index=True
    )

# --------- Tab 2: Summarize & Send
with tab2:
    left, right = st.columns([1.0, 1.1], gap="large")

    with left:
        st.markdown("### 1) Upload & summarize")
        uploaded = st.file_uploader(
            "Upload an article (PDF, DOCX, or TXT)",
            type=["pdf", "docx", "txt"],
            accept_multiple_files=False,
        )
        extra = st.text_area("Optional guidance (e.g., focus topics, risk, price moves)", "")

        summarize_btn = st.button("✨ Summarize Article", use_container_width=True)

        if summarize_btn:
            if not uploaded:
                st.warning("Please upload a file first.")
            elif not TOGETHER_API_KEY:
                st.error("Set TOGETHER_API_KEY to enable document summaries.")
            else:
                with st.spinner("Extracting text and summarizing..."):
                    try:
                        text = extract_text_from_upload(uploaded)
                        st.session_state["upload_name"] = uploaded.name
                        summary = together_summarize_text(text, extra_notes=extra)
                        st.session_state["summary"] = summary
                        st.toast("Summary ready.", icon="✅")
                    except Exception as e:
                        st.error(f"Failed to summarize: {e}")

        if st.session_state["summary"]:
            with st.expander("Preview extracted Markdown", expanded=False):
                st.code(st.session_state["summary"])

    with right:
        st.markdown("### 2) Preview & send")
        if st.session_state["summary"]:
            inner_html = markdown_to_html(st.session_state["summary"])
            html_email = wrap_email_html(inner_html, title="Key Market Updates")

            st.markdown(f"""
<div class="card">
  <div class="summary-title">
    <strong>Subject:</strong> Résumé automatique - Argus
    <br/>
    <small>Attachment: <code>{st.session_state.get("upload_name") or "—"}</code></small>
  </div>
  <div class="summary-body">{html_email}</div>
</div>
""", unsafe_allow_html=True)

            st.markdown('<div class="sticky-actions">', unsafe_allow_html=True)
            with st.form("email_form", clear_on_submit=False):
                colA, colB = st.columns([1.5, 1], gap="small")
                with colA:
                    email_to = st.text_input("Recipient email address", key="email_to", placeholder="name@company.com")
                with colB:
                    email_subject = st.text_input("Email subject", "Résumé automatique - Argus", key="email_subject")
                c1, c2 = st.columns([1.2, 1])
                with c1:
                    send_clicked = st.form_submit_button("📧 Send via n8n", use_container_width=True)
                with c2:
                    copy_btn = st.form_submit_button("📋 Copy subject", use_container_width=True)

            st.download_button(
                "⬇️ Download (.txt)",
                data=st.session_state["summary"].encode("utf-8"),
                file_name="summary.txt",
                mime="text/plain",
                use_container_width=True
            )
            st.markdown('</div>', unsafe_allow_html=True)

            if copy_btn:
                st.toast("Tip: Click into the subject field and press Ctrl/Cmd+A, then Ctrl/Cmd+C.", icon="💡")

            if send_clicked:
                if not email_to:
                    st.warning("Please enter a recipient email.")
                else:
                    try:
                        with st.spinner("Sending via n8n webhook..."):
                            status, resp_text = send_summary_to_n8n(
                                email_to=email_to,
                                subject=email_subject,
                                text_body=st.session_state["summary"],
                                html_body=html_email
                            )
                        if status == 200:
                            st.success("Summary sent successfully via n8n!")
                        else:
                            st.error(f"Failed to send summary (status {status}): {resp_text}")
                    except Exception as e:
                        st.error(f"Error sending email: {e}")
        else:
            st.info("Upload a file and click **Summarize** to see the preview here.")

# --------- Tab 3: RAG Q&A (TF-IDF)
with tabRAG:
    st.markdown("### 🔎 Retrieval-Augmented Q&A (lightweight, no Torch/FAISS)")
    st.caption("Upload un ou plusieurs fichiers (PDF/DOCX/TXT). On crée un index TF-IDF en mémoire, puis on récupère les passages les plus pertinents (cosine).")

    colu, colq = st.columns([1.2, 1], gap="large")

    with colu:
        uploads = st.file_uploader(
            "📥 Corpus (PDF, DOCX, TXT) — multi-fichiers autorisés",
            type=["pdf","docx","txt"],
            accept_multiple_files=True,
            key="rag_uploads"
        )
        build_btn = st.button("🧱 (Re)Construire l’index TF-IDF", use_container_width=True)

        if build_btn:
            try:
                all_chunks = []
                if uploads:
                    for up in uploads:
                        raw = extract_text_from_upload(up)
                        parts = chunk_text(raw)
                        all_chunks.extend(parts)
                # Si aucun nouvel upload, garder l'ancien corpus
                if not uploads and st.session_state["rag_chunks"]:
                    all_chunks = st.session_state["rag_chunks"]

                if not all_chunks:
                    st.warning("Aucun texte trouvé. Uploade des fichiers d’abord.")
                else:
                    with st.spinner(f"Construction TF-IDF sur {len(all_chunks)} passages…"):
                        vect, X = build_tfidf(all_chunks)
                    st.session_state["rag_chunks"] = all_chunks
                    st.session_state["rag_vect"] = vect
                    st.session_state["rag_X"] = X
                    st.success(f"Index construit ✅  (passages: {len(all_chunks):,})")
            except Exception as e:
                st.error(f"Erreur indexation: {e}")

        if st.session_state["rag_chunks"]:
            st.info(f"Corpus en mémoire: **{len(st.session_state['rag_chunks']):,}** passages.")

        with st.expander("Voir des exemples de passages", expanded=False):
            for i, sample in enumerate(st.session_state.get("rag_chunks", [])[:3], 1):
                st.code(f"[{i}] {sample[:800]}{' …' if len(sample)>800 else ''}")

    with colq:
        st.markdown("#### ❓ Pose une question")
        q = st.text_input(
            "Votre question (ex: *What are the latest prices for DAP FOB in Morocco?*)",
            key="rag_q"
        )
        topk = st.slider("Top-K passages", 1, 10, TOP_K, 1)

        ask = st.button("🔍 Rechercher & Répondre", use_container_width=True)
        if ask:
            if st.session_state.get("rag_vect") is None or st.session_state.get("rag_X") is None:
                st.warning("Construis d’abord l’index TF-IDF (bouton ci-dessus).")
            elif not q.strip():
                st.warning("Entre une question.")
            else:
                try:
                    with st.spinner("Recherche des passages pertinents…"):
                        pairs = rag_retrieve(q, st.session_state["rag_vect"], st.session_state["rag_X"], st.session_state["rag_chunks"], top_k=topk)
                        contexts = [c for c,_ in pairs]
                        scores = [s for _,s in pairs]

                    if not TOGETHER_API_KEY:
                        st.error("Set TOGETHER_API_KEY to enable LLM answer generation.")
                    else:
                        with st.spinner("Rédaction de la réponse (LLM)…"):
                            answer = llm_answer_with_context(q, contexts)

                        st.markdown("#### ✅ Réponse")
                        st.markdown(f"<div class='card'>{answer}</div>", unsafe_allow_html=True)

                        st.markdown("#### 📚 Passages utilisés")
                        for i, (ctx, sc) in enumerate(pairs, 1):
                            st.markdown(f"**[{i}]** (score={sc:.3f})")
                            st.code(ctx)
                except Exception as e:
                    st.error(f"Erreur RAG: {e}")
