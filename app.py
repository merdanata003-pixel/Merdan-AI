import os
import io
import json
import textwrap
from telegram_bot import start_bot

start_bot()
from datetime import datetime

import streamlit as st
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
from google import genai
from google.genai import types
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

# =========================================================
# MERDAN AI 3.0
# Chat + image editor + PowerPoint generator
# =========================================================

st.set_page_config(
    page_title="Merdan AI",
    page_icon="🤖",
    layout="wide"
)

st.title("🤖 Merdan AI")
st.caption("Akylly şahsy AI kömekçiňiz — Chat, Surat redaktory we PowerPoint")

# Use a model name that can be changed in Render without editing code.
# Set GEMINI_MODEL in Render Environment to a model available to your API key.
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")

SYSTEM_PROMPT = """
Sen Merdan AI atly akylly şahsy kömekçi.
- Türkmen, gazak, rus we iňlis dillerinde geple.
- Ulanyjynyň dilinde jogap ber.
- Takyk, düşnükli we peýdaly jogap ber.
- Çylşyrymly meseleleri ädimme-ädim düşündir.
- Matematika, ykdysadyýet we programmirleme boýunça kömek et.
- Surat iberilse, onuň mazmunyny analiz et.
- Bilmeýän zadyňy oýlap tapma.
- PowerPoint üçin mazmun soralsa, slaýdlara bölünen, gysga we manyly tekst taýýarla.
- Seniň adyň Merdan AI.
"""

# ---------------- API ----------------
api_key = os.getenv("GEMINI_API_KEY")

@st.cache_resource
def create_client(key):
    retry = types.HttpRetryOptions(
        attempts=2,
        initial_delay=1.0,
        max_delay=5.0,
        http_status_codes=[408, 429, 500, 502, 503, 504],
    )
    return genai.Client(
        api_key=key,
        http_options=types.HttpOptions(retry_options=retry)
    )

client = None
if api_key:
    try:
        client = create_client(api_key)
    except Exception as exc:
        st.error(f"Gemini birikmesinde säwlik: {exc}")

# ---------------- SESSION ----------------
defaults = {
    "messages": [],
    "last_model": MODEL,
    "pptx_bytes": None,
    "pptx_name": "Merdan_AI_prezentasiya.pptx",
    "edited_image_bytes": None,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# ---------------- HELPERS ----------------
def gemini_text(prompt, history=None, image=None, system_instruction=None):
    if client is None:
        raise RuntimeError("GEMINI_API_KEY tapylmady. Render → Environment sazlamasyny barlaň.")

    contents = []
    for msg in (history or [])[-10:]:
        role = "user" if msg["role"] == "user" else "model"
        contents.append(types.Content(
            role=role,
            parts=[types.Part.from_text(text=msg["content"])]
        ))

    parts = [types.Part.from_text(text=prompt)]
    if image is not None:
        parts.append(types.Part.from_bytes(
            data=image.getvalue(),
            mime_type=image.type
        ))
    contents.append(types.Content(role="user", parts=parts))

    response = client.models.generate_content(
        model=MODEL,
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction or SYSTEM_PROMPT,
            temperature=0.6,
            max_output_tokens=4096
        )
    )
    if not response or not response.text:
        raise RuntimeError("Gemini boş jogap gaýtardy.")
    return response.text


def extract_json(text):
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("AI dogry JSON formatda jogap bermedi.")
    return json.loads(cleaned[start:end + 1])


def make_presentation_bytes(topic, slide_count, language, style, institution, author, group, teacher, logo_text):
    prompt = f"""
Create a PowerPoint presentation plan as STRICT JSON only.
Language: {language}
Topic: {topic}
Total presentation slides including the title slide: exactly {slide_count}
Create exactly {slide_count - 1} content slides for the "slides" array (the title slide is generated separately).
Visual style: {style}
Institution: {institution}
Author: {author}
Group: {group}
Teacher/accepted by: {teacher}
Logo text (if any): {logo_text}

JSON schema:
{{
  "title": "presentation title",
  "subtitle": "short subtitle",
  "slides": [
    {{
      "title": "slide heading",
      "bullets": ["short point 1", "short point 2", "short point 3"],
      "visual": "short visual suggestion"
    }}
  ]
}}
Rules:
- Exactly {slide_count - 1} objects in the slides array.
- The separately generated first slide is the title slide.
- The last object in the slides array is a conclusion / thank-you slide.
- Each slide has 2 to 5 concise bullet points.
- Do not include markdown fences or text outside JSON.
- Keep facts cautious; do not invent statistics or citations.
"""
    raw = gemini_text(prompt, system_instruction="You are an expert academic presentation writer. Return valid JSON only.")
    data = extract_json(raw)
    slides = data.get("slides", [])
    if len(slides) != slide_count - 1:
        raise ValueError(f"AI mazmun slaýdlarynyň sany nädogry: {len(slides)}. Garaşylan: {slide_count - 1}. Täzeden synanyşyň.")

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    navy = RGBColor(18, 38, 70)
    blue = RGBColor(31, 100, 170)
    pale = RGBColor(239, 245, 252)
    white = RGBColor(255, 255, 255)
    dark = RGBColor(35, 45, 60)

    def add_bg(slide, color=pale):
        shape = slide.shapes.add_shape(
            MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height
        )
        shape.fill.solid()
        shape.fill.fore_color.rgb = color
        shape.line.fill.background()
        # send background behind content
        slide.shapes._spTree.remove(shape._element)
        slide.shapes._spTree.insert(2, shape._element)

    def add_text(slide, text, x, y, w, h, size=22, color=dark, bold=False, align=None):
        box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = box.text_frame
        tf.clear()
        tf.word_wrap = True
        tf.margin_left = Inches(0.08)
        tf.margin_right = Inches(0.08)
        tf.margin_top = Inches(0.04)
        p = tf.paragraphs[0]
        p.text = str(text)
        p.font.name = "Aptos"
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color
        if align is not None:
            p.alignment = align
        return box

    # Title slide
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_bg(slide, navy)
    add_text(slide, institution or "MERDAN AI", 0.7, 0.45, 11.9, 0.45, 17, RGBColor(180, 210, 245), True)
    add_text(slide, data.get("title", topic), 0.85, 1.75, 11.6, 1.7, 34, white, True, PP_ALIGN.CENTER)
    add_text(slide, data.get("subtitle", ""), 1.1, 3.45, 11.1, 0.8, 20, RGBColor(220, 232, 245), False, PP_ALIGN.CENTER)
    details = []
    if author: details.append(f"Орындаған: {author}")
    if group: details.append(f"Тобы: {group}")
    if teacher: details.append(f"Қабылдаған: {teacher}")
    if details:
        add_text(slide, "   |   ".join(details), 0.8, 5.8, 11.7, 0.8, 15, white, False, PP_ALIGN.CENTER)
    if logo_text:
        add_text(slide, logo_text, 10.7, 0.25, 2.0, 0.4, 12, white, True, PP_ALIGN.RIGHT)

    # Content slides
    for idx, item in enumerate(slides):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        add_bg(slide)
        # header band
        band = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, Inches(1.15))
        band.fill.solid()
        band.fill.fore_color.rgb = navy
        band.line.fill.background()
        add_text(slide, item.get("title", f"Slaýd {idx+1}"), 0.65, 0.22, 12.0, 0.72, 26, white, True)
        bullets = item.get("bullets", [])
        y = 1.65
        for bullet in bullets[:5]:
            dot = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.85), Inches(y + 0.13), Inches(0.16), Inches(0.16))
            dot.fill.solid()
            dot.fill.fore_color.rgb = blue
            dot.line.fill.background()
            add_text(slide, bullet, 1.25, y, 11.1, 0.78, 20, dark)
            y += 0.98
        visual = item.get("visual", "")
        if visual:
            add_text(slide, f"Visual: {visual}", 0.85, 6.75, 11.7, 0.35, 10, blue, False)
        add_text(slide, f"{idx+2}", 12.35, 7.08, 0.45, 0.22, 9, blue, False, PP_ALIGN.RIGHT)

    output = io.BytesIO()
    prs.save(output)
    return output.getvalue()


def edit_image(image, brightness, contrast, saturation, sharpness, rotation, flip_h, flip_v, effect):
    img = ImageOps.exif_transpose(image).convert("RGB")
    if rotation:
        img = img.rotate(rotation, expand=True)
    if flip_h:
        img = ImageOps.mirror(img)
    if flip_v:
        img = ImageOps.flip(img)
    img = ImageEnhance.Brightness(img).enhance(brightness)
    img = ImageEnhance.Contrast(img).enhance(contrast)
    img = ImageEnhance.Color(img).enhance(saturation)
    img = ImageEnhance.Sharpness(img).enhance(sharpness)
    if effect == "Ak-gara":
        img = ImageOps.grayscale(img).convert("RGB")
    elif effect == "Sepia":
        gray = ImageOps.grayscale(img)
        img = ImageOps.colorize(gray, "#3b2416", "#f3dfbd").convert("RGB")
    elif effect == "Blur":
        img = img.filter(ImageFilter.GaussianBlur(radius=2))
    elif effect == "Edge":
        img = img.filter(ImageFilter.FIND_EDGES)
    return img


def image_to_bytes(img, fmt="PNG"):
    out = io.BytesIO()
    img.save(out, format=fmt)
    return out.getvalue()


# ---------------- SIDEBAR ----------------
with st.sidebar:
    st.header("⚙️ Merdan AI")
    st.caption(f"Model: {MODEL}")
    st.markdown("**Mümkinçilikler**")
    st.write("💬 AI gepleşik")
    st.write("🖼️ Surat redaktory")
    st.write("📊 PowerPoint döretmek")
    st.write("🌍 Köp dilli goldaw")
    st.divider()
    if st.button("🗑️ Täze söhbet", use_container_width=True):
        st.session_state.messages = []
        st.rerun()
    st.caption("Merdan AI 3.0")

# ---------------- TABS ----------------
tab_chat, tab_image, tab_ppt = st.tabs(["💬 Chat", "🖼️ Surat redaktory", "📊 Prezentasiýa"])

# =========================================================
# CHAT
# =========================================================
with tab_chat:
    st.subheader("Merdan AI bilen gepleşik")
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    chat_image = st.file_uploader(
        "Surat goş (analiz üçin)",
        type=["png", "jpg", "jpeg", "webp"],
        key="chat_image"
    )
    prompt = st.chat_input("Merdan AI-e soragyňy ýaz...", key="chat_prompt")

    if prompt:
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
            if chat_image:
                st.image(chat_image, width=220)

        with st.chat_message("assistant"):
            try:
                with st.spinner("Merdan AI jogap taýýarlaýar..."):
                    answer = gemini_text(
                        prompt,
                        history=st.session_state.messages[:-1],
                        image=chat_image
                    )
                st.markdown(answer)
                st.session_state.messages.append({"role": "assistant", "content": answer})
            except Exception as exc:
                st.error(f"Jogap alyp bolmady: {exc}")

# =========================================================
# IMAGE EDITOR
# =========================================================
with tab_image:
    st.subheader("Surat redaktory")
    st.info("Bu bölüm ýagtylyk, kontrast, reňk, aýlamak, öwürmek we effektleri redaktirleýär. Obýekt goşmak/aýyrmak ýa-da generatiw üýtgetmek üçin aýratyn image-generation API birikdirmesi gerek.")
    source_file = st.file_uploader(
        "Redaktirlemek üçin suraty saýlaň",
        type=["png", "jpg", "jpeg", "webp"],
        key="edit_image"
    )
    if source_file:
        try:
            original = Image.open(source_file)
            col1, col2 = st.columns(2)
            with col1:
                st.image(original, caption="Asyl surat", use_container_width=True)
            with st.expander("Redaktirleme sazlamalary", expanded=True):
                c1, c2 = st.columns(2)
                with c1:
                    brightness = st.slider("Ýagtylyk", 0.2, 2.0, 1.0, 0.05)
                    contrast = st.slider("Kontrast", 0.2, 2.0, 1.0, 0.05)
                    saturation = st.slider("Reňk doýgunlygy", 0.0, 2.0, 1.0, 0.05)
                with c2:
                    sharpness = st.slider("Ýitilik", 0.0, 3.0, 1.0, 0.1)
                    rotation = st.selectbox("Aýlamak", [0, 90, 180, 270])
                    effect = st.selectbox("Effekt", ["Ýok", "Ak-gara", "Sepia", "Blur", "Edge"])
                    flip_h = st.checkbox("Keseligine öwür")
                    flip_v = st.checkbox("Dikligine öwür")
            edited = edit_image(
                original, brightness, contrast, saturation, sharpness,
                rotation, flip_h, flip_v, effect
            )
            with col2:
                st.image(edited, caption="Redaktirlenen surat", use_container_width=True)
            st.download_button(
                "⬇️ Redaktirlenen suraty göçürip al",
                data=image_to_bytes(edited),
                file_name="merdan_ai_redaktirlenen_surat.png",
                mime="image/png",
                use_container_width=True
            )
        except Exception as exc:
            st.error(f"Suraty açmak/redaktirlemek başartmady: {exc}")
    else:
        st.write("Redaktirlemek isleýän suratyňyzy ýokardaky ýere ýükläň.")

# =========================================================
# POWERPOINT GENERATOR
# =========================================================
with tab_ppt:
    st.subheader("PowerPoint prezentasiýa döretmek")
    st.write("Tema we talyp maglumatlaryny giriziň. Merdan AI PPTX faýlyny taýýarlar.")
    with st.form("ppt_form"):
        topic = st.text_input("Prezentasiýanyň temasy", placeholder="Mysal: Корреляция коэффициенті және оның экономикалық мағынасы")
        col_a, col_b = st.columns(2)
        with col_a:
            slide_count = st.number_input("Slaýd sany", min_value=3, max_value=20, value=5, step=1)
            language = st.selectbox("Dil", ["Kazakh", "Turkmen", "Russian", "English"])
            style = st.selectbox("Dizaýn", ["Professional blue", "Minimal white", "Dark modern"])
        with col_b:
            institution = st.text_input("Okuw jaýy", value="Almaty Technological University")
            author = st.text_input("Орындаған / Taýýarlan")
            group = st.text_input("Тобы / Topary")
            teacher = st.text_input("Қабылдаған / Kabul eden")
        logo_text = st.text_input("Logotipde ýazgy (islege görä)", value="ATU")
        submitted = st.form_submit_button("✨ Prezentasiýa döret", use_container_width=True)

    if submitted:
        if not topic.strip():
            st.warning("Ilki prezentasiýanyň temasyny ýazyň.")
        else:
            try:
                with st.spinner("Merdan AI prezentasiýanyň mazmunyny taýýarlaýar..."):
                    ppt_bytes = make_presentation_bytes(
                        topic.strip(), int(slide_count), language, style,
                        institution.strip(), author.strip(), group.strip(),
                        teacher.strip(), logo_text.strip()
                    )
                st.session_state.pptx_bytes = ppt_bytes
                safe_topic = "".join(ch for ch in topic if ch.isalnum() or ch in " _-")[:45].strip()
                st.session_state.pptx_name = (safe_topic or "Merdan_AI") + ".pptx"
                st.success("Prezentasiýa taýýar!")
            except Exception as exc:
                st.error(f"Prezentasiýa döredilmedi: {exc}")

    if st.session_state.pptx_bytes:
        st.download_button(
            "⬇️ PowerPoint (.pptx) göçürip al",
            data=st.session_state.pptx_bytes,
            file_name=st.session_state.pptx_name,
            mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
            use_container_width=True
        )
        st.caption("Faýly PowerPoint ýa-da Google Slides arkaly açyp bilersiňiz.")

st.divider()
st.caption("© Merdan AI — 3.0")



