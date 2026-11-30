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


def get_working_models(genai_client):
    candidates = []
    try:
        for m in genai_client.models.list():
            name = getattr(m, "name", "")
            clean_name = name.replace("models/", "") if name else ""
            actions = getattr(m, "supported_actions", None) or []
            if clean_name and ("generateContent" in actions or not actions):
                candidates.append(clean_name)
    except Exception:
        pass

    fallback = [
        "gemini-3.8-flash",
        "gemini-3.0-flash",
        "gemini-2.0-flash",
        "gemini-1.5-flash",
    ]
    for item in fallback:
        if item not in candidates:
            candidates.append(item)
    return candidates


if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    reply_text = None
    used_model = None
    last_error = None

    for model_name in get_working_models(client):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=prompt,
            )
            if response and response.text:
                reply_text = response.text
                used_model = model_name
                break
        except Exception as e:
            last_error = e
            continue

    with st.chat_message("assistant"):
        if reply_text:
            st.markdown(reply_text)
            st.caption(f"Model: {used_model}")
            st.session_state.messages.append({"role": "assistant", "content": reply_text})
        else:
            st.error(f"Hiç bir model bilen jogap alyp bolmady. Soňky ýalňyşlyk: {last_error}")
