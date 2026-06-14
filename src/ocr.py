import os
from PIL import Image
import fitz
from . import utils

OCR_LANG = os.getenv("OCR_LANG", "eng+ind")


async def pdf_ocr(input_path: str, output_path: str) -> str | None:
    try:
        import pytesseract

        doc = fitz.open(input_path)
        new_doc = fitz.open()

        for page_num in range(len(doc)):
            page = doc[page_num]
            pix = page.get_pixmap(dpi=300)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

            text = pytesseract.image_to_string(img, lang=OCR_LANG)

            new_page = new_doc.new_page(width=page.rect.width, height=page.rect.height)
            new_page.insert_image(new_page.rect, pixmap=pix)

            rects = pytesseract.image_to_data(img, lang=OCR_LANG, output_type=pytesseract.Output.DICT)
            for i in range(len(rects["text"])):
                if rects["text"][i].strip():
                    x, y, w, h = (
                        rects["left"][i],
                        rects["top"][i],
                        rects["width"][i],
                        rects["height"][i],
                    )
                    scale_x = page.rect.width / pix.width
                    scale_y = page.rect.height / pix.height
                    r = fitz.Rect(x * scale_x, y * scale_y, (x + w) * scale_x, (y + h) * scale_y)
                    new_page.insert_text(
                        r.tl,
                        rects["text"][i],
                        fontsize=h * scale_y * 0.8,
                        color=(0, 0, 0),
                    )

        doc.close()
        new_doc.save(output_path)
        new_doc.close()
        return output_path
    except ImportError:
        return None
    except Exception as e:
        print(f"OCR error: {e}")
        return None


async def image_ocr(input_path: str, output_path: str) -> str | None:
    try:
        import pytesseract

        img = Image.open(input_path)
        if img.mode in ("RGBA", "P"):
            img = img.convert("RGB")

        text = pytesseract.image_to_string(img, lang=OCR_LANG)

        import img2pdf

        with open(output_path, "wb") as f:
            f.write(img2pdf.convert(input_path))

        doc = fitz.open(output_path)
        page = doc[0]
        page.insert_text((50, 50), text, fontsize=12, color=(0, 0, 0))
        doc.save(output_path)
        doc.close()
        return output_path
    except ImportError:
        return None
    except Exception as e:
        print(f"ImageOCR error: {e}")
        return None
