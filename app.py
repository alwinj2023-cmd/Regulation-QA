import os
import json
import uuid
import re
import html
import hashlib
import logging
from typing import List, Dict, Any, Optional
import streamlit as st
from dotenv import load_dotenv

logger = logging.getLogger(__name__)
MAX_PDF_UPLOAD_BYTES = 20 * 1024 * 1024  # 20 MB limit

# Load environment variables
load_dotenv()

# Streamlit-compatible speech-to-text
try:
    from streamlit_mic_recorder import speech_to_text
    MIC_RECORDER_AVAILABLE = True
except ImportError:
    MIC_RECORDER_AVAILABLE = False

from src.document_loader import DocumentLoader
from src.text_chunker import TextChunker
from src.version_manager import VersionManager
from src.retriever import FAISSRetriever
from src.llm_engine import LLMEngine
from src.conflict_detector import ConflictDetector
from src.version_comparator import VersionComparator

# App Configuration
st.set_page_config(
    page_title="Regulation AI — CHRIST University",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded"
)

# -------------------------------------------------------------
# Cached Shared Resources (Safe for Concurrent Users)
# -------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def get_version_manager() -> VersionManager:
    return VersionManager()


@st.cache_resource(show_spinner=False)
def get_conflict_detector() -> ConflictDetector:
    return ConflictDetector()


@st.cache_resource(show_spinner=False)
def get_shared_retriever() -> FAISSRetriever:
    """Loads SentenceTransformer + FAISS index once globally across all user sessions."""
    return FAISSRetriever()


@st.cache_resource(show_spinner=False)
def ensure_default_data_loaded() -> bool:
    vm = get_version_manager()
    docs = vm.list_documents()
    if not docs:
        try:
            from data.christ_handbook_data import get_christite_handbook_pages
            pages_data = get_christite_handbook_pages()
            chunker = TextChunker(chunk_size=450, chunk_overlap=80)
            chunks = chunker.chunk_pages(pages_data)
            retriever = get_shared_retriever()
            retriever.build_index(chunks)
            vm.register_document(
                doc_name="CHRIST_Student_Handbook_2025_26.pdf",
                title="CHRIST (Deemed to be University) Student Handbook 2025-26",
                doc_type="student_handbook",
                school="School of Engineering and Technology",
                programme="BTech",
                applicable_batch="2027 Batch (2023-2027) & 2025-26 Academic Year",
                academic_year="2025-26",
                version="June 2025 Edition",
                issue_date="2025-06-01",
                effective_date="2025-06-01",
                verification_status="Verified Official",
                source_url_or_ref="Registrar, CHRIST (Deemed to be University)",
                total_pages=177
            )
            vm.register_document(
                doc_name="CHRIST_SOET_BTech_Regulations_2025_26.pdf",
                title="BTech Assessment & Promotion Regulations (School of Engineering and Technology)",
                doc_type="btech_regulation",
                school="School of Engineering and Technology",
                programme="BTech",
                applicable_batch="2027 Batch (2023-2027)",
                academic_year="2025-26",
                version="June 2025 Edition",
                issue_date="2025-06-01",
                effective_date="2025-06-01",
                verification_status="Verified Official",
                source_url_or_ref="Office of Examinations / SOET Dean",
                total_pages=177
            )
            return True
        except Exception:
            return False
    return True


def get_server_gemini_api_key() -> str:
    """Safely reads server-configured Gemini API key from Streamlit secrets or environment."""
    try:
        secret_key = st.secrets.get("GEMINI_API_KEY", "")
        if secret_key and str(secret_key).strip():
            return str(secret_key).strip()
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "").strip()


ensure_default_data_loaded()

# -------------------------------------------------------------
# Initialize Session State (User-Scoped Only)
# -------------------------------------------------------------
if "retriever" not in st.session_state:
    st.session_state.retriever = get_shared_retriever()
if "version_mgr" not in st.session_state:
    st.session_state.version_mgr = get_version_manager()
if "conflict_detector" not in st.session_state:
    st.session_state.conflict_detector = get_conflict_detector()
if "user_gemini_api_key" not in st.session_state:
    st.session_state.user_gemini_api_key = ""

# Conversations multi-session storage
# Structure: { conv_id: { "title": str, "messages": list, "created_at": ... } }
if "conversations" not in st.session_state:
    init_id = str(uuid.uuid4())[:8]
    st.session_state.conversations = {
        init_id: {
            "title": "New Chat",
            "messages": []
        }
    }
    st.session_state.current_conv_id = init_id

if "current_conv_id" not in st.session_state or st.session_state.current_conv_id not in st.session_state.conversations:
    if st.session_state.conversations:
        st.session_state.current_conv_id = list(st.session_state.conversations.keys())[0]
    else:
        init_id = str(uuid.uuid4())[:8]
        st.session_state.conversations[init_id] = {"title": "New Chat", "messages": []}
        st.session_state.current_conv_id = init_id

# Input buffer and pending submit flag
if "speech_query" not in st.session_state:
    st.session_state.speech_query = ""
if "pending_submit" not in st.session_state:
    st.session_state.pending_submit = None
if "is_processing" not in st.session_state:
    st.session_state.is_processing = False
if "theme_mode" not in st.session_state:
    st.session_state.theme_mode = "Dark"

# Helper to get current messages list
def get_current_messages():
    conv_id = st.session_state.current_conv_id
    return st.session_state.conversations[conv_id]["messages"]

# -------------------------------------------------------------
# CSS Styling (Clean, Minimalist ChatGPT-like Theme)
# -------------------------------------------------------------
def apply_custom_theme():
    bg_main = "#171717"
    bg_chat_area = "#212121"
    text_main = "#ECECEC"
    text_muted = "#9E9E9E"
    border_color = "#333333"
    sidebar_bg = "#121212"
    user_bubble_bg = "#2F2F2F"
    ai_bubble_bg = "transparent"
    card_hover = "#2A2A2A"
    input_bg = "#2F2F2F"
    input_border = "#424242"

    css = f"""
    <style>
    /* Global Page Styling */
    html, body {{
        height: 100%;
        margin: 0;
        padding: 0;
        background-color: {bg_main};
        color: {text_main};
        overflow-x: hidden;
    }}

    .stApp {{
        background-color: {bg_main};
        color: {text_main};
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
    }}
    
    /* Dedicated Scrollable Chat Container Layout */
    .block-container {{
        padding-top: 1.5rem !important;
        padding-bottom: 7.5rem !important;
        max-width: 820px !important;
        margin: 0 auto !important;
        overflow-y: visible !important;
    }}

    /* Ensure scrollbars look modern and work with wheel/trackpad */
    ::-webkit-scrollbar {{
        width: 8px;
        height: 8px;
    }}
    ::-webkit-scrollbar-track {{
        background: {bg_main};
    }}
    ::-webkit-scrollbar-thumb {{
        background: {border_color};
        border-radius: 4px;
    }}
    ::-webkit-scrollbar-thumb:hover {{
        background: #0284C7;
    }}

    /* Sidebar Styling */
    section[data-testid="stSidebar"] {{
        background-color: {sidebar_bg} !important;
        border-right: 1px solid {border_color} !important;
        padding-top: 1rem !important;
        overflow-y: auto !important;
    }}

    /* Minimalist Sidebar Headers */
    .sb-brand {{
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 8px 4px 16px 4px;
        border-bottom: 1px solid {border_color};
        margin-bottom: 12px;
    }}
    .sb-brand-icon {{
        font-size: 20px;
        background: #0284C7;
        color: white;
        border-radius: 8px;
        width: 32px;
        height: 32px;
        display: flex;
        align-items: center;
        justify-content: center;
    }}
    .sb-brand-text {{
        font-size: 15px;
        font-weight: 600;
        letter-spacing: -0.01em;
        color: {text_main};
    }}
    .sb-brand-sub {{
        font-size: 11px;
        color: {text_muted};
    }}

    /* Sidebar Conversation Item */
    .chat-history-title {{
        font-size: 11px;
        font-weight: 600;
        text-transform: uppercase;
        color: {text_muted};
        letter-spacing: 0.05em;
        margin: 14px 4px 6px 4px;
    }}

    /* Welcome Hero Header */
    .hero-container {{
        text-align: center;
        padding: 4.5rem 1rem 2rem 1rem;
        max-width: 680px;
        margin: 0 auto;
    }}
    .hero-title {{
        font-size: 30px;
        font-weight: 600;
        color: {text_main};
        letter-spacing: -0.02em;
        margin-bottom: 8px;
    }}
    .hero-subtitle {{
        font-size: 15px;
        color: {text_muted};
        font-weight: 400;
        line-height: 1.5;
        margin-bottom: 24px;
    }}

    /* Conversational Turns */
    .turn-row {{
        display: flex;
        gap: 14px;
        margin-bottom: 24px;
        animation: fadeIn 0.25s ease-in-out;
    }}
    @keyframes fadeIn {{
        from {{ opacity: 0; transform: translateY(4px); }}
        to {{ opacity: 1; transform: translateY(0); }}
    }}
    .turn-avatar {{
        width: 30px;
        height: 30px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 14px;
        flex-shrink: 0;
        margin-top: 2px;
    }}
    .avatar-user {{
        background: #0284C7;
        color: white;
    }}
    .avatar-ai {{
        background: {border_color};
        color: {text_main};
        border: 1px solid {border_color};
    }}
    .turn-content {{
        flex: 1;
        font-size: 15px;
        line-height: 1.65;
        color: {text_main};
        word-break: break-word;
    }}
    .turn-content-user {{
        background: {user_bubble_bg};
        border-radius: 18px;
        padding: 10px 16px;
        display: inline-block;
        max-width: 85%;
        border: 1px solid {border_color};
    }}

    /* Message Actions: Copy, Voice, Regenerate */
    .msg-actions {{
        display: flex;
        align-items: center;
        gap: 8px;
        margin-top: 10px;
    }}

    /* Compact Citation Cards */
    .citation-box {{
        background: {bg_chat_area};
        border: 1px solid {border_color};
        border-radius: 8px;
        padding: 8px 12px;
        margin-top: 8px;
        font-size: 13px;
    }}
    .citation-grid {{
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 6px 12px;
        font-size: 12px;
        margin: 6px 0;
        color: {text_muted};
    }}

    /* Bottom Fixed Message Composer Bar */
    div[data-testid="stBottom"], div[data-testid="stBottomBlockContainer"] {{
        background-color: {bg_main} !important;
        border-top: 1px solid {border_color} !important;
        z-index: 100 !important;
        padding-top: 8px !important;
        padding-bottom: 14px !important;
    }}

    div[data-testid="stBottomBlockContainer"] > div {{
        max-width: 820px !important;
        margin: 0 auto !important;
    }}

    /* Streamlit widgets overrides */
    div[data-testid="stTextInput"] input {{
        background-color: {input_bg} !important;
        color: {text_main} !important;
        border-radius: 24px !important;
        border: 1px solid {input_border} !important;
        font-size: 14.5px !important;
        padding: 10px 16px !important;
    }}
    div[data-testid="stTextInput"] input:focus {{
        border-color: #0284C7 !important;
        box-shadow: 0 0 0 2px rgba(2, 132, 199, 0.18) !important;
    }}
    button[kind="primary"] {{
        background-color: #0284C7 !important;
        border: none !important;
        border-radius: 20px !important;
        color: white !important;
        font-weight: 500 !important;
    }}
    button[kind="secondary"] {{
        border-radius: 18px !important;
        font-size: 13px !important;
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)

apply_custom_theme()

# -------------------------------------------------------------
# Clean text for Web Speech API
# -------------------------------------------------------------
def clean_text_for_speech(text: str) -> str:
    """Removes markdown symbols, citations identifiers, links, and code blocks for natural speech."""
    # Remove code blocks
    cleaned = re.sub(r'```[\s\S]*?```', '', text)
    # Remove inline code
    cleaned = re.sub(r'`[^`]*`', '', cleaned)
    # Remove markdown links [text](url) -> text
    cleaned = re.sub(r'\[([^\]]+)\]\([^\)]+\)', r'\1', cleaned)
    # Remove markdown headers and bullet markers
    cleaned = re.sub(r'[#*>-]+', ' ', cleaned)
    # Remove citation identifiers like [Source 1], Source 1:, etc.
    cleaned = re.sub(r'\[Source\s*\d+\]', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'Source\s*\d+\s*:', '', cleaned, flags=re.IGNORECASE)
    # Clean up whitespace
    cleaned = re.sub(r'\s+', ' ', cleaned).strip()
    return cleaned

# -------------------------------------------------------------
# Web Speech API (TTS) & Copy Answer Component
# -------------------------------------------------------------
def render_message_tools(message_idx: int, raw_text: str):
    """Renders Speak/Stop/Replay controls and Copy button using browser JS safely."""
    speech_text = clean_text_for_speech(raw_text)
    json_speech = json.dumps(speech_text)
    json_raw = json.dumps(raw_text)

    # Permanent Dark Theme button styling
    btn_bg = "#2B2B2B"
    btn_color = "#E5E7EB"
    btn_border = "#404040"

    html_code = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{
        margin: 0;
        padding: 0;
        background: transparent;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }}
      .tools-bar {{
        display: inline-flex;
        align-items: center;
        gap: 6px;
        margin-top: 6px;
      }}
      .tool-btn {{
        background: {btn_bg};
        color: {btn_color};
        border: 1px solid {btn_border};
        border-radius: 14px;
        padding: 4px 10px;
        font-size: 12px;
        cursor: pointer;
        display: inline-flex;
        align-items: center;
        gap: 4px;
        transition: background 0.15s ease;
      }}
      .tool-btn:hover {{
        background: #0284C7;
        color: #FFFFFF;
        border-color: #0284C7;
      }}
      .btn-active {{
        background: #0284C7 !important;
        color: #FFFFFF !important;
        border-color: #0284C7 !important;
      }}
      .status-text {{
        font-size: 11px;
        color: #0284C7;
        font-weight: 500;
        display: none;
      }}
    </style>
    </head>
    <body>
    <div class="tools-bar">
        <button id="btn-play-{message_idx}" class="tool-btn" onclick="playSpeech_{message_idx}()">
            <span>🔊 Read</span>
        </button>
        <button id="btn-stop-{message_idx}" class="tool-btn" style="display: none;" onclick="stopSpeech_{message_idx}()">
            <span>⏹️ Stop</span>
        </button>
        <button id="btn-replay-{message_idx}" class="tool-btn" onclick="replaySpeech_{message_idx}()">
            <span>🔄 Replay</span>
        </button>
        <button id="btn-copy-{message_idx}" class="tool-btn" onclick="copyAnswer_{message_idx}()">
            <span id="copy-text-{message_idx}">📋 Copy</span>
        </button>
        <span id="status-{message_idx}" class="status-text">Speaking...</span>
    </div>

    <script>
    let synth = window.speechSynthesis;
    let utterance_{message_idx} = null;

    function playSpeech_{message_idx}() {{
        if (!synth) {{
            alert("Your browser does not support speech synthesis (Web Speech API).");
            return;
        }}
        synth.cancel();
        
        const text = {json_speech};
        if (!text || text.trim() === "") return;

        utterance_{message_idx} = new SpeechSynthesisUtterance(text);
        utterance_{message_idx}.rate = 1.0;
        utterance_{message_idx}.pitch = 1.0;
        utterance_{message_idx}.lang = 'en-US';

        const btnPlay = document.getElementById("btn-play-{message_idx}");
        const btnStop = document.getElementById("btn-stop-{message_idx}");
        const statusSpan = document.getElementById("status-{message_idx}");

        utterance_{message_idx}.onstart = function() {{
            btnPlay.style.display = "none";
            btnStop.style.display = "inline-flex";
            statusSpan.style.display = "inline";
        }};

        utterance_{message_idx}.onend = function() {{
            btnPlay.style.display = "inline-flex";
            btnStop.style.display = "none";
            statusSpan.style.display = "none";
        }};

        utterance_{message_idx}.onerror = function() {{
            btnPlay.style.display = "inline-flex";
            btnStop.style.display = "none";
            statusSpan.style.display = "none";
        }};

        synth.speak(utterance_{message_idx});
    }}

    function stopSpeech_{message_idx}() {{
        if (synth) synth.cancel();
        document.getElementById("btn-play-{message_idx}").style.display = "inline-flex";
        document.getElementById("btn-stop-{message_idx}").style.display = "none";
        document.getElementById("status-{message_idx}").style.display = "none";
    }}

    function replaySpeech_{message_idx}() {{
        stopSpeech_{message_idx}();
        playSpeech_{message_idx}();
    }}

    function copyAnswer_{message_idx}() {{
        const raw = {json_raw};
        navigator.clipboard.writeText(raw).then(function() {{
            const copyLabel = document.getElementById("copy-text-{message_idx}");
            copyLabel.innerText = "✓ Copied";
            setTimeout(function() {{
                copyLabel.innerText = "📋 Copy";
            }}, 2000);
        }}).catch(function(err) {{
            console.error("Copy failed", err);
        }});
    }}
    </script>
    </body>
    </html>
    """
    st.components.v1.html(html_code, height=36)

# -------------------------------------------------------------
# SIDEBAR
# -------------------------------------------------------------
with st.sidebar:
    # 1. Branding
    st.markdown("""
    <div class="sb-brand">
        <div class="sb-brand-icon">🏛️</div>
        <div>
            <div class="sb-brand-text">Regulation AI</div>
            <div class="sb-brand-sub">CHRIST (Deemed to be University)</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # 2. New Chat Button
    if st.button("➕ New Chat", use_container_width=True, type="primary"):
        new_id = str(uuid.uuid4())[:8]
        st.session_state.conversations[new_id] = {
            "title": "New Chat",
            "messages": []
        }
        st.session_state.current_conv_id = new_id
        st.session_state.speech_query = ""
        st.session_state.pending_submit = None
        st.rerun()

    # 3. Chat History
    st.markdown('<div class="chat-history-title">Chat History</div>', unsafe_allow_html=True)
    conv_ids = list(st.session_state.conversations.keys())
    
    for cid in conv_ids:
        cdata = st.session_state.conversations[cid]
        col_c, col_act = st.columns([4, 1.2])
        is_active = (cid == st.session_state.current_conv_id)
        
        with col_c:
            prefix = "💬 " if is_active else "　 "
            display_title = (cdata["title"][:22] + "...") if len(cdata["title"]) > 22 else cdata["title"]
            if st.button(f"{prefix}{display_title}", key=f"sel_{cid}", use_container_width=True):
                st.session_state.current_conv_id = cid
                st.session_state.speech_query = ""
                st.session_state.pending_submit = None
                st.rerun()

        with col_act:
            if len(conv_ids) > 1:
                if st.button("🗑️", key=f"del_{cid}", help="Delete chat"):
                    del st.session_state.conversations[cid]
                    if st.session_state.current_conv_id == cid:
                        st.session_state.current_conv_id = list(st.session_state.conversations.keys())[0]
                    st.rerun()

    st.divider()

    # Rename current chat
    with st.expander("✏️ Rename Current Chat", expanded=False):
        curr_title = st.session_state.conversations[st.session_state.current_conv_id]["title"]
        new_name = st.text_input("Title", value=curr_title, key="rename_input")
        if st.button("Save Title", use_container_width=True):
            if new_name.strip():
                st.session_state.conversations[st.session_state.current_conv_id]["title"] = new_name.strip()
                st.rerun()

    # 4. Active Knowledge Base
    with st.expander("📚 Knowledge Base", expanded=False):
        docs = st.session_state.version_mgr.list_documents()
        if docs:
            for d in docs:
                status_color = "#10B981" if "Verified" in d.get("verification_status", "") else "#F59E0B"
                st.markdown(f"""
                <div style="font-size: 12.5px; border-bottom: 1px solid #E5E5E5; padding: 6px 0; margin-bottom: 4px;">
                    <div style="font-weight: 600; color: #0284C7;">{html.escape(str(d.get('title', '')))}</div>
                    <div><strong>Academic Year:</strong> {html.escape(str(d.get('academic_year', '')))}</div>
                    <div><strong>Batch:</strong> {html.escape(str(d.get('applicable_batch', '')))}</div>
                    <div><strong>Version:</strong> {html.escape(str(d.get('version', '')))} (Effective: {html.escape(str(d.get('effective_date', '')))})</div>
                    <div><strong>Status:</strong> <span style="color: {status_color}; font-weight: 500;">{html.escape(str(d.get('verification_status', '')))}</span></div>
                </div>
                """, unsafe_allow_html=True)
        else:
            st.info("No documents registered yet.")

    # 4b. Upload Regulation PDF
    with st.expander("📤 Upload Regulation PDF", expanded=False):
        uploaded_pdf = st.file_uploader(
            "Select PDF regulation document",
            type=["pdf"],
            accept_multiple_files=False,
            help="PDF files only (max 20 MB). Duplicate content is blocked automatically via SHA-256."
        )
        up_title = st.text_input("Document Title", placeholder="e.g. BTech Regulations 2025-26", key="up_title")
        up_doc_type = st.selectbox(
            "Document Type",
            options=["btech_regulation", "student_handbook", "exam_rules", "circular"],
            key="up_doc_type"
        )
        up_ay = st.text_input("Academic Year", value="2025-26", key="up_ay")
        up_batch = st.text_input("Applicable Batch", value="2027 Batch (2023-2027)", key="up_batch")
        up_version = st.text_input("Version", value="Ver 1.0", key="up_version")
        up_effective = st.text_input("Effective Date", value="2025-06-01", key="up_effective")
        up_confirm_overwrite = st.checkbox(
            "Confirm overwrite if a document with this filename already exists",
            value=False,
            key="up_confirm_overwrite"
        )

        if st.button("📥 Process & Index PDF", use_container_width=True, key="up_submit_btn"):
            if uploaded_pdf is None:
                st.warning("Please select a PDF file first.")
            elif not uploaded_pdf.name.lower().endswith(".pdf"):
                st.error("Invalid file type. Only PDF files are accepted.")
            else:
                file_bytes = uploaded_pdf.getvalue()
                if len(file_bytes) == 0:
                    st.error("The uploaded file is empty.")
                elif len(file_bytes) > MAX_PDF_UPLOAD_BYTES:
                    st.error("File exceeds the 20 MB upload limit.")
                elif not file_bytes.startswith(b"%PDF-"):
                    st.error("The uploaded file is not a valid PDF document.")
                else:
                    content_hash = hashlib.sha256(file_bytes).hexdigest()
                    safe_doc_name = os.path.basename(uploaded_pdf.name).strip()
                    dup = st.session_state.version_mgr.find_by_hash(content_hash)
                    existing = st.session_state.version_mgr.get_document(safe_doc_name)

                    if dup is not None:
                        st.warning(
                            f"Duplicate content detected. This PDF matches '{dup.get('title', dup.get('doc_name'))}' "
                            f"(Version: {dup.get('version', 'N/A')}). Skipping re-indexing."
                        )
                    elif existing is not None and not up_confirm_overwrite:
                        st.warning(
                            f"A document named '{safe_doc_name}' already exists "
                            f"(Version: {existing.get('version', 'N/A')}). "
                            "Check the overwrite confirmation box to replace its metadata."
                        )
                    else:
                        doc_title = up_title.strip() or safe_doc_name
                        with st.spinner("Extracting text, chunking, and indexing PDF..."):
                            try:
                                pages_data = DocumentLoader.extract_from_bytes(
                                    file_bytes=file_bytes,
                                    doc_name=safe_doc_name,
                                    title=doc_title,
                                    doc_type=up_doc_type,
                                    applicable_batch=up_batch.strip() or "All Batches",
                                    academic_year=up_ay.strip() or "N/A",
                                    version=up_version.strip() or "Ver 1.0",
                                    effective_date=up_effective.strip() or "N/A",
                                    verification_status="Uploaded Document",
                                    source_ref="User Upload"
                                )
                                chunker = TextChunker(chunk_size=450, chunk_overlap=80)
                                chunks = chunker.chunk_pages(pages_data)
                                if not chunks:
                                    st.error("No extractable text was found in this PDF.")
                                else:
                                    # Replace stale chunks on confirmed overwrite; otherwise append incrementally
                                    if existing is not None and up_confirm_overwrite:
                                        st.session_state.retriever.replace_document_chunks(safe_doc_name, chunks)
                                    else:
                                        st.session_state.retriever.add_chunks(chunks)
                                    st.session_state.version_mgr.register_document(
                                        doc_name=safe_doc_name,
                                        title=doc_title,
                                        doc_type=up_doc_type,
                                        applicable_batch=up_batch.strip() or "All Batches",
                                        academic_year=up_ay.strip() or "N/A",
                                        version=up_version.strip() or "Ver 1.0",
                                        effective_date=up_effective.strip() or "N/A",
                                        verification_status="Uploaded Document",
                                        source_url_or_ref="User Upload",
                                        total_pages=len(pages_data),
                                        content_hash=content_hash
                                    )
                                    st.success(
                                        f"Indexed '{doc_title}' ({len(pages_data)} pages, {len(chunks)} chunks). "
                                        "It is now searchable."
                                    )
                            except Exception as exc:
                                logger.debug("PDF upload failed for %s: %s", safe_doc_name, exc)
                                st.error("Failed to process this PDF. It may be corrupted or encrypted.")

    # 5. Settings
    with st.expander("⚙️ Settings & Models", expanded=False):
        server_key = get_server_gemini_api_key()
        api_key_input = st.text_input(
            "Gemini API Key (optional override for your session)",
            value=st.session_state.user_gemini_api_key,
            type="password",
            placeholder="Uses server key if left blank..." if server_key else "AI Studio API Key...",
            help="Stored only in your private browser session; never shared with other users."
        )
        # Keep user key strictly in session_state; NEVER mutate os.environ
        st.session_state.user_gemini_api_key = api_key_input.strip()
        active_key = st.session_state.user_gemini_api_key or server_key

        model_choice = st.selectbox(
            "Model Selection",
            options=["auto", "gemini-2.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-flash"],
            index=0,
            format_func=lambda x: "✨ Auto-detect Flash model" if x == "auto" else x
        )
        selected_model = None if model_choice == "auto" else model_choice

        if st.button("🔌 Test Connection", use_container_width=True):
            with st.spinner("Connecting to Google Gemini API..."):
                tester = LLMEngine(api_key=active_key, model_name=selected_model)
                res = tester.test_connection()
                if res["success"]:
                    st.success(f"Connected: {res['model']}")
                else:
                    st.error(res["message"])

        min_sim_threshold = st.slider(
            "Minimum Similarity Threshold",
            min_value=0.0,
            max_value=0.85,
            value=0.25,
            step=0.05,
            help="Filters out weakly matching excerpts below this cosine similarity score."
        )

    # 5b. Compare Regulation Versions
    with st.expander("🔀 Compare Regulation Versions", expanded=False):
        reg_docs = st.session_state.version_mgr.list_documents()
        if len(reg_docs) < 2:
            st.caption("Upload or register at least two regulation versions to compare clauses.")
        else:
            doc_names = [d["doc_name"] for d in reg_docs]
            doc_labels = {
                d["doc_name"]: f"{d['title']} ({d.get('version', 'N/A')})"
                for d in reg_docs
            }
            old_doc_name = st.selectbox(
                "Previous Version",
                options=doc_names,
                index=0,
                format_func=lambda x: doc_labels.get(x, x),
                key="cmp_old_doc"
            )
            new_doc_name = st.selectbox(
                "Newer Version",
                options=doc_names,
                index=min(1, len(doc_names) - 1),
                format_func=lambda x: doc_labels.get(x, x),
                key="cmp_new_doc"
            )
            if st.button("Compare Clauses", use_container_width=True, key="cmp_run_btn"):
                if old_doc_name == new_doc_name:
                    st.warning("Please select two different documents or versions.")
                else:
                    old_chunks = st.session_state.retriever.get_chunks_for_document(old_doc_name)
                    new_chunks = st.session_state.retriever.get_chunks_for_document(new_doc_name)
                    if not old_chunks or not new_chunks:
                        st.info("One or both selected documents have no indexed clauses to compare.")
                    else:
                        cmp_result = VersionComparator.compare(old_chunks, new_chunks)
                        st.session_state["last_version_diff"] = cmp_result
                        st.session_state["last_version_pair"] = (
                            doc_labels.get(old_doc_name, old_doc_name),
                            doc_labels.get(new_doc_name, new_doc_name)
                        )

            if st.session_state.get("last_version_diff"):
                res = st.session_state["last_version_diff"]
                s = res["summary"]
                st.caption(
                    f"Added: **{s['added']}** | Removed: **{s['removed']}** | "
                    f"Modified: **{s['modified']}** | Unchanged: **{s['unchanged']}**"
                )
                if res["modified"]:
                    st.markdown("**Modified Clauses**")
                    for item in res["modified"][:10]:
                        label = (
                            f"{item['old_clause']} → {item['new_clause']} (renumbered)"
                            if item.get("renumbered")
                            else f"{item['new_clause']} (sim: {item['similarity']})"
                        )
                        st.markdown(f"- {label}")
                        st.code(item.get("diff", ""), language="diff")
                if res["added"]:
                    st.markdown("**Added Clauses**")
                    for item in res["added"][:10]:
                        st.markdown(f"- **{item['clause']}** (Page {item['page']})")
                if res["removed"]:
                    st.markdown("**Removed Clauses**")
                    for item in res["removed"][:10]:
                        st.markdown(f"- **{item['clause']}** (Page {item['page']})")

    if st.button("🗑️ Clear Active Chat", use_container_width=True):
        st.session_state.conversations[st.session_state.current_conv_id]["messages"] = []
        st.session_state.speech_query = ""
        st.session_state.pending_submit = None
        st.rerun()

# -------------------------------------------------------------
# MAIN CHAT AREA
# -------------------------------------------------------------
current_messages = get_current_messages()

# If no messages in this conversation, show the minimal ChatGPT-style welcome hero
if not current_messages:
    st.markdown("""
    <div class="hero-container">
        <div class="hero-title">How can I help you today?</div>
        <div class="hero-subtitle">
            Ask questions about CHRIST University BTech academic regulations, attendance, MSE & ESE exams, backlogs, and promotion rules.
        </div>
    </div>
    """, unsafe_allow_html=True)

else:
    # Render Conversation Turns
    for idx, msg in enumerate(current_messages):
        if msg["role"] == "user":
            st.markdown(f"""
            <div class="turn-row" style="justify-content: flex-end;">
                <div class="turn-content-user">
                    {html.escape(str(msg["content"]))}
                </div>
                <div class="turn-avatar avatar-user">👤</div>
            </div>
            """, unsafe_allow_html=True)
        else:
            # AI Response Turn
            st.markdown(f"""
            <div class="turn-row">
                <div class="turn-avatar avatar-ai">🎓</div>
                <div class="turn-content">
            """, unsafe_allow_html=True)

            # Render formatted Markdown
            st.markdown(msg["content"])

            # Evidence / Confidence Status Badge
            ev = msg.get("evidence")
            if ev:
                st.markdown(
                    f"""<div style="font-size:12px; margin: 4px 0 6px 0; color:#9E9E9E;">
                    <span style="color:{html.escape(ev.get('color', '#9E9E9E'))}; font-weight:600;">
                    ● Evidence: {html.escape(ev.get('level', ''))}
                    </span> — {html.escape(ev.get('summary', ''))}
                    </div>""",
                    unsafe_allow_html=True
                )

            # Voice, Replay & Copy Bar
            render_message_tools(idx, msg.get("raw_answer", msg["content"]))

            # Conflict Warnings if flagged
            if msg.get("conflicts"):
                for c in msg["conflicts"]:
                    if c["severity"] == "Warning":
                        st.warning(f"⚠️ **{c['type']}**: {c['message']}")
                    else:
                        st.info(f"ℹ️ **{c['type']}**: {c['message']}")

            # Compact Expandable Citations
            if msg.get("citations"):
                with st.expander(f"📑 View Official Citations ({len(msg['citations'])} sources)", expanded=False):
                    for cite in msg["citations"]:
                        st.markdown(f"""
                        <div class="citation-box">
                            <div style="font-weight: 600; color: #0284C7;">Source {html.escape(str(cite['source_id']))}: {html.escape(str(cite['title']))}</div>
                            <div class="citation-grid">
                                <div><strong>Document:</strong> {html.escape(str(cite['document']))}</div>
                                <div><strong>Category:</strong> {html.escape(str(cite['doc_type']))}</div>
                                <div><strong>Batch:</strong> {html.escape(str(cite['batch']))}</div>
                                <div><strong>Academic Year:</strong> {html.escape(str(cite['academic_year']))}</div>
                                <div><strong>Page / Clause:</strong> Page {html.escape(str(cite['page']))} | {html.escape(str(cite['clause']))}</div>
                                <div><strong>Verification:</strong> <span style="color:#10B981; font-weight:600;">{html.escape(str(cite['verification_status']))}</span></div>
                            </div>
                            <div style="margin-top: 4px; font-size: 11.5px;"><strong>Excerpt:</strong></div>
                        </div>
                        """, unsafe_allow_html=True)
                        st.code(cite["text_snippet"], language="markdown")

            st.markdown("""
                </div>
            </div>
            """, unsafe_allow_html=True)

    # Invisible anchor at the bottom of the conversation turns
    st.markdown('<div id="chat-bottom-anchor"></div>', unsafe_allow_html=True)

    # Auto-scroll to the latest response only when user has just sent a query or when requested
    if st.session_state.get("should_scroll_to_bottom", False):
        st.session_state["should_scroll_to_bottom"] = False
        st.components.v1.html(
            """
            <script>
            setTimeout(function() {
                const el = window.parent.document.getElementById('chat-bottom-anchor');
                if (el) {
                    el.scrollIntoView({ behavior: 'smooth', block: 'end' });
                }
            }, 100);
            </script>
            """,
            height=0
        )

# -------------------------------------------------------------
# BOTTOM COMPOSER: TEXT INPUT + VOICE INPUT
# -------------------------------------------------------------
# In Streamlit >= 1.37, st.bottom is a BottomContainerProxy context manager (not a callable function).
# We check if st.bottom exists and use it as a context manager directly, else fallback to st.container().
composer_ctx = st.bottom if hasattr(st, "bottom") else st.container()

with composer_ctx:
    col_voice, col_text, col_submit = st.columns([1.1, 7.7, 1.2])

    # Voice Speech-to-Text Button
    spoken_transcript = None
    with col_voice:
        if MIC_RECORDER_AVAILABLE:
            spoken_transcript = speech_to_text(
                language='en',
                start_prompt="🎙️ Speak",
                stop_prompt="⏹️ Done",
                key="voice_mic_input"
            )
        else:
            st.caption("🎙️ Mic")

    # If speech was captured, populate into buffer
    if spoken_transcript and spoken_transcript.strip():
        st.session_state.speech_query = spoken_transcript.strip()
        st.toast(f"🎙️ Recognized: {spoken_transcript.strip()}", icon="🎙️")

    with col_text:
        user_input_val = st.text_input(
            "Ask about academic regulations...",
            value=st.session_state.speech_query,
            placeholder="Ask about academic regulations (e.g. minimum attendance for ESE)...",
            label_visibility="collapsed",
            key="main_composer_input"
        )

    with col_submit:
        send_clicked = st.button("Send ↗", use_container_width=True, type="primary")


# -------------------------------------------------------------
# PIPELINE EXECUTION: RAG RETRIEVAL + GEMINI GENERATION
# -------------------------------------------------------------
query_to_run = None
if st.session_state.pending_submit:
    query_to_run = st.session_state.pending_submit
    st.session_state.pending_submit = None
elif send_clicked and user_input_val.strip():
    query_to_run = user_input_val.strip()

if query_to_run:
    # Clear speech query buffer
    st.session_state.speech_query = ""

    # Set initial chat title if it's the first message in this conversation
    if len(current_messages) == 0:
        new_title = (query_to_run[:28] + "...") if len(query_to_run) > 28 else query_to_run
        st.session_state.conversations[st.session_state.current_conv_id]["title"] = new_title

    # Append user question
    st.session_state.conversations[st.session_state.current_conv_id]["messages"].append({
        "role": "user",
        "content": query_to_run
    })

    with st.spinner("Consulting CHRIST regulations..."):
        # 1. Semantic retrieval via FAISS with configurable similarity threshold
        chunks = st.session_state.retriever.search(query_to_run, top_k=4, min_score=min_sim_threshold)
        evidence = st.session_state.retriever.evaluate_evidence(chunks)

        if not chunks:
            response_text = (
                "The available CHRIST (Deemed to be University) regulations do not provide enough information "
                "to answer this question reliably. Try rephrasing your query or lowering the similarity threshold in Settings."
            )
            conflicts = []
            citations = []
        else:
            # 2. Hierarchy & Precedence Evaluation
            conflicts = st.session_state.conflict_detector.check_for_conflicts(chunks, target_batch="2027")

            # 3. Grounded LLM Generation with multi-turn context (user-scoped key or server secret)
            current_key = st.session_state.user_gemini_api_key or get_server_gemini_api_key()
            # Pass recent conversation context
            chat_context = [
                {"role": m["role"], "content": m["content"]}
                for m in current_messages[-4:]
            ]

            llm = LLMEngine(api_key=current_key, model_name=selected_model)
            result = llm.generate_answer(
                query=query_to_run,
                context_chunks=chunks,
                target_batch="2027 Batch (School of Engineering and Technology)",
                chat_history=chat_context
            )
            response_text = result["answer"]
            citations = result.get("citations", [])

        # Append assistant response
        st.session_state.conversations[st.session_state.current_conv_id]["messages"].append({
            "role": "assistant",
            "content": response_text,
            "raw_answer": response_text,
            "citations": citations,
            "conflicts": conflicts,
            "evidence": evidence
        })

        # Flag that a new turn was submitted so it scrolls to the latest response
        st.session_state["should_scroll_to_bottom"] = True

    st.rerun()
