import os
import uuid
import asyncio
import logging
from pathlib import Path

DOWNLOADS_DIR = Path("downloads")
OUTPUT_DIR = Path("output")
MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE_MB", 50)) * 1024 * 1024

os.makedirs(DOWNLOADS_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)


def temp_path(ext: str = ".tmp") -> str:
    return str(DOWNLOADS_DIR / f"{uuid.uuid4().hex}{ext}")


def output_path(ext: str = ".pdf") -> str:
    return str(OUTPUT_DIR / f"{uuid.uuid4().hex}{ext}")


async def download_file(context, file_id: str, ext: str = ".tmp") -> str | None:
    try:
        file = await context.bot.get_file(file_id)
        dest = temp_path(ext)
        await file.download_to_drive(dest)
        if not Path(dest).exists():
            return None
        return dest
    except Exception as e:
        print(f"[download_file] Error: {e}")
        return None


def cleanup(paths: list[str]):
    for p in paths:
        try:
            if p and Path(p).is_file():
                Path(p).unlink()
        except Exception:
            pass


def format_size(size: int) -> str:
    if size < 1024:
        return f"{size} B"
    if size < 1024**2:
        return f"{size/1024:.1f} KB"
    return f"{size/1024**2:.1f} MB"


async def schedule_cleanup(paths: list[str], delay: int = 300):
    await asyncio.sleep(delay)
    cleanup(paths)
    logging.info(f"Auto-cleaned {len(paths)} file(s) after {delay}s")
