from io import BytesIO
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFont

from team_finder.constants import AVATAR_ANCHOR, AVATAR_FONT_SCALE, AVATAR_SIZE


def create_avatar(name):
    image = Image.new("RGB", AVATAR_SIZE, color="lightblue")

    font_path = (
        settings.BASE_DIR /
        "static" /
        "fonts" / "Neue_Haas_Grotesk_Display_Pro_75_Bold.otf"
    )
    font_size = max(1, int(min(AVATAR_SIZE) * AVATAR_FONT_SCALE))
    font = ImageFont.truetype(str(font_path), size=font_size)
    letter = name.strip()[:1].upper()

    ImageDraw.Draw(image).text(
        AVATAR_ANCHOR,
        letter,
        font=font,
        fill="SteelBlue",
        anchor="mm",
    )

    with BytesIO() as buffer:
        image.save(buffer, format="PNG")
        return ContentFile(
            buffer.getvalue(),
            name=f"avatar_{uuid4().hex}.png",
        )
