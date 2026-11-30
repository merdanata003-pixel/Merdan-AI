
import os
import streamlit as st

from google import genai
from google.genai import types


# =====================================
# MERDAN AI 2.0
# =====================================

st.set_page_config(
    page_title="Merdan AI",
    page_icon="🤖",
    layout="centered"
)

st.title("🤖 Merdan AI")
st.caption("Akylly şahsy AI kömekçiňiz")

# =====================================
# MODELS
# =====================================

MODELS = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-2.5-flash",
]

SYSTEM_PROMPT = """
Sen Merdan AI atly akylly şahsy kömekçi.

ESASY DÜZGÜNLER:
1. Türkmen, gazak, rus we iňlis dillerini bil.
2. Ulanyjynyň dilinde jogap ber.
3. Soraglara takyk we düşnükli jogap ber.
4. Çylşyrymly meseleleri ädimme-ädim düşündir.
5. Matematika we ykdysadyýet meselelerini çöz.
6. Programmirleme boýunça kömek et.
7. Suratlar iberilende olary analiz et.
8. Bilmeýän zadyňy oýlap tapma.
9. Öňki söhbetleriň mazmunyny göz öňünde tut.
10. Mylakatly we professional bol.

Seniň adyň Merdan AI.
"""

# =====================================
# API CONNECTION
# =====================================

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    st.error("GEMINI_API_KEY tapylmady. Render sazlamalaryny barlaň.")
    st.stop()


@st.cache_resource
def create_client(key):
    retry = types.HttpRetryOptions(
        attempts=3,
        initial_delay=1.0,
        max_delay=8.0,
        http_status_codes=[408, 429, 500, 502, 503, 504],
    )

    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(
            retry_options=retry
        )
    )


client = create_client(api_key)

# =====================================
# SESSION MEMORY
# =====================================

if "messages" not in st.session_state:
    st.session_state.messages = []

if "active_model" not in st.session_state:
    st.session_state.active_model = None

# =====================================
# SIDEBAR
# =====================================

with st.sidebar:
    st.title("⚙️ Merdan AI")

    st.write("**Mümkinçilikler:**")
    st.write("🧠 Akylly jogaplar")
    st.write("🌍 Köp dilli gepleşik")
    st.write("🖼️ Surat analiz etmek")
    st.write("💬 Söhbet taryhy")
    st.write("🔄 Alternatiw modeller")

    st.divider()

    st.write("**Häzirki model:**")
    st.caption(
        st.session_state.active_model
        or "Model entek saýlanmady"
    )

    if st.button("🗑️ Täze söhbet başlat"):
        st.session_state.messages = []
        st.rerun()

# =====================================
# DISPLAY CHAT HISTORY
# =====================================

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# =====================================
# IMAGE UPLOAD
# =====================================

uploaded_image = st.file_uploader(
    "🖼️ Surat ibermek (islege görä)",
    type=["png", "jpg", "jpeg", "webp"]
)

# =====================================
# USER INPUT
# =====================================

prompt = st.chat_input("Merdan AI-e soragyňy ýaz...")

if prompt:

    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    with st.chat_message("user"):
        st.markdown(prompt)

        if uploaded_image:
            st.image(
                uploaded_image,
                caption="Iberilen surat",
                width=250
            )

    # Build conversation
    contents = []

    for index, msg in enumerate(
        st.session_state.messages[-12:]
    ):
        role = (
            "user"
            if msg["role"] == "user"
            else "model"
        )

        parts = [{"text": msg["content"]}]

        # Attach image to latest user message
        if (
            index == len(st.session_state.messages[-12:]) - 1
            and uploaded_image
            and role == "user"
        ):
            image_part = types.Part.from_bytes(
                data=uploaded_image.getvalue(),
                mime_type=uploaded_image.type
            )
            parts.append(image_part)

        contents.append({
            "role": role,
            "parts": parts
        })

    # =================================
    # GEMINI RESPONSE
    # =================================

    reply = None
    used_model = None
    last_error = None

    with st.chat_message("assistant"):

        with st.spinner("Merdan AI pikirlenýär..."):

            for model_name in MODELS:
                try:
                    response = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            system_instruction=SYSTEM_PROMPT,
                            temperature=0.7,
                            max_output_tokens=2048
                        )
                    )

                    if response and response.text:
                        reply = response.text
                        used_model = model_name
                        break

                    last_error = "Model boş jogap gaýtardy."

                except Exception as error:
                    last_error = error

                    error_code = getattr(error, "code", None)

                    # Try another model for temporary,
                    # unavailable or unsupported models.
                    if error_code in (
                        400, 404, 429, 500,
                        502, 503, 504
                    ):
                        continue

                    break

            # =================================
            # DISPLAY RESULT
            # =================================

            if reply:

                st.markdown(reply)

                st.session_state.active_model = used_model

                st.caption(
                    f"🤖 Merdan AI | Model: {used_model}"
                )

                st.session_state.messages.append({
                    "role": "assistant",
                    "content": reply
                })

            else:
                st.error(
                    "Häzir jogap almak başartmady. "
                    "Biraz wagtdan soň gaýtadan synanyşyň."
                )

                st.caption(
                    "Gemini modelleri elýeterli däl ýa-da "
                    "API sazlamasynda mesele bar."
                )

                if last_error:
                    st.caption(
                        f"Tehniki maglumat: {str(last_error)[:250]}"
                    )


