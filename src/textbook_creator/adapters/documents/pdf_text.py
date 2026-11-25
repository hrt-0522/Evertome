"""PDF から、ページごとの文字を取り出す（pypdf。#71）。

エージェントの Read で PDF を開くと、ページを画像にする道具（poppler）が要り、Mac に入って
いないと読めない。そこで、置かれたときにプログラムが文字にして渡す。
文字は NFKC でそろえる（日本語の PDF では「月」が康熙部首の「⽉」で出るなど、見た目が同じ
別の文字になることがあるため）。
"""

import unicodedata
from pathlib import Path


class PdfReadError(Exception):
    """PDF を開けなかった（壊れている、パスワードがかかっている など）。"""


def pdf_pages_text(path: Path) -> list[str]:
    """ページごとの文字（文字のないページは空の文字列）。開けなければ PdfReadError。"""
    from pypdf import PdfReader
    from pypdf.errors import PyPdfError

    try:
        reader = PdfReader(path)
        if reader.is_encrypted:
            raise PdfReadError("パスワードがかかっています")
        pages = [page.extract_text() or "" for page in reader.pages]
    except PdfReadError:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, OSError) as error:
        raise PdfReadError(str(error) or type(error).__name__) from error
    return [unicodedata.normalize("NFKC", text).strip() for text in pages]
