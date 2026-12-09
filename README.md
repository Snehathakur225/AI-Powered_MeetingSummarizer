# MeetWise AI — AI-Powered Meeting Summarizer

## Features
- Upload meeting audio and convert it into text using Groq Whisper.
- Generate executive summary, key points, decisions, action items, risks, open questions and follow-up email.
- Download meeting minutes as PDF.
- Download the transcript as TXT.
- Download action items as CSV.
- Ask questions about the meeting transcript.

## Free setup
1. Install Python 3.10+ and PyCharm.
2. Create/open this project folder in PyCharm.
3. Open the PyCharm terminal and run:

   ```bash
   pip install -r requirements.txt
   ```

4. Create a free API key at https://console.groq.com/keys
5. In the app sidebar, paste the key. Or copy `.env.example` to `.env` and add your key after `GROQ_API_KEY=`.
6. Run:

   ```bash
   streamlit run app.py
   ```

7. Streamlit opens the app in your browser (usually http://localhost:8501).

## Quick demo
If you don't have an audio file ready, paste a sample transcript into the text area and generate the report. This still demonstrates the GenAI summarization and PDF export. For a full audio demo, upload a short MP3/M4A/WAV file.

## Important notes
- Groq free limits can change. Check the limits shown in your Groq Console.
- The speech-to-text endpoint currently documents a 25 MB free-tier upload limit; this app checks that size before upload.
- AI can misunderstand speech or infer incorrect owners/deadlines. Verify the generated report before using it professionally.
- Do not upload confidential meetings without permission.
- Never publish your `.env` file or API key to GitHub.

## Interview explanation
"MeetWise AI is a Generative AI meeting assistant. It accepts audio or transcript text. Whisper converts speech to text, then a large language model extracts structured meeting minutes: summary, discussion points, decisions, action items, risks and follow-up email. ReportLab creates a downloadable PDF, while Streamlit provides the user interface. I also added transcript-based question answering and CSV export for action tracking."
