import os
import io
import csv
from datetime import datetime
import streamlit as st
from dotenv import load_dotenv
from groq import Groq
from faster_whisper import WhisperModel
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.units import mm
from xml.sax.saxutils import escape

load_dotenv()

st.set_page_config(page_title="MeetWise AI", page_icon="🎙️", layout="wide")

st.markdown("""
<style>
.main {background-color:#f7f9fc;}
.block-container {padding-top:2rem; max-width:1150px;}
.hero {padding:24px; border-radius:18px; background:linear-gradient(110deg,#14213d,#315c9b); color:white;}
.hero h1 {color:white; margin:0;}
.hero p {color:#e7efff; margin-bottom:0;}
div[data-testid="stMetric"] {background:white; padding:14px; border-radius:12px; border:1px solid #e8edf5;}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="hero"><h1>🎙️ MeetWise AI</h1><p>Turn long meetings into clear summaries, decisions and next steps.</p></div>', unsafe_allow_html=True)
st.write("")

with st.sidebar:
    st.header("⚙️ Settings")
    api_key = st.text_input("Groq API Key", value=os.getenv("GROQ_API_KEY", ""), type="password",
                            help="Get a free API key from console.groq.com")
    model = st.selectbox("Summary model", ["openai/gpt-oss-20b", "openai/gpt-oss-120b"], index=0)
    st.caption("Your API key is used only for API calls from this app. Do not share it or upload it to GitHub.")
    st.divider()
    st.markdown("**Supported audio:** MP3, M4A, WAV, MP4, MPEG, MPGA, OGG, WEBM")
    st.caption("Audio transcription runs locally on your computer. The first run downloads the Whisper model.")

@st.cache_resource(show_spinner=False)
def load_whisper_model():
    return WhisperModel("base", device="cpu", compute_type="int8")

def ask_ai(client, system_prompt, user_prompt, model_name):
    response = client.chat.completions.create(
        model=model_name,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=0.2,
    )
    return response.choices[0].message.content.strip()

def make_pdf(title, meeting_date, summary_text, transcript):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=18*mm, leftMargin=18*mm,
                            topMargin=17*mm, bottomMargin=17*mm)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name="MeetTitle", parent=styles["Title"], alignment=TA_CENTER,
                               textColor=colors.HexColor("#183153"), spaceAfter=8))
    styles.add(ParagraphStyle(name="SmallBody", parent=styles["BodyText"], leading=14, spaceAfter=6))
    story = [
        Paragraph("MEETING MINUTES", styles["MeetTitle"]),
        Paragraph(f"<b>Meeting:</b> {escape(title)}", styles["SmallBody"]),
        Paragraph(f"<b>Date:</b> {escape(meeting_date)}", styles["SmallBody"]),
        Spacer(1, 8),
    ]
    for line in summary_text.splitlines():
        line = line.strip()
        if not line:
            story.append(Spacer(1, 4))
        elif line.startswith("#"):
            heading = line.lstrip("# ").strip()
            story.append(Paragraph(escape(heading), styles["Heading2"]))
        elif line.startswith(("-", "•", "*")):
            story.append(Paragraph("• " + escape(line.lstrip("-•* ").strip()), styles["SmallBody"]))
        else:
            story.append(Paragraph(escape(line), styles["SmallBody"]))
    story += [Spacer(1, 10), Paragraph("TRANSCRIPT", styles["Heading2"])]
    safe_transcript = escape(transcript).replace("\n", "<br/>")
    story.append(Paragraph(safe_transcript[:45000], styles["SmallBody"]))
    doc.build(story)
    return buffer.getvalue()

def build_action_csv(summary):
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Action item", "Owner / responsible person", "Deadline"])
    lines = summary.splitlines()
    in_actions = False
    for line in lines:
        if "ACTION ITEMS" in line.upper():
            in_actions = True
            continue
        if in_actions and line.strip().startswith("#"):
            break
        if in_actions and line.strip().startswith(("-", "•", "*")):
            writer.writerow([line.strip().lstrip("-•* ").strip(), "", ""])
    return output.getvalue().encode("utf-8-sig")

tab1, tab2 = st.tabs(["✨ Create meeting report", "💬 Ask the meeting"])

with tab1:
    left, right = st.columns([1.1, 0.9])
    with left:
        meeting_title = st.text_input("Meeting title", "Project Discussion")
        meeting_date = st.date_input("Meeting date", value=datetime.today().date()).strftime("%d %B %Y")
        uploaded_audio = st.file_uploader("Upload meeting audio", type=["mp3","m4a","wav","mp4","mpeg","mpga","ogg","webm"])
        st.caption("Tip: for the quickest demo, use a short, clear audio clip under 25 MB.")
    with right:
        st.markdown("#### Or paste a transcript")
        pasted_transcript = st.text_area("Transcript text", height=155,
            placeholder="Paste meeting conversation here if you don't have an audio file.")
        st.info("You can test the summarizer using pasted text without uploading audio.")

    if st.button("🚀 Generate AI meeting report", type="primary", use_container_width=True):
        if not api_key:
            st.error("Please add your Groq API key in the sidebar.")
        elif not uploaded_audio and not pasted_transcript.strip():
            st.error("Upload an audio file or paste a transcript first.")
        else:
            client = Groq(api_key=api_key)
            transcript = pasted_transcript.strip()
            try:
                if uploaded_audio:
                    if uploaded_audio.size > 25 * 1024 * 1024:
                        st.error("Audio is larger than 25 MB. Compress or trim it and try again.")
                        st.stop()
                    with st.spinner("Step 1/2: Transcribing audio locally (first run downloads the model)..."):
                        whisper_model = load_whisper_model()
                        segments, _ = whisper_model.transcribe(io.BytesIO(uploaded_audio.getvalue()), vad_filter=True)
                        transcript = " ".join(segment.text.strip() for segment in segments).strip()

                with st.spinner("Step 2/2: Finding summary, decisions and action items..."):
                    prompt = f"""
Create accurate meeting minutes from the transcript below.
Do not invent facts, names, owners, dates or decisions. If something is not stated, write "Not specified".
Use clear, professional English. Keep the output concise but useful.

Use exactly these headings:
# EXECUTIVE SUMMARY
# KEY DISCUSSION POINTS
# DECISIONS MADE
# ACTION ITEMS
# RISKS / BLOCKERS
# OPEN QUESTIONS
# FOLLOW-UP EMAIL DRAFT

For action items, use: Task — Owner — Deadline. Put "Not specified" where missing.
For the follow-up email, include a subject and a short polite email.

MEETING TITLE: {meeting_title}
MEETING DATE: {meeting_date}

TRANSCRIPT:
{transcript[:45000]}
"""
                    summary = ask_ai(client,
                        "You are a careful professional meeting assistant. Never make up meeting facts.",
                        prompt, model)
                st.session_state["transcript"] = transcript
                st.session_state["summary"] = summary
                st.session_state["meeting_title"] = meeting_title
                st.session_state["meeting_date"] = meeting_date
                st.success("Meeting report generated!")
            except Exception as e:
                st.error(f"Something went wrong: {e}")
                st.caption("Check your API key, internet connection, audio format and current API limits.")

    if "summary" in st.session_state:
        summary = st.session_state["summary"]
        transcript = st.session_state["transcript"]
        st.divider()
        st.subheader("📋 AI-generated meeting report")
        st.markdown(summary)
        pdf_data = make_pdf(st.session_state["meeting_title"], st.session_state["meeting_date"], summary, transcript)
        c1, c2, c3 = st.columns(3)
        with c1:
            st.download_button("📄 Download PDF minutes", pdf_data,
                file_name="meeting_minutes.pdf", mime="application/pdf", use_container_width=True)
        with c2:
            st.download_button("📝 Download transcript", transcript,
                file_name="meeting_transcript.txt", mime="text/plain", use_container_width=True)
        with c3:
            st.download_button("✅ Download action items CSV", build_action_csv(summary),
                file_name="action_items.csv", mime="text/csv", use_container_width=True)

with tab2:
    st.subheader("Ask questions about this meeting")
    st.caption("Generate a report first, then ask questions such as: What deadline was agreed? Who owns testing?")
    if "transcript" not in st.session_state:
        st.info("Your meeting transcript will appear here after you generate a report.")
    else:
        question = st.text_input("Your question", placeholder="What decisions were made?")
        if st.button("Ask AI"):
            if question.strip():
                try:
                    client = Groq(api_key=api_key)
                    answer = ask_ai(client,
                        "Answer only from the supplied meeting transcript. If the answer is absent, say it was not mentioned.",
                        f"TRANSCRIPT:\n{st.session_state['transcript'][:45000]}\n\nQUESTION: {question}",
                        model)
                    st.markdown("**Answer**")
                    st.write(answer)
                except Exception as e:
                    st.error(f"Could not answer: {e}")

st.divider()
st.caption("MeetWise AI • Generative AI project • Verify AI-generated minutes before sharing.")
