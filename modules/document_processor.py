from io import BytesIO
import os
from pathlib import Path
from zipfile import ZipFile

import fitz
from PIL import Image, ImageOps, UnidentifiedImageError
import pytesseract

from modules.text_chunker import TextChunker


if os.name == "nt" and not os.getenv("TESSERACT_CMD"):
    default_tesseract = (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
        / "Tesseract-OCR"
        / "tesseract.exe"
    )
    if default_tesseract.is_file():
        pytesseract.pytesseract.tesseract_cmd = str(default_tesseract)
elif os.getenv("TESSERACT_CMD"):
    pytesseract.pytesseract.tesseract_cmd = os.environ["TESSERACT_CMD"]


MAX_FILE_BYTES = 20 * 1024 * 1024
MAX_DOCX_EXPANDED_BYTES = 100 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


class DocumentProcessor:
    def __init__(self, language: str = "English"):
        self.language = "Urdu" if language in {"Urdu", "اردو"} else language
        if self.language not in {"English", "Urdu", "Roman Urdu"}:
            self.language = "English"
        self._available_ocr_languages = None

    def process(self, source_name: str, source_bytes: bytes) -> dict:
        if not source_bytes:
            raise ValueError("The uploaded document is empty.")
        if len(source_bytes) > MAX_FILE_BYTES:
            raise ValueError("The document exceeds the 20 MB upload limit.")

        extension = Path(source_name).suffix.lower()
        if extension == ".pdf":
            return self._process_pdf(source_name, source_bytes)
        if extension == ".docx":
            return self._process_docx(source_name, source_bytes)
        if extension == ".doc":
            raise ValueError(
                "Legacy .doc files are not supported. Convert the file to .docx "
                "using Microsoft Word or LibreOffice, or export it as a PDF."
            )
        if extension in IMAGE_EXTENSIONS:
            return self._process_image(source_name, source_bytes)
        raise ValueError(
            "Unsupported document type. Use PDF, DOCX, PNG, JPG, JPEG, or WEBP."
        )

    def _process_pdf(self, source_name: str, source_bytes: bytes) -> dict:
        if not source_bytes.startswith(b"%PDF"):
            raise ValueError("The selected file is not a valid PDF.")

        try:
            pdf = fitz.open(stream=source_bytes, filetype="pdf")
            page_count = pdf.page_count
            if getattr(pdf, "is_encrypted", False):
                pdf.close()
                raise ValueError("This PDF is password protected.")
            page_results = []
            full_parts = []
            used_ocr = False
            try:
                for page_number, page in enumerate(pdf, start=1):
                    text = page.get_text("text").strip()
                    if not text and page.get_images(full=True):
                        text = self._ocr_pdf_page(page)
                        used_ocr = True
                    if text:
                        page_results.append({"page": page_number, "text": text})
                        full_parts.append(text)
                metadata = pdf.metadata or {}
            finally:
                pdf.close()
            extraction_backend = (
                f"PyMuPDF + {self._ocr_backend_name()}" if used_ocr else "PyMuPDF"
            )
        except Exception as exc:
            if str(exc).casefold().startswith("ocr "):
                raise
            if "password protected" in str(exc).lower():
                raise
            try:
                from pypdf import PdfReader

                reader = PdfReader(BytesIO(source_bytes))
                if reader.is_encrypted:
                    raise ValueError("This PDF is password protected.")
                page_count = len(reader.pages)
                page_results = []
                full_parts = []
                for page_number, page in enumerate(reader.pages, start=1):
                    text = (page.extract_text() or "").strip()
                    if text:
                        page_results.append({"page": page_number, "text": text})
                        full_parts.append(text)
                metadata = dict(reader.metadata or {})
                extraction_backend = "pypdf"
            except ValueError:
                raise
            except Exception as fallback_error:
                raise ValueError(
                    "The PDF could not be opened or may be damaged."
                ) from fallback_error

        full_text = "\n\n".join(full_parts)
        if not full_text:
            raise ValueError(
                "No readable text was found. This PDF may be blank, scanned with "
                "unreadable text, or contain no extractable text."
            )

        title = source_name.rsplit(".", 1)[0].replace("_", " ").strip() or source_name
        pdf_title = metadata.get("title") if isinstance(metadata, dict) else None
        if pdf_title:
            title = str(pdf_title).strip() or title
        return self._build_document(
            source_name,
            title,
            page_results,
            full_text,
            page_count=page_count,
            metadata={
                "title": metadata.get("title") if isinstance(metadata, dict) else None,
                "author": metadata.get("author") if isinstance(metadata, dict) else None,
                "subject": metadata.get("subject") if isinstance(metadata, dict) else None,
            },
            extraction_backend=extraction_backend,
        )

    def _process_docx(self, source_name: str, source_bytes: bytes) -> dict:
        from docx import Document

        try:
            with ZipFile(BytesIO(source_bytes)) as archive:
                members = archive.infolist()
                expanded_size = sum(item.file_size for item in members)
                if len(members) > 5000 or expanded_size > MAX_DOCX_EXPANDED_BYTES:
                    raise ValueError(
                        "The Word document expands beyond the supported size limit."
                    )
            word_document = Document(BytesIO(source_bytes))
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError(
                "The Word document could not be opened. Check that it is a valid DOCX file."
            ) from exc

        references = []
        full_parts = []
        for paragraph_number, paragraph in enumerate(word_document.paragraphs, start=1):
            text = paragraph.text.strip()
            if text:
                references.append(
                    {
                        "reference_type": "Paragraph",
                        "reference_value": paragraph_number,
                        "text": text,
                    }
                )
                full_parts.append(text)
        for table_number, table in enumerate(word_document.tables, start=1):
            for row_number, row in enumerate(table.rows, start=1):
                text = " | ".join(cell.text.strip() for cell in row.cells).strip(" |")
                if text:
                    references.append(
                        {
                            "reference_type": "Table row",
                            "reference_value": f"{table_number}, row {row_number}",
                            "text": text,
                        }
                    )
                    full_parts.append(text)

        full_text = "\n\n".join(full_parts)
        if not full_text:
            raise ValueError("No readable text was found in the Word document.")
        properties = word_document.core_properties
        title = (properties.title or "").strip() or Path(source_name).stem
        return self._build_document(
            source_name,
            title,
            references,
            full_text,
            page_count=None,
            metadata={
                "title": properties.title or None,
                "author": properties.author or None,
                "subject": properties.subject or None,
            },
            extraction_backend="python-docx",
        )

    def _available_languages(self) -> set[str]:
        if self._available_ocr_languages is not None:
            return self._available_ocr_languages
        try:
            self._available_ocr_languages = set(
                pytesseract.get_languages(config="")
            )
        except pytesseract.TesseractNotFoundError as exc:
            raise RuntimeError(
                "OCR is unavailable. Install Tesseract OCR and the required language data."
            ) from exc
        except pytesseract.TesseractError as exc:
            raise RuntimeError(
                "OCR is unavailable. Check the Tesseract installation and language data."
            ) from exc
        return self._available_ocr_languages

    def _ocr_language(self) -> str:
        available = self._available_languages()
        if self.language == "Urdu":
            if "urd" not in available:
                raise RuntimeError(
                    "OCR language data for Urdu is unavailable. Install Tesseract's "
                    "urd.traineddata file."
                )
            return "urd+eng" if "eng" in available else "urd"
        if "eng" not in available:
            raise RuntimeError(
                "OCR is unavailable because Tesseract English language data is missing."
            )
        return "eng"

    def _run_ocr(self, image: Image.Image) -> str:
        language = self._ocr_language()
        try:
            return pytesseract.image_to_string(
                image.convert("RGB"),
                lang=language,
            ).strip()
        except pytesseract.TesseractNotFoundError as exc:
            raise RuntimeError(
                "OCR is unavailable. Install Tesseract OCR and the required language data."
            ) from exc
        except pytesseract.TesseractError as exc:
            raise RuntimeError("OCR processing failed for this document.") from exc

    def _ocr_pdf_page(self, page) -> str:
        dpi = 200
        estimated_pixels = (
            page.rect.width
            * dpi
            / 72
            * page.rect.height
            * dpi
            / 72
        )
        if estimated_pixels > MAX_IMAGE_PIXELS:
            raise RuntimeError(
                "OCR cannot process a PDF page larger than the supported pixel limit."
            )
        pixmap = page.get_pixmap(dpi=dpi, alpha=False)
        image = Image.open(BytesIO(pixmap.tobytes("png")))
        return self._run_ocr(image)

    def _ocr_backend_name(self) -> str:
        if self.language == "Urdu":
            return "Tesseract OCR (Urdu)"
        if self.language == "Roman Urdu":
            return "Tesseract OCR (English for Roman Urdu)"
        return "Tesseract OCR (English)"

    def _process_image(self, source_name: str, source_bytes: bytes) -> dict:
        try:
            image = Image.open(BytesIO(source_bytes))
            image.verify()
            image = ImageOps.exif_transpose(Image.open(BytesIO(source_bytes)))
        except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as exc:
            raise ValueError("The image could not be opened or is damaged.") from exc

        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise ValueError("The image exceeds the supported pixel limit.")
        text = self._run_ocr(image)

        if not text:
            raise ValueError(
                "OCR found no readable text in this image. Try a clearer image."
            )
        return self._build_document(
            source_name,
            Path(source_name).stem,
            [{"reference_type": "Image", "reference_value": 1, "text": text}],
            text,
            page_count=None,
            metadata={"title": None, "author": None, "subject": None},
            extraction_backend=self._ocr_backend_name(),
        )

    @staticmethod
    def _build_document(
        source_name: str,
        title: str,
        references: list[dict],
        full_text: str,
        page_count: int | None,
        metadata: dict,
        extraction_backend: str,
    ) -> dict:
        chunks = TextChunker().chunk(source_name, references)
        reference_count = len(
            {
                (chunk["reference_type"], chunk["reference_value"])
                for chunk in chunks
            }
        )
        return {
            "title": title,
            "source_name": source_name,
            "page_count": page_count,
            "reference_count": reference_count,
            "character_count": len(full_text),
            "full_text": full_text,
            "chunks": chunks,
            "metadata": metadata,
            "extraction_backend": extraction_backend,
        }
