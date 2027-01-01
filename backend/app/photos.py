import base64
from io import BytesIO

from fastapi import APIRouter, HTTPException, Response
from PIL import Image, ImageOps
from pydantic import Field

from . import responses as out
from .common import DB, Body, check

router = APIRouter()


class Photo(Body):
    content: str = Field(max_length=1400000, min_length=4)


@router.put("/me/photo", response_model=out.Saved)
def save_photo(data: Photo, db: DB):
    try:
        raw = base64.b64decode(data.content, validate=True)
        with Image.open(BytesIO(raw), formats=["JPEG", "PNG"]) as image:
            check(
                image.width * image.height <= 4000000 and not getattr(image, "is_animated", False),
                422,
                "invalid_photo",
            )
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.thumbnail((512, 512))
            clean.info.clear()
            output = BytesIO()
            clean.save(output, format="JPEG", quality=85)
    except (OSError, ValueError, Image.DecompressionBombError, SyntaxError) as exc:
        raise HTTPException(422, "invalid_photo") from exc
    db.run(
        "INSERT INTO avatars VALUES(?,?) ON CONFLICT(user_id) DO UPDATE SET jpeg=excluded.jpeg",
        db.uid,
        output.getvalue(),
    )
    db.audit("photo.saved")
    return {"saved": True}


@router.get(
    "/me/photo",
    response_class=Response,
    responses={
        200: {"content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def read_photo(db: DB):
    row = db.one("SELECT jpeg FROM avatars WHERE user_id=?", db.uid)
    check(row, 404, "not_found")
    return Response(content=row.jpeg, media_type="image/jpeg")


@router.delete("/me/photo", response_model=out.Deleted)
def delete_photo(db: DB):
    db.run("DELETE FROM avatars WHERE user_id=?", db.uid)
    db.audit("photo.deleted")
    return {"deleted": True}
