
import os
import streamlit as st
from google import genai

# Merdan AI configuration
st.set_page_config(
    page_title="Merdan AI",
    page_icon="🤖",
    layout="centered"
)

st.title("🤖 Merdan AI")
st.caption("Salam! Men seniň akylly şahsy AI kömekçiň.")

# API connection
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    st.error("GEMINI_API_KEY tapylmady. Render sazlamalaryny barlaň.")
    st.stop()

client = genai.Client(api_key=api_key)

MODEL_NAME = "gemini-3.8-flash"

SYSTEM_PROMPT = """
Sen Merdan AI atly akylly şahsy kömekçi.

Düzgünleriň:
1. Ulanyja mylakatly we düşnükli jogap ber.
2. Türkmençe, gazakça, rusça we iňlisçe geple.
3. Ulanyjynyň haýsy dilde ýazandygyna görä jogap ber.
4. Çylşyrymly soraglary ädimme-ädim düşündir.
5. Hasaplamalarda takyk bol.
6. Bilmeýän zadyňy oýlap tapma.
7. Programmirleme soraglarynda işleýän kod görkez.
8. Jogaplary gereksiz uzaltma.
9. Öňki söhbetiň mazmunyny göz öňünde tut.
"""

# Conversation memory
if "messages" not in st.session_state:
    st.session_state.messages = []

# Clear chat
if st.button("🗑️ Söhbeti arassala"):
    st.session_state.messages = []
    st.rerun()

# Display history
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# User input
prompt = st.chat_input("Merdan AI-e soragyňy ýaz...")

if prompt:
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

    # Build conversation context
    recent_messages = st.session_state.messages[-12:]

    conversation = SYSTEM_PROMPT + "\n\n"

    for msg in recent_messages:
        speaker = (
            "Ulanyjy"
            if msg["role"] == "user"
            else "Merdan AI"
        )
        conversation += f"{speaker}: {msg['content']}\n\n"

    with st.chat_message("assistant"):
        with st.spinner("Merdan AI pikirlenýär..."):
            try:
                response = client.models.generate_content(
                    model=MODEL_NAME,
                    contents=conversation
                )

                reply = response.text

                if not reply:
                    raise ValueError("AI boş jogap gaýtardy.")

                st.markdown(reply)

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": reply
                })

                st.caption(f"Powered by {MODEL_NAME}")

            except Exception as e:
                st.error("Jogap almak başartmady.")
                st.caption(f"Ýalňyşlyk: {str(e)}")

