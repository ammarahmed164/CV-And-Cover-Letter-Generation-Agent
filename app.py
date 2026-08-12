import asyncio
import hashlib
import os
import re
from urllib.parse import urlparse

import streamlit as st
from agents import Agent, AsyncOpenAI, OpenAIChatCompletionsModel, RunConfig, Runner
from dotenv import load_dotenv
from openai import APIConnectionError, APIStatusError, AuthenticationError, RateLimitError

from pdf_builder import (
    create_cover_letter_pdf,
    create_cv_pdf,
    crop_profile_photo,
    process_profile_photo,
)


load_dotenv()

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.6-flash")


APP_CSS = """
<style>
    :root {
        --navy: #0f172a;
        --slate: #334155;
        --muted: #64748b;
        --teal: #0f766e;
        --teal-light: #ccfbf1;
        --paper: #f8fafc;
    }
    .stApp {
        background:
            radial-gradient(circle at 8% 0%, rgba(20, 184, 166, .12), transparent 26rem),
            radial-gradient(circle at 96% 12%, rgba(59, 130, 246, .10), transparent 28rem),
            #f8fafc;
    }
    .block-container { max-width: 1080px; padding-top: 2.2rem; padding-bottom: 4rem; }
    .career-hero {
        padding: 2.2rem 2.4rem;
        border-radius: 24px;
        color: white;
        background: linear-gradient(135deg, #0f172a 0%, #15304d 58%, #0f766e 120%);
        box-shadow: 0 22px 60px rgba(15, 23, 42, .16);
        margin-bottom: 1.4rem;
        position: relative;
        overflow: hidden;
    }
    .career-hero:after {
        content: ""; position: absolute; width: 220px; height: 220px; border-radius: 50%;
        right: -70px; top: -90px; border: 38px solid rgba(255,255,255,.06);
    }
    .career-kicker { color: #5eead4; font-size: .74rem; letter-spacing: .17em; font-weight: 800; }
    .career-hero h1 { margin: .45rem 0 .45rem; font-size: clamp(2rem, 5vw, 3.4rem); line-height: 1.05; }
    .career-hero p { margin: 0; color: #cbd5e1; font-size: 1rem; max-width: 680px; }
    div[data-testid="stForm"], div[data-testid="stVerticalBlockBorderWrapper"] {
        background: rgba(255,255,255,.88); border: 1px solid #e2e8f0 !important;
        border-radius: 20px !important; box-shadow: 0 12px 34px rgba(15,23,42,.07);
    }
    div[data-testid="stForm"] { padding: 1.35rem 1.5rem 1.55rem; }
    div[data-testid="stForm"] [data-testid="stWidgetLabel"],
    div[data-testid="stForm"] [data-testid="stWidgetLabel"] p,
    div[data-testid="stForm"] label,
    div[data-testid="stFileUploader"] [data-testid="stWidgetLabel"] p {
        color: #0f172a !important;
        opacity: 1 !important;
        font-size: .94rem !important;
        font-weight: 750 !important;
        line-height: 1.35 !important;
        letter-spacing: .005em;
    }
    div[data-testid="stForm"] [data-testid="stCaptionContainer"],
    div[data-testid="stForm"] [data-testid="stCaptionContainer"] p {
        color: #475569 !important;
        opacity: 1 !important;
    }
    div[data-testid="stForm"] h4 {
        color: #0f172a !important;
        font-weight: 800 !important;
        margin-top: .8rem;
    }
    div[data-testid="stTextInput"] input, div[data-testid="stTextArea"] textarea {
        border-radius: 11px; border-color: #94a3b8; background: #ffffff !important;
        color: #0f172a !important; -webkit-text-fill-color: #0f172a !important;
        caret-color: #0f766e !important; font-weight: 500;
    }
    div[data-testid="stTextInput"] input::placeholder,
    div[data-testid="stTextArea"] textarea::placeholder {
        color: #64748b !important; -webkit-text-fill-color: #64748b !important;
        opacity: .88 !important; font-weight: 400;
    }
    div[data-testid="stTextInput"] input:focus, div[data-testid="stTextArea"] textarea:focus {
        border-color: #0f766e; box-shadow: 0 0 0 1px #0f766e;
    }
    .stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {
        border: 0; border-radius: 12px; font-weight: 750;
        background: linear-gradient(90deg, #0f766e, #0d9488);
        box-shadow: 0 8px 20px rgba(15,118,110,.2);
    }
    .profile-note {
        background: #f0fdfa; border: 1px solid #99f6e4; border-radius: 14px;
        padding: .85rem 1rem; color: #115e59; font-size: .88rem; margin-bottom: 1rem;
    }
    .photo-editor-title { color: #0f172a; font-weight: 800; font-size: 1.05rem; margin-bottom: .15rem; }
    .photo-editor-subtitle { color: #64748b; font-size: .86rem; margin-bottom: .85rem; }
    .photo-status {
        display: inline-block; color: #115e59; background: #ccfbf1; border: 1px solid #99f6e4;
        padding: .28rem .58rem; border-radius: 999px; font-size: .75rem; font-weight: 750;
        margin-bottom: .65rem;
    }
    .section-kicker { color: #0f766e; font-weight: 800; letter-spacing: .08em; font-size: .75rem; }
    div[data-testid="stProgress"] > div > div > div { background-color: #0f766e; }
    div[data-testid="stFileUploaderDropzone"] { border-radius: 14px; background: #f8fafc; }
    div[data-testid="stFileUploaderDropzone"] span,
    div[data-testid="stFileUploaderDropzone"] small,
    div[data-testid="stFileUploaderDropzone"] div,
    div[data-testid="stFileUploaderDropzone"] p {
        color: #334155 !important;
    }
    div[data-testid="stFileUploaderDropzone"] button {
        color: #0f172a !important; background: #ffffff !important;
        border: 1px solid #94a3b8 !important;
    }
    div[data-testid="stDownloadButton"] button { border-radius: 12px; font-weight: 700; }
    @media (max-width: 640px) {
        .block-container { padding-top: 1rem; }
        .career-hero { padding: 1.6rem 1.35rem; border-radius: 18px; }
    }
</style>
"""


PERSONAL_FIELDS = [
    ("Full Name", "text", "e.g. Ayesha Khan"),
    ("Email", "text", "name@example.com"),
    ("Phone", "text", "+92 300 1234567"),
    ("Location", "text", "Karachi, Pakistan"),
    ("LinkedIn URL", "text", "https://linkedin.com/in/your-profile"),
    ("GitHub URL", "text", "https://github.com/your-username"),
    ("Portfolio / Website URL", "text", "https://yourportfolio.com"),
    ("Other URLs", "textarea", "One link per line - Behance, Dribbble, Medium, Kaggle, etc."),
]

PROFESSIONAL_FIELDS = [
    ("Target Job Title", "text", "e.g. Senior Python Developer"),
    ("Professional Summary", "textarea", "A concise overview of your experience and career focus"),
    ("Key Skills", "textarea", "Python, FastAPI, SQL, cloud platforms, leadership..."),
    ("Work Experience", "textarea", "Company | Role | Dates | Responsibilities and achievements"),
    ("Education", "textarea", "Degree | Institution | Graduation year"),
    ("Projects / Certifications", "textarea", "Relevant projects, certifications, awards, or publications"),
    (
        "Additional Details / Notes",
        "textarea",
        "Languages, volunteer work, availability, achievements, extra context, or any other detail/URL",
    ),
]


def initialize_agents():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        st.error("GEMINI_API_KEY was not found. Add it to your .env file and restart the app.")
        st.stop()

    provider = AsyncOpenAI(
        api_key=api_key,
        base_url=GEMINI_BASE_URL,
        timeout=60.0,
        max_retries=2,
    )
    model = OpenAIChatCompletionsModel(model=GEMINI_MODEL, openai_client=provider)
    run_config = RunConfig(model=model, model_provider=provider, tracing_disabled=True)

    cv_agent = Agent(
        name="Executive CV Writer",
        instructions=(
            "Create a polished, concise, ATS-friendly CV body in clean Markdown using only "
            "the supplied facts. The application renders the candidate name, role, contact "
            "details, photo, and profile links separately, so do not repeat them. Start with "
            "## Professional Summary, followed by ## Core Skills, ## Professional Experience, "
            "## Education, and ## Projects & Certifications when data exists. Add an "
            "## Additional Information section only when useful additional details were supplied. "
            "Use strong action verbs and quantified achievements only when supported by input. "
            "Use compact bullet points, never invent facts, and never output emojis, tables, "
            "code fences, placeholders, references, or commentary."
        ),
    )
    cover_agent = Agent(
        name="Executive Cover Letter Writer",
        instructions=(
            "Write a tailored, persuasive cover-letter body using only the supplied facts. "
            "The application renders the candidate header separately, so do not repeat contact "
            "details. Use a natural salutation, a compelling opening, two concise body paragraphs, "
            "and a confident closing signed with the candidate's name. Do not invent a company, "
            "hiring manager, metrics, or experience. Use clean Markdown without headings, emojis, "
            "code fences, placeholders, or commentary."
        ),
    )
    return cv_agent, cover_agent, run_config


def friendly_error_message(error: Exception) -> str:
    if isinstance(error, AuthenticationError):
        return "Your Gemini API key is invalid or expired. Update GEMINI_API_KEY in .env."
    if isinstance(error, RateLimitError):
        return "The Gemini API quota or rate limit was reached. Please retry shortly."
    if isinstance(error, APIConnectionError):
        return "Could not connect to Gemini. Check the internet/firewall connection and retry."
    if isinstance(error, APIStatusError):
        if error.status_code == 404:
            return f"The configured Gemini model '{GEMINI_MODEL}' is unavailable."
        return f"Gemini could not complete the request (HTTP {error.status_code}). Please retry."
    return "The documents could not be generated. Please review your inputs and retry."


def initialize_state():
    photo_processing_version = 3
    if st.session_state.get("photo_processing_version") != photo_processing_version:
        # Photos stored by the previous pipeline were already cropped. They cannot be
        # restored, so require one clean re-upload under the no-crop pipeline.
        st.session_state.profile_photo_bytes = None
        st.session_state.profile_photo_original_bytes = None
        st.session_state.profile_photo_digest = None
        st.session_state.photo_processing_version = photo_processing_version
    document_layout_version = 3
    if st.session_state.get("document_layout_version") != document_layout_version:
        had_previous_document = bool(st.session_state.get("generated"))
        st.session_state.generated = False
        st.session_state.document_layout_version = document_layout_version
        if had_previous_document:
            st.session_state.step = 1
    defaults = {
        "step": 1,
        "form_data": {},
        "generated": False,
        "profile_photo_bytes": None,
        "profile_photo_original_bytes": None,
        "profile_photo_digest": None,
        "photo_uploader_version": 0,
        "profile_photo_error": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def widget_key(field: str) -> str:
    return "field_" + re.sub(r"[^a-z0-9]+", "_", field.lower()).strip("_")


def prepare_field_state(fields):
    for field, _, _ in fields:
        key = widget_key(field)
        if key not in st.session_state:
            st.session_state[key] = st.session_state.form_data.get(field, "")


def render_field(field, field_type, prompt, required=False, height=120):
    display_names = {
        "Full Name": "Full Name",
        "Location": "Location / Address",
        "Portfolio / Website URL": "Portfolio or Personal Website",
        "Other URLs": "Other Professional URLs",
        "Projects / Certifications": "Projects, Certifications & Awards",
        "Additional Details / Notes": "Any Other Details or URLs",
    }
    display_name = display_names.get(field, field)
    label = f"{display_name} *" if required else display_name
    key = widget_key(field)
    if field_type == "textarea":
        st.text_area(
            label,
            key=key,
            placeholder=prompt,
            height=height,
            label_visibility="visible",
        )
    else:
        st.text_input(label, key=key, placeholder=prompt, label_visibility="visible")


def collect_fields(fields):
    for field, _, _ in fields:
        value = st.session_state.get(widget_key(field), "")
        st.session_state.form_data[field] = value.strip() if isinstance(value, str) else value


def missing_fields(names):
    return [name for name in names if not str(st.session_state.form_data.get(name, "")).strip()]


def normalize_url(value: str) -> str:
    value = value.strip()
    if not value:
        return ""
    if not re.match(r"^https?://", value, flags=re.IGNORECASE):
        value = f"https://{value}"
    parsed = urlparse(value)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc or "." not in parsed.netloc:
        raise ValueError("Enter a complete web address, for example https://example.com/profile")
    return value


def normalized_other_urls(value: str) -> list[str]:
    urls = []
    for item in re.split(r"[\n,]+", value):
        if item.strip():
            urls.append(normalize_url(item))
    return urls


def validate_and_normalize_personal_data():
    missing = missing_fields(["Full Name", "Email", "Phone", "Location"])
    if missing:
        return f"Please fill required fields: {', '.join(missing)}"
    email = st.session_state.form_data["Email"]
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        return "Please enter a valid email address."

    for field in ["LinkedIn URL", "GitHub URL", "Portfolio / Website URL"]:
        try:
            st.session_state.form_data[field] = normalize_url(st.session_state.form_data.get(field, ""))
        except ValueError as error:
            return f"{field}: {error}"
    try:
        other_urls = normalized_other_urls(st.session_state.form_data.get("Other URLs", ""))
        st.session_state.form_data["Other URLs"] = "\n".join(other_urls)
    except ValueError as error:
        return f"Other URLs: {error}"
    return None


def remove_profile_photo():
    st.session_state.profile_photo_bytes = None
    st.session_state.profile_photo_original_bytes = None
    st.session_state.profile_photo_digest = None
    st.session_state.profile_photo_error = None
    st.session_state.photo_uploader_version += 1
    for key in ["photo_edit_mode", "photo_crop_ratio", "photo_crop_zoom", "photo_crop_x", "photo_crop_y"]:
        st.session_state.pop(key, None)


def render_photo_editor():
    """Render an immediate, stateful photo preview and optional crop editor."""
    with st.container(border=True):
        st.markdown('<div class="photo-editor-title">Professional photo studio</div>', unsafe_allow_html=True)
        st.markdown(
            '<div class="photo-editor-subtitle">Upload once, preview immediately, then keep the complete image '
            "or create your own crop. The final preview is exactly what the CV receives.</div>",
            unsafe_allow_html=True,
        )
        uploader_key = f"profile_photo_upload_{st.session_state.photo_uploader_version}"
        uploaded = st.file_uploader(
            "Upload Profile Photo",
            type=["jpg", "jpeg", "png"],
            key=uploader_key,
            label_visibility="visible",
            help="Use a clear JPG or PNG image. Minimum 200 x 200 px; maximum 5 MB.",
        )

        if uploaded is not None:
            raw_bytes = uploaded.getvalue()
            digest = hashlib.sha256(raw_bytes).hexdigest()
            if digest != st.session_state.profile_photo_digest:
                try:
                    prepared = process_profile_photo(raw_bytes)
                    st.session_state.profile_photo_original_bytes = prepared
                    st.session_state.profile_photo_bytes = prepared
                    st.session_state.profile_photo_digest = digest
                    st.session_state.profile_photo_error = None
                    for key in [
                        "photo_edit_mode",
                        "photo_crop_ratio",
                        "photo_crop_zoom",
                        "photo_crop_x",
                        "photo_crop_y",
                    ]:
                        st.session_state.pop(key, None)
                except ValueError as error:
                    st.session_state.profile_photo_error = str(error)
                    st.session_state.profile_photo_original_bytes = None
                    st.session_state.profile_photo_bytes = None

        if st.session_state.profile_photo_error:
            st.error(st.session_state.profile_photo_error)
            return

        source_bytes = st.session_state.profile_photo_original_bytes
        if not source_bytes:
            st.info("Photo is optional. Upload an image to open the live preview and crop controls.")
            return

        editor_col, preview_col = st.columns([1.05, 0.95], gap="large")
        with editor_col:
            st.markdown("**Photo framing**")
            edit_mode = st.radio(
                "Choose how the photo should appear",
                ["Use complete photo", "Crop photo"],
                horizontal=True,
                key="photo_edit_mode",
            )
            if edit_mode == "Crop photo":
                ratio = st.selectbox(
                    "Crop frame",
                    ["Square (1:1)", "Portrait (4:5)", "Landscape (3:2)"],
                    key="photo_crop_ratio",
                )
                zoom = st.slider(
                    "Zoom",
                    min_value=1.0,
                    max_value=3.0,
                    value=1.0,
                    step=0.05,
                    key="photo_crop_zoom",
                )
                x_position = st.slider(
                    "Horizontal position",
                    min_value=0,
                    max_value=100,
                    value=50,
                    key="photo_crop_x",
                )
                y_position = st.slider(
                    "Vertical position",
                    min_value=0,
                    max_value=100,
                    value=50,
                    key="photo_crop_y",
                )
                st.session_state.profile_photo_bytes = crop_profile_photo(
                    source_bytes,
                    ratio,
                    zoom,
                    x_position,
                    y_position,
                )
                st.caption("Adjust the controls until the final preview looks exactly right.")
            else:
                st.session_state.profile_photo_bytes = source_bytes
                st.caption("The entire uploaded photo will be used without cropping.")

            if st.button("Remove photo", width="stretch"):
                remove_profile_photo()
                st.rerun()

        with preview_col:
            st.markdown('<span class="photo-status">FINAL CV PHOTO</span>', unsafe_allow_html=True)
            st.image(
                st.session_state.profile_photo_bytes,
                caption="Live preview - this exact framing is used in the PDF",
                width="stretch",
            )


def candidate_input_text():
    return "\n".join(
        f"{key}: {value}"
        for key, value in st.session_state.form_data.items()
        if str(value).strip()
    )


async def generate_documents(cv_agent, cover_agent, run_config, user_data, job_title):
    return await asyncio.gather(
        Runner.run(
            cv_agent,
            input=f"Create the professional CV body from this candidate data:\n\n{user_data}",
            run_config=run_config,
        ),
        Runner.run(
            cover_agent,
            input=f"Create a cover letter for the role '{job_title}' from this data:\n\n{user_data}",
            run_config=run_config,
        ),
    )


def render_progress():
    labels = {1: "Profile", 2: "Experience", 3: "Documents"}
    st.progress(st.session_state.step / 3, text=f"Step {st.session_state.step} of 3 - {labels[st.session_state.step]}")


def render_profile_sidebar():
    with st.sidebar:
        st.markdown("### Profile review")
        if st.session_state.profile_photo_bytes:
            st.image(st.session_state.profile_photo_bytes, width=150)
        else:
            st.info("Profile photo is optional.")
        data = st.session_state.form_data
        if data.get("Full Name"):
            st.markdown(f"**{data['Full Name']}**")
        if data.get("Email"):
            st.caption(data["Email"])
        st.caption("Your information stays in this browser session and is sent only for document generation.")


def render_personal_step():
    st.markdown('<div class="section-kicker">STEP 01 / PROFILE</div>', unsafe_allow_html=True)
    st.subheader("Build your professional identity")
    st.caption("Fields marked with * are required. Profile links and photo are optional.")
    prepare_field_state(PERSONAL_FIELDS)

    render_photo_editor()

    with st.form("personal_information_form"):
        details_left, details_right = st.columns(2, gap="large")
        with details_left:
            for field, field_type, prompt in PERSONAL_FIELDS[:2]:
                render_field(field, field_type, prompt, required=True)
        with details_right:
            for field, field_type, prompt in PERSONAL_FIELDS[2:4]:
                render_field(field, field_type, prompt, required=True)

        st.markdown("#### Professional presence")
        link_left, link_right = st.columns(2, gap="large")
        with link_left:
            for field, field_type, prompt in PERSONAL_FIELDS[4:6]:
                render_field(field, field_type, prompt)
        with link_right:
            for field, field_type, prompt in PERSONAL_FIELDS[6:]:
                render_field(field, field_type, prompt, height=92)

        next_clicked = st.form_submit_button(
            "Save profile & continue", type="primary", width="stretch"
        )

    if next_clicked:
        collect_fields(PERSONAL_FIELDS)
        validation_error = validate_and_normalize_personal_data()
        if validation_error:
            st.error(validation_error)
        elif st.session_state.profile_photo_error:
            st.error(st.session_state.profile_photo_error)
        else:
            st.session_state.step = 2
            st.rerun()


def render_professional_step():
    render_profile_sidebar()
    st.markdown('<div class="section-kicker">STEP 02 / EXPERIENCE</div>', unsafe_allow_html=True)
    st.subheader("Tell the story behind your experience")
    st.caption("Fields marked with * are required. Specific achievements create a stronger CV.")
    prepare_field_state(PROFESSIONAL_FIELDS)

    with st.form("professional_information_form"):
        render_field(*PROFESSIONAL_FIELDS[0], required=True)
        summary_col, skills_col = st.columns(2, gap="large")
        with summary_col:
            render_field(*PROFESSIONAL_FIELDS[1], height=150)
        with skills_col:
            render_field(*PROFESSIONAL_FIELDS[2], required=True, height=150)
        render_field(*PROFESSIONAL_FIELDS[3], required=True, height=190)
        lower_left, lower_right = st.columns(2, gap="large")
        with lower_left:
            render_field(*PROFESSIONAL_FIELDS[4], required=True, height=140)
        with lower_right:
            render_field(*PROFESSIONAL_FIELDS[5], height=140)

        st.markdown("#### Optional context")
        st.caption("Add anything the standard fields do not capture. The AI will use it only when relevant.")
        render_field(*PROFESSIONAL_FIELDS[6], height=130)

        left, right = st.columns([0.35, 0.65])
        with left:
            back_clicked = st.form_submit_button("Back", width="stretch")
        with right:
            generate_clicked = st.form_submit_button(
                "Generate CV & cover letter", type="primary", width="stretch"
            )

    if back_clicked:
        collect_fields(PROFESSIONAL_FIELDS)
        st.session_state.step = 1
        st.rerun()

    if generate_clicked:
        collect_fields(PROFESSIONAL_FIELDS)
        required = ["Target Job Title", "Key Skills", "Work Experience", "Education"]
        missing = missing_fields(required)
        if missing:
            st.error(f"Please fill required fields: {', '.join(missing)}")
            return

        with st.spinner("Writing and designing your documents..."):
            try:
                cv_agent, cover_agent, run_config = initialize_agents()
                cv_result, cover_result = asyncio.run(
                    generate_documents(
                        cv_agent,
                        cover_agent,
                        run_config,
                        candidate_input_text(),
                        st.session_state.form_data["Target Job Title"],
                    )
                )
                st.session_state.cv_markdown = cv_result.final_output
                st.session_state.cover_markdown = cover_result.final_output
                safe_name = re.sub(
                    r"[^A-Za-z0-9_-]+", "_", st.session_state.form_data["Full Name"]
                ).strip("_") or "Candidate"
                st.session_state.safe_name = safe_name
                st.session_state.cv_pdf = create_cv_pdf(
                    st.session_state.cv_markdown,
                    st.session_state.form_data,
                    st.session_state.profile_photo_bytes,
                )
                st.session_state.cover_pdf = create_cover_letter_pdf(
                    st.session_state.cover_markdown,
                    st.session_state.form_data,
                )
                st.session_state.generated = True
                st.session_state.step = 3
                st.rerun()
            except Exception as error:
                st.error(friendly_error_message(error))


def render_candidate_header():
    data = st.session_state.form_data
    with st.container(border=True):
        photo_col, identity_col = st.columns([0.2, 0.8], vertical_alignment="center")
        with photo_col:
            if st.session_state.profile_photo_bytes:
                st.image(st.session_state.profile_photo_bytes, width=135)
            else:
                st.markdown("### CV")
        with identity_col:
            st.title(data.get("Full Name", "Candidate"))
            st.markdown(f"#### {data.get('Target Job Title', 'Professional')}")
            st.caption(" | ".join(x for x in [data.get("Email"), data.get("Phone"), data.get("Location")] if x))

            links = [
                ("LinkedIn", data.get("LinkedIn URL")),
                ("GitHub", data.get("GitHub URL")),
                ("Portfolio", data.get("Portfolio / Website URL")),
            ]
            links.extend(
                (f"Profile {index}", url)
                for index, url in enumerate(
                    normalized_other_urls(data.get("Other URLs", "")), start=1
                )
            )
            available_links = [(label, url) for label, url in links if url]
            if available_links:
                columns = st.columns(min(len(available_links), 4))
                for column, (label, url) in zip(columns, available_links):
                    with column:
                        st.link_button(label, url, width="stretch")
                if len(available_links) > 4:
                    st.caption(
                        "More profiles: "
                        + " · ".join(
                            f"[{label}]({url})" for label, url in available_links[4:]
                        )
                    )


def render_results_step():
    st.markdown('<div class="section-kicker">STEP 03 / READY</div>', unsafe_allow_html=True)
    st.success("Your tailored documents are ready.")
    render_candidate_header()

    cv_tab, cover_tab = st.tabs(["CV preview", "Cover letter preview"])
    with cv_tab:
        with st.container(border=True):
            st.markdown(st.session_state.cv_markdown)
    with cover_tab:
        with st.container(border=True):
            st.markdown(st.session_state.cover_markdown)

    st.markdown("### Download documents")
    left, right = st.columns(2, gap="large")
    with left:
        with st.container(border=True):
            st.markdown("**Professional CV**")
            st.caption("ATS-friendly content with a designed header and optional profile photo.")
            st.download_button(
                "Download CV as PDF",
                st.session_state.cv_pdf,
                file_name=f"{st.session_state.safe_name}_CV.pdf",
                mime="application/pdf",
                type="primary",
                width="stretch",
            )
    with right:
        with st.container(border=True):
            st.markdown("**Tailored cover letter**")
            st.caption("A polished letter aligned with your target role and experience.")
            st.download_button(
                "Download cover letter as PDF",
                st.session_state.cover_pdf,
                file_name=f"{st.session_state.safe_name}_Cover_Letter.pdf",
                mime="application/pdf",
                width="stretch",
            )

    action_left, action_right = st.columns(2)
    with action_left:
        if st.button("Edit information", width="stretch"):
            st.session_state.step = 2
            st.rerun()
    with action_right:
        if st.button("Start a new application", width="stretch"):
            for key in list(st.session_state.keys()):
                del st.session_state[key]
            st.rerun()


def main():
    st.set_page_config(
        page_title="CareerCanvas - AI CV Studio",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.markdown(APP_CSS, unsafe_allow_html=True)
    st.markdown(
        """
        <div class="career-hero">
            <div class="career-kicker">CAREERCANVAS / AI DOCUMENT STUDIO</div>
            <h1>Present your best professional story.</h1>
            <p>Create a tailored CV and cover letter with a polished profile, professional links,
            optional headshot, and presentation-ready PDF design.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    initialize_state()
    render_progress()

    if st.session_state.step == 1:
        render_personal_step()
    elif st.session_state.step == 2:
        render_professional_step()
    elif st.session_state.step == 3 and st.session_state.generated:
        render_results_step()
    else:
        st.session_state.step = 1
        st.rerun()


if __name__ == "__main__":
    main()
