"""実験本に情報源を設定しても役別の確定モデルを残す。"""

from evertome.common.files import read_json
from evertome.generation.domain.models import Candidate

from .conftest import needs_chromium


@needs_chromium
def test_source_settings_preserve_experiment_models(page, server, library, monkeypatch):
    async def catalog():
        return (Candidate("claude", "sonnet", "claude-test", latest=True, roles=("writer",)),), {}

    monkeypatch.setattr(server.app.state.api, "discover", catalog)
    page.goto(server.url + "/evaluation")
    page.get_by_text("実験を作成", exact=True).click()
    page.get_by_label("writer 提供元", exact=True).select_option("claude")
    page.get_by_text("構成を確認", exact=True).click()
    with page.expect_response(
        lambda r: r.url.endswith("/api/v1/experiments") and r.request.method == "POST"
    ) as res:
        page.get_by_text("この構成で作成", exact=True).click()
    assert res.value.status == 201, res.value.text()
    book = library.books()[0]
    meta = read_json(book.paths.meta_path)
    assert meta["simulate"] and "claude-test" in str(meta["model_snapshot"])
    page.goto(f"{server.url}/books/{book.id}/settings")
    page.get_by_label("情報源を限定する").check()
    page.get_by_role("button", name="情報源を保存").click()
    page.get_by_text("情報源を保存しました").wait_for()
    page.reload()
    assert page.get_by_label("情報源を限定する").is_checked()
    saved = read_json(book.paths.meta_path)
    assert saved["model_snapshot"] == meta["model_snapshot"] and saved["sources"] is not None
