"""画面のファビコン（#413）：配った index.html が指すアイコンが、画像として返る。

元の絵は web/src/assets/icons/icon.svg。favicon.ico と apple-touch-icon.png は
scripts/build_favicons.py が SVG から作る。
"""

import re
import struct

ICON_LINK = re.compile(r'<link\s+rel="(icon|apple-touch-icon)"([^>]*)>')
HREF = re.compile(r'href="([^"]+)"')


def icon_links(html: str) -> dict[str, list[str]]:
    links: dict[str, list[str]] = {}
    for match in ICON_LINK.finditer(html):
        href = HREF.search(match.group(2))
        assert href, match.group(0)
        links.setdefault(match.group(1), []).append(href.group(1))
    return links


def png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    return struct.unpack(">II", data[16:24])


def ico_sizes(data: bytes) -> list[int]:
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    assert (reserved, kind) == (0, 1)
    return sorted(data[6 + 16 * index] or 256 for index in range(count))


def test_index_points_to_icon_files_not_an_inline_picture(client):
    html = client.get("/").text
    links = icon_links(html)
    assert set(links) == {"icon", "apple-touch-icon"}
    for href in [*links["icon"], *links["apple-touch-icon"]]:
        assert not href.startswith("data:"), "絵を index.html に埋め込まない"


def test_each_icon_is_served_as_an_image_of_the_right_size(client):
    links = icon_links(client.get("/").text)
    served = {}
    for href in [*links["icon"], *links["apple-touch-icon"]]:
        response = client.get(href)
        assert response.status_code == 200, href
        assert response.headers["content-type"].startswith("image/"), href
        served[href.rsplit(".", 1)[-1]] = response.content
    assert set(served) == {"svg", "ico", "png"}
    assert ico_sizes(served["ico"]) == [16, 32, 48]
    assert png_size(served["png"]) == (180, 180)


def test_icon_is_the_book_and_loop_not_the_graph(client):
    links = icon_links(client.get("/").text)
    svg_href = next(href for href in links["icon"] if href.endswith(".svg"))
    svg = client.get(svg_href).text
    assert "<circle" not in svg  # 前の絵（2 つの点を線で結んだグラフ）ではない
    assert "<title>Textbook Creator</title>" in svg
