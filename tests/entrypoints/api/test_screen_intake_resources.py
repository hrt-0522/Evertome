"""要件定義の画面で資料を置く・外す（#71）。ファイルを選ぶのと、ドラッグ＆ドロップの両方。"""

import base64

from pdf_fixtures import make_pdf

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_place_files_by_choosing_and_by_dropping_then_remove_one(page, server, library, tmp_path):
    book = library.create("本", simulate=True)
    guide = tmp_path / "試験ガイド.pdf"
    guide.write_bytes(make_pdf(["Exam Guide Version 1.1", "Domain 2"]))
    page.goto(f"{server.url}/books/{book.id}/requirements")

    # ファイルを選ぶ
    with page.expect_file_chooser() as chooser:
        page.get_by_role("button", name="ファイルを選ぶ").click()
    chooser.value.set_files(str(guide))
    page.get_by_text("PDF・2 ページを文字に起こしました").first.wait_for()
    page.get_by_text("資料を置きました：試験ガイド.pdf").wait_for()

    # ドラッグ＆ドロップ（ブラウザの中で File を作って、資料の枠に落とす）
    docx = base64.b64encode(b"PK\x03\x04\x00\x00").decode()
    transfer = page.evaluate_handle(
        """(data) => {
            const bytes = Uint8Array.from(atob(data), (c) => c.charCodeAt(0));
            const transfer = new DataTransfer();
            transfer.items.add(new File([bytes], "book.docx"));
            return transfer;
        }""",
        docx,
    )
    zone = page.get_by_role("region", name="資料")
    zone.dispatch_event("dragover", {"dataTransfer": transfer})
    zone.get_by_text("ここで離すと置きます").wait_for()
    zone.dispatch_event("drop", {"dataTransfer": transfer})
    zone.get_by_text("そのほか・読めません").wait_for()
    assert (book.paths.requirements_dir / "resources" / "book.docx").exists()

    # 外す（確かめのダイアログで「はい」）
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="book.docx を外す").click()
    page.get_by_text("資料を外しました：book.docx").wait_for()
    assert not (book.paths.requirements_dir / "resources" / "book.docx").exists()
    assert (book.paths.requirements_dir / "resources" / "試験ガイド.pdf").exists()
