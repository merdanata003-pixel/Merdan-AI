import os
import streamlit as st
from google import genai

st.set_page_config(page_title="Merdan AI")
st.title("Merdan AI")
st.caption("Salam! Men seniň akylly şahsy ChatBot-yň.")

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    st.error("GEMINI_API_KEY tapylmady. Render sazlamalaryny barlaň.")
    st.stop()

client = genai.Client(api_key=api_key)

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

prompt = st.chat_input("Soragyňy ýaz...")

MODELS_TO_TRY = [
    "gemini-3.8-flash",
    "gemini-2.5-flash",
]

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    reply_text = None
    last_error = None

    for model_name in MODELS_TO_TRY:
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            if response.text:
                reply_text = response.text
                break
        except Exception as e:
            last_error = e
            continue

    with st.chat_message("assistant"):
        if reply_text:
            st.markdown(reply_text)
            st.session_state.messages.append({"role": "assistant", "content": reply_text})
        else:
            st.error(f"Ýalňyşlyk ýüze çykdy: {last_error}")
