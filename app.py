import os
import streamlit as st
from google import genai

st.set_page_config(page_title="Merdan AI", page_icon="🤖")
st.title("🤖 Merdan AI")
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

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Pikirlenýärin..."):
            try:
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=prompt,
                )
                reply = response.text or "Jogap alyp bolmady."
            except Exception as e:
                reply = f"Ýalňyşlyk ýüze çykdy: {e}"

            st.markdown(reply)

    st.session_state.messages.append({"role": "assistant", "content": reply})
