"""入口の鍵（#151）：この Mac の画面は鍵なしで使え、ほかの端末用の鍵を作れる。"""

from .conftest import needs_chromium

pytestmark = needs_chromium


def test_the_mac_screen_logs_in_by_itself_and_issues_a_key(page, server):
    page.goto(server.url)
    panel = page.get_by_role("region", name="入口の鍵")
    panel.wait_for()
    panel.get_by_label("鍵の名前").fill("iPhone の画面")
    panel.get_by_role("button", name="鍵を作る").click()
    value = panel.locator("[data-issued-key]")
    value.wait_for()
    assert value.inner_text().startswith("tck_")
    panel.locator('[data-api-key="iPhone の画面"]').wait_for()

    # 作った鍵で、ほかの端末と同じようにログインできる（鍵の値でクッキーを受け取る）
    issued = value.inner_text().strip()
    other = page.context.browser.new_context()
    try:
        remote = other.new_page()
        answer = remote.request.post(f"{server.url}/api/v1/session", data={"key": issued})
        assert answer.status == 200
        assert answer.json()["key"]["name"] == "iPhone の画面"
    finally:
        other.close()
