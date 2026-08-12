import html
import re
from io import BytesIO
from pathlib import Path

from PIL import Image as PILImage
from PIL import ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


NAVY = colors.HexColor("#0F172A")
SLATE = colors.HexColor("#334155")
MUTED = colors.HexColor("#64748B")
TEAL = colors.HexColor("#0F766E")
TEAL_LIGHT = colors.HexColor("#CCFBF1")
PAPER = colors.HexColor("#F8FAFC")
WHITE = colors.white


def _register_fonts():
    candidates = [
        (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf")),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
    ]
    for regular, bold in candidates:
        if regular.is_file() and bold.is_file():
            try:
                pdfmetrics.registerFont(TTFont("CVSans", str(regular)))
                pdfmetrics.registerFont(TTFont("CVSans-Bold", str(bold)))
                return "CVSans", "CVSans-Bold"
            except Exception:
                continue
    return "Helvetica", "Helvetica-Bold"


FONT_REGULAR, FONT_BOLD = _register_fonts()


def process_profile_photo(file_data: bytes) -> bytes:
    """Validate and orient a photo while preserving its complete original composition."""
    if not file_data:
        raise ValueError("The uploaded photo is empty.")
    if len(file_data) > 5 * 1024 * 1024:
        raise ValueError("Profile photo must be smaller than 5 MB.")

    try:
        with PILImage.open(BytesIO(file_data)) as source:
            image = ImageOps.exif_transpose(source)
            if image.mode in {"RGBA", "LA"}:
                rgba = image.convert("RGBA")
                background = PILImage.new("RGBA", rgba.size, "white")
                background.alpha_composite(rgba)
                image = background.convert("RGB")
            else:
                image = image.convert("RGB")
    except Exception as error:
        raise ValueError("Please upload a valid JPG or PNG image.") from error

    if image.width < 200 or image.height < 200:
        raise ValueError("Profile photo must be at least 200 x 200 pixels.")

    # Resize only when necessary. thumbnail() preserves the original aspect ratio
    # and never crops any part of the user's image.
    image.thumbnail((1600, 1600), PILImage.Resampling.LANCZOS)
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return output.getvalue()


def crop_profile_photo(
    source_bytes: bytes,
    aspect_ratio: str,
    zoom: float = 1.0,
    horizontal_position: int = 50,
    vertical_position: int = 50,
) -> bytes:
    """Create the exact crop selected in the UI without stretching the image."""
    ratios = {"Square (1:1)": 1.0, "Portrait (4:5)": 4 / 5, "Landscape (3:2)": 3 / 2}
    if aspect_ratio not in ratios:
        raise ValueError("Unsupported crop aspect ratio.")

    with PILImage.open(BytesIO(source_bytes)) as source:
        image = source.convert("RGB")
    width, height = image.size
    target_ratio = ratios[aspect_ratio]
    image_ratio = width / height

    if image_ratio >= target_ratio:
        base_height = float(height)
        base_width = base_height * target_ratio
    else:
        base_width = float(width)
        base_height = base_width / target_ratio

    safe_zoom = max(1.0, min(float(zoom), 3.0))
    crop_width = max(1.0, base_width / safe_zoom)
    crop_height = max(1.0, base_height / safe_zoom)
    max_left = max(0.0, width - crop_width)
    max_top = max(0.0, height - crop_height)
    left = max_left * max(0, min(horizontal_position, 100)) / 100
    top = max_top * max(0, min(vertical_position, 100)) / 100

    box = (
        round(left),
        round(top),
        round(left + crop_width),
        round(top + crop_height),
    )
    cropped = image.crop(box)
    cropped.thumbnail((1600, 1600), PILImage.Resampling.LANCZOS)
    output = BytesIO()
    cropped.save(output, format="PNG", optimize=True)
    return output.getvalue()


def _inline_markdown(text: str) -> str:
    value = html.escape(text.strip())
    value = re.sub(
        r"\[([^\]]+)\]\((https?://[^)]+)\)",
        r'<link href="\2" color="#0F766E">\1</link>',
        value,
    )
    value = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", value)
    value = re.sub(r"__(.+?)__", r"<b>\1</b>", value)
    value = re.sub(r"\*(.+?)\*", r"<i>\1</i>", value)
    value = value.replace("`", "")
    return value


def _styles():
    base = getSampleStyleSheet()
    return {
        "name": ParagraphStyle(
            "CVName",
            parent=base["Title"],
            fontName=FONT_BOLD,
            fontSize=24,
            leading=28,
            textColor=WHITE,
            alignment=TA_LEFT,
            spaceAfter=3,
        ),
        "role": ParagraphStyle(
            "CVRole",
            parent=base["Normal"],
            fontName=FONT_REGULAR,
            fontSize=11,
            leading=14,
            textColor=colors.HexColor("#99F6E4"),
        ),
        "contact": ParagraphStyle(
            "CVContact",
            parent=base["Normal"],
            fontName=FONT_REGULAR,
            fontSize=8.5,
            leading=12,
            textColor=colors.HexColor("#E2E8F0"),
        ),
        "section": ParagraphStyle(
            "CVSection",
            parent=base["Heading2"],
            fontName=FONT_BOLD,
            fontSize=11.5,
            leading=14,
            textColor=NAVY,
            spaceBefore=10,
            spaceAfter=5,
            keepWithNext=True,
        ),
        "body": ParagraphStyle(
            "CVBody",
            parent=base["BodyText"],
            fontName=FONT_REGULAR,
            fontSize=9.4,
            leading=13.5,
            textColor=SLATE,
            spaceAfter=5,
        ),
        "bullet": ParagraphStyle(
            "CVBullet",
            parent=base["BodyText"],
            fontName=FONT_REGULAR,
            fontSize=9.2,
            leading=13,
            leftIndent=11,
            firstLineIndent=-7,
            bulletIndent=2,
            textColor=SLATE,
            spaceAfter=3,
        ),
        "small": ParagraphStyle(
            "CVSmall",
            parent=base["BodyText"],
            fontName=FONT_REGULAR,
            fontSize=8,
            leading=10,
            textColor=MUTED,
        ),
    }


def _contact_markup(data: dict) -> str:
    lines = []
    basics = [data.get("Email"), data.get("Phone"), data.get("Location")]
    if any(basics):
        lines.append(" &nbsp; | &nbsp; ".join(html.escape(x) for x in basics if x))

    links = [
        ("LinkedIn", data.get("LinkedIn URL")),
        ("GitHub", data.get("GitHub URL")),
        ("Portfolio", data.get("Portfolio / Website URL")),
    ]
    link_markup = [
        f'<link href="{html.escape(url)}" color="#99F6E4">{label}</link>'
        for label, url in links
        if url
    ]
    if link_markup:
        lines.append(" &nbsp; | &nbsp; ".join(link_markup))
    other_urls = [
        item.strip()
        for item in re.split(r"[\n,]+", data.get("Other URLs", ""))
        if item.strip()
    ]
    if other_urls:
        other_markup = [
            f'<link href="{html.escape(url)}" color="#99F6E4">Profile {index}</link>'
            for index, url in enumerate(other_urls, start=1)
        ]
        lines.append(" &nbsp; | &nbsp; ".join(other_markup))
    return "<br/>".join(lines)


def _profile_header(data: dict, styles: dict, photo_bytes: bytes | None, include_photo: bool):
    name = html.escape(data.get("Full Name") or "Candidate")
    role = html.escape(data.get("Target Job Title") or "Professional")
    text = [
        Paragraph(name, styles["name"]),
        Paragraph(role, styles["role"]),
        Spacer(1, 4),
        Paragraph(_contact_markup(data), styles["contact"]),
    ]

    if include_photo and photo_bytes:
        with PILImage.open(BytesIO(photo_bytes)) as source:
            source_width, source_height = source.size
        max_width, max_height = 29 * mm, 31 * mm
        scale = min(max_width / source_width, max_height / source_height)
        photo = Image(
            BytesIO(photo_bytes),
            width=source_width * scale,
            height=source_height * scale,
        )
        photo.hAlign = "CENTER"
        table = Table([[photo, text]], colWidths=[36 * mm, 131 * mm])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (0, 0), 8 * mm),
                    ("RIGHTPADDING", (0, 0), (0, 0), 0),
                    ("LEFTPADDING", (1, 0), (1, 0), 2 * mm),
                    ("RIGHTPADDING", (1, 0), (1, 0), 8 * mm),
                    ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
                ]
            )
        )
    else:
        table = Table([[text]], colWidths=[167 * mm])
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), NAVY),
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 9 * mm),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 9 * mm),
                    ("TOPPADDING", (0, 0), (-1, -1), 4 * mm),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4 * mm),
                ]
            )
        )
    return table


def _markdown_flowables(content: str, styles: dict):
    story = []
    for raw_line in content.replace("```markdown", "").replace("```", "").splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 2.5 * mm))
            continue
        if line in {"---", "***"}:
            story.append(HRFlowable(width="100%", thickness=0.6, color=colors.HexColor("#CBD5E1")))
            continue
        if line.startswith("#"):
            heading = line.lstrip("#").strip()
            story.append(
                Paragraph(f"<u>{_inline_markdown(heading.upper())}</u>", styles["section"])
            )
            continue
        bullet_match = re.match(r"^(?:[-*+] |\d+[.)]\s+)(.*)$", line)
        if bullet_match:
            story.append(
                Paragraph(f"• {_inline_markdown(bullet_match.group(1))}", styles["bullet"])
            )
        else:
            story.append(Paragraph(_inline_markdown(line), styles["body"]))
    return story


def _footer(canvas, document, candidate_name: str):
    canvas.saveState()
    width, _ = A4
    canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
    canvas.setLineWidth(0.5)
    canvas.line(21 * mm, 14 * mm, width - 21 * mm, 14 * mm)
    canvas.setFont(FONT_REGULAR, 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(21 * mm, 9.5 * mm, candidate_name)
    canvas.drawRightString(width - 21 * mm, 9.5 * mm, f"Page {document.page}")
    canvas.restoreState()


def create_cv_pdf(content: str, data: dict, photo_bytes: bytes | None = None) -> bytes:
    buffer = BytesIO()
    styles = _styles()
    name = data.get("Full Name") or "Candidate"
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=21 * mm,
        leftMargin=21 * mm,
        topMargin=16 * mm,
        bottomMargin=20 * mm,
        title=f"{name} - CV",
        author=name,
        subject="Professional CV",
    )
    story = [
        _profile_header(data, styles, photo_bytes, include_photo=True),
        Spacer(1, 5 * mm),
        *_markdown_flowables(content, styles),
    ]
    document.build(
        story,
        onFirstPage=lambda canvas, doc: _footer(canvas, doc, name),
        onLaterPages=lambda canvas, doc: _footer(canvas, doc, name),
    )
    return buffer.getvalue()


def create_cover_letter_pdf(content: str, data: dict) -> bytes:
    buffer = BytesIO()
    styles = _styles()
    name = data.get("Full Name") or "Candidate"
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=24 * mm,
        leftMargin=24 * mm,
        topMargin=17 * mm,
        bottomMargin=20 * mm,
        title=f"{name} - Cover Letter",
        author=name,
        subject="Professional Cover Letter",
    )
    story = [
        _profile_header(data, styles, None, include_photo=False),
        Spacer(1, 9 * mm),
        *_markdown_flowables(content, styles),
    ]
    document.build(
        story,
        onFirstPage=lambda canvas, doc: _footer(canvas, doc, name),
        onLaterPages=lambda canvas, doc: _footer(canvas, doc, name),
    )
    return buffer.getvalue()
