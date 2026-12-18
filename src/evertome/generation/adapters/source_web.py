"""検索語を外部に送らず、指定ページと一段下のリンクを読む。"""

import hashlib
import ipaddress
import re
import socket
import ssl
from collections.abc import Callable
from html.parser import HTMLParser
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urljoin, urlsplit

from evertome.generation.domain.sources import Evidence, Route


def canonical(url: str) -> str:
    if not re.fullmatch(r"https://[A-Za-z0-9.-]+(?::443)?(?:/[A-Za-z0-9._~/-]*)?", url):
        raise ValueError("HTTPS 標準ポートの URL を指定してください（クエリ・符号化不可）")
    parts = urlsplit(url)
    host = parts.hostname or ""
    if not re.fullmatch(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", host):
        raise ValueError("ホスト名を確認してください")
    if "//" in parts.path or set(parts.path.split("/")) & {".", ".."}:
        raise ValueError("曖昧なパスは使えません")
    return "https://" + host + (parts.path or "/")


def seed(route: Route) -> str:
    url = canonical(route.target if "://" in route.target else "https://" + route.target)
    if route.mode in ("host", "subdomains") and urlsplit(url).path != "/":
        raise ValueError("ホスト指定にパスは使えません")
    return url


def allowed(route: Route, url: str) -> bool:
    try:
        root = seed(route)
        dest = canonical(url)
    except ValueError:
        return False
    host = urlsplit(root).hostname or ""
    target = urlsplit(dest).hostname or ""
    if route.mode == "subdomains" and target.endswith("." + host):
        return True
    if route.mode in ("host", "subdomains"):
        return host == target
    return root == dest or (route.mode == "tree" and dest.startswith(root.rstrip("/") + "/"))


def request(url: str) -> tuple[int, str, str]:
    parts = urlsplit(url)
    host = parts.hostname or ""
    ip = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)[0][4][0]
    address = ipaddress.ip_address(ip)
    if not address.is_global or address.is_multicast:
        raise PermissionError
    conn = HTTPSConnection(host, timeout=6)
    try:
        with socket.create_connection((str(ip), 443), timeout=6) as raw:
            conn.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=host)
            conn.request("GET", parts.path)
            response = conn.getresponse()
            return (
                response.status,
                response.getheader("Location") or "",
                response.read(512000).decode("utf8", errors="replace"),
            )
    except HTTPException as exc:
        raise OSError from exc
    finally:
        conn.close()


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []
        self.lines: list[str] = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden = True
        if tag == "a" and (link := dict(attrs).get("href")):
            self.links.append(link)

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden and data.strip():
            self.lines.append(" ".join(data.split()))


def web(
    route: Route, question: str, get: Callable[[str], tuple[int, str, str]] = request
) -> list[Evidence]:
    queue = [seed(route)]
    hits = []
    seen = set()
    for index, start in enumerate(queue):
        url = start
        if url in seen:
            continue
        for _ in range(6):
            if not allowed(route, url):
                raise PermissionError
            url = canonical(url)
            seen.add(url)
            status, location, body = get(url)
            if status in (401, 403):
                raise PermissionError
            if status in (301, 302, 303, 307, 308) and location:
                url = urljoin(url, location)
                continue
            if status != 200:
                raise OSError
            break
        else:
            raise OSError
        page = Page()
        page.feed(body)
        if index == 0:
            for link in page.links:
                dest = urljoin(url, link)
                if allowed(route, dest):
                    queue.append(dest)
                if len(queue) >= 4:
                    break
        version = hashlib.sha256(body.encode()).hexdigest()
        for n, line in enumerate(page.lines, 1):
            if any(word.casefold() in line.casefold() for word in question.split()):
                hits.append(Evidence(route, url, version, str(n), line[:800]))
                if len(hits) >= 4:
                    return hits
    return hits
