"""道具を更新したあと、画面の上に「サーバーを起こし直してください」が出るか。"""

from textbook_creator.entrypoints.api.deps import RESTART_SERVER

from .conftest import needs_chromium

pytestmark = needs_chromium

NOTICE = "画面のサーバーが、道具を更新する前の古いコードで動いています"


def test_no_notice_while_the_server_runs_the_current_code(page, server, library):
    library.create("本", simulate=True)
    page.goto(server.url + "/")
    page.get_by_text("本の一覧").first.wait_for()
    page.wait_for_timeout(500)
    assert page.get_by_text(NOTICE).count() == 0


def test_notice_with_the_restart_command_when_the_code_is_newer(page, server, library):
    library.create("本", simulate=True)
    server.app.state.api.started_at = 0.0  # コードより前に起動したことにする
    page.goto(server.url + "/")
    notice = page.get_by_role("alert")
    notice.get_by_text(NOTICE).wait_for()
    assert RESTART_SERVER in notice.inner_text()
    # 本のページでも出る（どのページにも出す）
    page.goto(server.url + "/#/books/本")
    page.get_by_role("alert").get_by_text(NOTICE).wait_for()
