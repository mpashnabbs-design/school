from __future__ import annotations

from pathlib import Path


def extract_text_from_pdf(file_path: str | Path) -> str:
    import fitz  # PyMuPDF

    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(str(path))

    chunks: list[str] = []
    with fitz.open(path) as doc:
        for page in doc:
            text = page.get_text('text')
            if text.strip():
                chunks.append(text.strip())
    return '\n\n'.join(chunks)
