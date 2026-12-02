"""Read public research sources without running code from repositories."""

from __future__ import annotations

import base64
from datetime import date
import http.client
from html.parser import HTMLParser
import ipaddress
import json
import re
import socket
import ssl
from urllib.error import HTTPError, URLError
from urllib.parse import SplitResult, quote, unquote, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


_AGENT = "TechToB2B/0.1 public-research"
_PAGE_BYTES = 512_000
_API_BYTES = 1_500_000
_EXCERPT_CHARS = 5_500
_SEARCH_READ_LIMIT = 3
_REDIRECTS = {301, 302, 303, 307, 308}
_REPO_NAME = re.compile(r"[A-Za-z0-9_.-]{1,100}\Z")
_GIT_SHA = re.compile(r"[0-9a-f]{40,64}\Z")


class SourceError(ValueError):
    """A source could not be safely or usefully read."""


def _clean(value: object, length: int) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value).strip()[:length]


def _record(*, title: str, url: str, excerpt: str, kind: str, provenance: str, published: str = "") -> dict:
    return {
        "id": "",
        "title": _clean(title, 220) or "Untitled source",
        "url": url,
        "excerpt": _clean(excerpt, _EXCERPT_CHARS),
        "kind": kind,
        "date": _clean(published, 32),
        "provenance": _clean(provenance, 500),
    }


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    effective_ip = getattr(ip, "ipv4_mapped", None) or ip
    return bool(effective_ip.is_global and not effective_ip.is_multicast and not getattr(ip, "scope_id", None))


def _address(url: str) -> tuple[SplitResult, str, int]:
    try:
        address = urlsplit(url)
        host = address.hostname
        default_port = 443 if address.scheme == "https" else 80
        port = default_port if address.port is None else address.port
    except ValueError as exc:
        raise SourceError("malformed URL") from exc
    if (address.scheme not in {"http", "https"} or not host or address.username is not None
            or address.password is not None or port != default_port
            or any(character.isspace() or ord(character) < 32 for character in url)):
        raise SourceError("expected a public HTTP(S) URL on its default port")
    if host.rstrip(".").lower() in {"localhost", "localhost.localdomain"} or ("." not in host and ":" not in host):
        raise SourceError("local address blocked")
    try:
        literal = ipaddress.ip_address(host.rstrip("."))
    except ValueError:
        literal = None
    if literal is not None and not _is_public(literal):
        raise SourceError("non-public address blocked")
    return address, host, port


def _public_ip(host: str, port: int) -> str:
    addresses = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not addresses:
        raise SourceError("host did not resolve")
    candidates = []
    for entry in addresses:
        ip = ipaddress.ip_address(entry[4][0])
        if not _is_public(ip):
            raise SourceError("non-public address blocked")
        candidates.append((ip.version, str(ip)))
    # Prefer IPv4 where available, since some hosts have no working IPv6 route.
    return min(candidates)[1]


class _PageParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden_depth = 0
        self.in_title = False
        self.title_parts: list[str] = []
        self.body_parts: list[str] = []
        self.descriptions: list[str] = []
        self.published = ""

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self.hidden_depth += 1
        if tag == "title":
            self.in_title = True
        if tag == "meta":
            values = dict(attrs)
            key = (values.get("name") or values.get("property") or "").lower()
            content = values.get("content") or ""
            if key in {"description", "og:description", "citation_abstract"} and content:
                self.descriptions.append(content)
            if key in {"article:published_time", "citation_publication_date", "citation_date"} and content:
                self.published = content

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg", "nav", "footer"}:
            self.hidden_depth = max(0, self.hidden_depth - 1)
        if tag == "title":
            self.in_title = False

    def handle_data(self, data):
        if self.in_title:
            self.title_parts.append(data)
        elif not self.hidden_depth and data.strip():
            self.body_parts.append(data)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, file_pointer, code, message, headers, new_url):
        return None


def _source_kind(host: str, phase: str) -> str:
    host = host.lower().rstrip(".")
    if host in {"arxiv.org", "www.arxiv.org", "doi.org", "aclanthology.org", "openreview.net", "pmc.ncbi.nlm.nih.gov"}:
        return "paper"
    if host in {"github.com", "raw.githubusercontent.com", "gitlab.com"}:
        return "code"
    return "docs" if phase in {"science", "technical", "technology"} else "market"


def _source_key(url: str) -> str:
    address = urlsplit(url)
    return urlunsplit((address.scheme.lower(), address.netloc.lower(), address.path.rstrip("/"),
                       address.query, address.fragment))


class SourceCollector:
    """Collect dated URLs and excerpts. Search-only snippets are labeled as such."""

    def __init__(self, *, tavily_key: str | None = None, github_token: str | None = None, timeout: float = 20):
        self.tavily_key = tavily_key
        self.github_token = github_token
        self.timeout = timeout
        self._api_opener = build_opener(ProxyHandler({}), _NoRedirect())
        self._ssl_context = ssl.create_default_context()

    def _api(self, url: str, *, token: str | None, payload: dict | None = None, github: bool = False) -> dict:
        headers = {"User-Agent": _AGENT, "Accept": "application/json"}
        if github:
            headers["Accept"] = "application/vnd.github+json"
            headers["X-GitHub-Api-Version"] = "2022-11-28"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            with self._api_opener.open(Request(url, data=body, headers=headers), timeout=self.timeout) as response:
                data = response.read(_API_BYTES + 1)
        except HTTPError as exc:
            status = exc.code
            exc.close()
            raise SourceError(f"HTTP {status}") from None
        except (URLError, OSError, ValueError):
            raise SourceError("connection failed") from None
        if len(data) > _API_BYTES:
            raise SourceError("API response exceeds size limit")
        try:
            value = json.loads(data)
        except (ValueError, UnicodeError):
            raise SourceError("API returned invalid JSON") from None
        if not isinstance(value, dict):
            raise SourceError("unexpected API response")
        return value

    def _github(self, address: SplitResult) -> dict:
        parts = [unquote(part) for part in address.path.strip("/").split("/")]
        owner, name = parts[:2]
        name = name.removesuffix(".git")
        if any(not _REPO_NAME.fullmatch(part) or part in {".", ".."} for part in (owner, name)):
            raise SourceError("malformed GitHub repo URL")
        repo = f"{owner}/{name}"
        api_root = f"https://api.github.com/repos/{repo}"

        def get(suffix: str = "") -> dict:
            return self._api(api_root + suffix, token=self.github_token, github=True)

        metadata = get()
        if metadata.get("private") or metadata.get("visibility") not in {None, "public"}:
            raise SourceError("only public GitHub repositories are supported")
        branch = metadata.get("default_branch", "")
        file_path = None
        if len(parts) >= 5 and parts[2] == "blob":
            ref_path = "/".join(parts[3:])
            if isinstance(branch, str) and branch and ref_path.startswith(branch + "/"):
                file_path = ref_path[len(branch) + 1:]
            else:
                branch, _, file_path = ref_path.partition("/")
            if not file_path or any(part in {"", ".", ".."} for part in file_path.split("/")):
                raise SourceError("malformed GitHub file path")
        if not isinstance(branch, str) or not branch:
            raise SourceError("repository has no readable default branch")
        commit = get(f"/commits/{quote(branch, safe='')}")
        sha = commit.get("sha", "")
        if not isinstance(sha, str) or not _GIT_SHA.fullmatch(sha):
            raise SourceError("GitHub did not identify a commit for the source")

        route = f"/contents/{quote(file_path, safe='/')}" if file_path else "/readme"
        document = get(f"{route}?{urlencode({'ref': sha})}")
        content = document.get("content")
        filename = document.get("path")
        if not isinstance(content, str) or not isinstance(filename, str) or document.get("encoding") != "base64":
            raise SourceError("GitHub file is not available as text")
        try:
            data = base64.b64decode("".join(content.split()), validate=True)
            body = data.decode("utf-8-sig")
        except (ValueError, UnicodeError):
            raise SourceError("GitHub file is not UTF-8 text") from None
        if "\x00" in body:
            raise SourceError("GitHub file looks binary")
        fragment = ""
        if re.match(r"L[0-9]", address.fragment):
            selection = re.fullmatch(r"L([0-9]{1,7})(?:-L([0-9]{1,7}))?", address.fragment)
            if selection is None:
                raise SourceError("malformed GitHub line range")
            first = int(selection[1])
            last = int(selection[2] or selection[1])
            file_lines = body.splitlines()
            if not 1 <= first <= last <= len(file_lines):
                raise SourceError("GitHub line range is outside the file")
            body = "\n".join(file_lines[first - 1:last])
            fragment = f"#L{first}" if first == last else f"#L{first}-L{last}"
        if not body.strip():
            raise SourceError("GitHub file or selected lines contain no text")
        license_info = metadata.get("license")
        license_name = license_info.get("spdx_id") if isinstance(license_info, dict) else None
        summary = f"GitHub project {repo}. License metadata: {license_name or 'unknown'}. "
        if not file_path and isinstance(metadata.get("description"), str):
            summary += metadata["description"] + " "
        url = f"https://github.com/{repo}/blob/{sha}/{quote(filename, safe='/')}{fragment}"
        commit_details = commit.get("commit")
        committer = commit_details.get("committer") if isinstance(commit_details, dict) else None
        published = committer.get("date", "") if isinstance(committer, dict) else ""
        return _record(title=f"{repo} · {filename}", url=url, excerpt=summary + body, kind="code", published=published,
                       provenance=f"GitHub REST file pinned to {sha}; license metadata applies to the repository only.")

    def _public_page(self, url: str, phase: str) -> dict:
        for attempt in range(4):
            address, host, port = _address(url)
            host = host.encode("idna").decode("ascii")
            if host in {"arxiv.org", "www.arxiv.org"} and address.path.startswith("/pdf/"):
                url = "https://arxiv.org/abs/" + address.path.removeprefix("/pdf/").removesuffix(".pdf")
                continue
            ip = _public_ip(host, port)
            connection = http.client.HTTPConnection(host, port, timeout=self.timeout)
            request_target = quote(address.path or "/", safe="/%:@!$&'()*+,;=-._~")
            if address.query:
                request_target += "?" + quote(address.query, safe="/%?:@!$&'()*+,;=-._~")
            try:
                connection.sock = socket.create_connection((ip, port), self.timeout)
                if address.scheme == "https":
                    connection.sock = self._ssl_context.wrap_socket(connection.sock, server_hostname=host)
                connection.request("GET", request_target, headers={"User-Agent": _AGENT, "Accept-Encoding": "identity"})
                with connection.getresponse() as response:
                    if response.status in _REDIRECTS:
                        location = response.getheader("Location")
                        if not location or attempt == 3:
                            raise SourceError("redirect limit exceeded")
                        url = urljoin(url, location)
                        continue
                    if response.status != 200:
                        raise SourceError(f"HTTP {response.status}")
                    content_type = response.headers.get_content_type()
                    if content_type not in {"text/html", "application/xhtml+xml", "text/plain", "text/markdown"}:
                        raise SourceError("unsupported content type; provide an abstract or text page")
                    encoding = response.headers.get_content_charset() or "utf-8"
                    try:
                        body = response.read(_PAGE_BYTES).decode(encoding, errors="replace")
                    except LookupError:
                        raise SourceError("unrecognized text encoding") from None
            finally:
                connection.close()

            title, published = host, ""
            if content_type in {"text/html", "application/xhtml+xml"}:
                parser = _PageParser()
                parser.feed(body)
                parser.close()
                title = " ".join(parser.title_parts) or host
                published = parser.published
                body = " ".join(parser.descriptions[:1] + parser.body_parts)
            if len(body.strip()) < 20:
                raise SourceError("no usable text was found")
            return _record(title=title, url=url, excerpt=body, kind=_source_kind(host, phase),
                           provenance=f"Direct public source fetch on {date.today().isoformat()}; text excerpt.",
                           published=published)
        raise SourceError("redirect limit exceeded")

    def _tavily(self, query: str, limit: int) -> list[dict]:
        data = self._api("https://api.tavily.com/search", token=self.tavily_key, payload={
            "query": query,
            "max_results": min(limit, 10),
            "search_depth": "basic",
            "include_answer": False,
            "include_raw_content": False,
            "auto_parameters": False,
        })
        results = data.get("results")
        if not isinstance(results, list):
            raise SourceError("unexpected search results")
        return results

    def _read_url(self, url: str, phase: str) -> dict:
        address, host, _ = _address(url)
        parts = address.path.strip("/").split("/")
        is_repo = host.rstrip(".") == "github.com" and (len(parts) == 2 or (len(parts) >= 5 and parts[2] == "blob"))
        try:
            return self._github(address) if is_repo else self._public_page(url, phase)
        except SourceError:
            raise
        except (OSError, ValueError, http.client.HTTPException):
            raise SourceError("connection or parsing failed") from None

    def collect(
        self, *, phase: str, queries: list[str], urls: list[str], limit: int, exclude_urls: tuple[str, ...] = (),
    ) -> tuple[list[dict], list[str]]:
        """Read explicit URLs first, then search for new candidates within the limit."""
        limit = min(max(limit, 0), 30)
        records: list[dict] = []
        warnings: list[str] = []
        seen = {_source_key(url) for url in exclude_urls}
        attempted: set[str] = set()

        def add(source: dict, requested_url: str) -> None:
            result_key = _source_key(source["url"])
            if result_key not in seen:
                records.append(source)
            seen.update((result_key, _source_key(requested_url)))

        for position, url in enumerate(dict.fromkeys(urls[:30]), 1):
            if len(records) >= limit:
                break
            try:
                _address(url)
                key = _source_key(url)
                if key in attempted or key in seen:
                    continue
                attempted.add(key)
                add(self._read_url(url, phase), url)
            except SourceError as exc:
                warnings.append(f"source URL #{position}: {exc}")

        search_queries = list(dict.fromkeys(filter(None, (_clean(query, 380) for query in queries))))[:6]
        if search_queries and not self.tavily_key and len(records) < limit:
            warnings.append("web search skipped because TAVILY_API_KEY is missing")
        if not self.tavily_key:
            return records, warnings
        remaining_reads = _SEARCH_READ_LIMIT
        search_candidates: set[str] = set()
        for position, query in enumerate(search_queries, 1):
            if len(records) >= limit:
                break
            try:
                results = self._tavily(query, min(10, max(3, limit - len(records))))
            except SourceError as exc:
                warnings.append(f"web search #{position}: {exc}")
                continue
            for result in results:
                if len(records) >= limit:
                    break
                if not isinstance(result, dict) or not isinstance(result.get("url"), str):
                    continue
                url = result["url"]
                try:
                    address, host, _ = _address(url)
                except SourceError:
                    continue
                key = _source_key(url)
                if key in seen or key in search_candidates:
                    continue
                search_candidates.add(key)
                if remaining_reads and key not in attempted:
                    remaining_reads -= 1
                    try:
                        add(self._read_url(url, phase), url)
                    except SourceError as exc:
                        warnings.append(f"search result #{len(search_candidates)}: original source unavailable ({exc})")
                    else:
                        continue
                # A search summary cannot substantiate a specific GitHub line selection.
                if host.rstrip(".") == "github.com" and re.match(r"L[0-9]", address.fragment):
                    continue
                excerpt = _clean(result.get("content"), _EXCERPT_CHARS)
                if excerpt:
                    add(_record(title=result.get("title") or host, url=url, excerpt=excerpt,
                                kind=_source_kind(host, phase), published=result.get("published_date") or "",
                                provenance="Tavily search excerpt; verify material claims against the publisher."), url)
        return records, warnings
