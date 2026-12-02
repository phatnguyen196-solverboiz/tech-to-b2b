import base64
from email.message import Message
import socket
import unittest
from unittest.mock import MagicMock, patch

from tech_to_b2b.sources import SourceCollector, SourceError, _address, _public_ip


class SourceTests(unittest.TestCase):
    def test_github_readme_pins_to_commit_and_reports_license(self):
        collector = SourceCollector()
        sha = "a" * 40
        encoded = base64.b64encode("Ví dụ định tuyến giao hàng".encode()).decode()
        with patch.object(collector, "_api", side_effect=[
            {"default_branch": "main", "private": False, "license": {"spdx_id": "MIT"}},
            {"sha": sha},
            {"path": "README.md", "content": encoded, "encoding": "base64"},
        ]) as request:
            records, warnings = collector.collect(phase="technology", urls=["https://github.com/org/lib"],
                                                  queries=[], limit=2)
        self.assertEqual(warnings, [])
        self.assertEqual(records[0]["url"], f"https://github.com/org/lib/blob/{sha}/README.md")
        self.assertIn("License metadata: MIT", records[0]["excerpt"])
        self.assertIn("định tuyến", records[0]["excerpt"])
        self.assertTrue(request.call_args.args[0].endswith(f"/readme?ref={sha}"))

    def test_github_exact_lines_and_non_public_repo(self):
        collector = SourceCollector()
        sha = "b" * 40
        encoded = base64.b64encode(b"first\nsecond\nthird").decode()
        with patch.object(collector, "_api", side_effect=[
            {"default_branch": "feature/main", "private": False}, {"sha": sha},
            {"path": "main.py", "content": encoded, "encoding": "base64"},
            {"private": True},
        ]):
            records, warnings = collector.collect(phase="technology", queries=[], limit=2, urls=[
                "https://github.com/org/lib/blob/feature/main/main.py#L2",
                "https://github.com/org/private",
            ])
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["url"].endswith("main.py#L2"))
        self.assertTrue(records[0]["excerpt"].endswith("second"))
        self.assertIn("only public", warnings[0])

    def test_github_line_selection_pins_exact_canonical_range(self):
        collector = SourceCollector()
        sha = "d" * 40
        encoded = base64.b64encode(b"outside-first\ninside-one\ninside-two\noutside-last\n").decode()
        with patch.object(collector, "_api", side_effect=[
            {"default_branch": "main"}, {"sha": sha},
            {"path": "lib/main.py", "content": encoded, "encoding": "base64"},
        ]):
            records, warnings = collector.collect(phase="technology", queries=[], limit=2, urls=[
                "https://github.com/org/lib/blob/main/lib/main.py#L0002-L0003",
            ])
        self.assertEqual(warnings, [])
        self.assertEqual(records[0]["url"], f"https://github.com/org/lib/blob/{sha}/lib/main.py#L2-L3")
        self.assertTrue(records[0]["excerpt"].endswith("inside-one inside-two"))
        self.assertNotIn("outside", records[0]["excerpt"])

    def test_github_rejects_invalid_or_blank_line_evidence(self):
        collector = SourceCollector()
        for fragment, content, expected in (
            ("#L999", b"actual code\nsecond\n", "outside the file"),
            ("#L1-L999", b"actual code\nsecond\n", "outside the file"),
            ("#L0", b"actual code\nsecond\n", "outside the file"),
            ("#L2-L1", b"actual code\nsecond\n", "outside the file"),
            ("#L12345678", b"actual code\nsecond\n", "malformed GitHub line range"),
            ("#L2", b"actual code\n \t\nsecond\n", "contain no text"),
            ("", b" \t\n\n", "contain no text"),
        ):
            encoded = base64.b64encode(content).decode()
            with self.subTest(fragment=fragment), patch.object(collector, "_api", side_effect=[
                {"default_branch": "main", "license": {"spdx_id": "MIT"}}, {"sha": "e" * 40},
                {"path": "main.py", "content": encoded, "encoding": "base64"},
            ]):
                records, warnings = collector.collect(phase="technology", queries=[], limit=2, urls=[
                    "https://github.com/org/lib/blob/main/main.py" + fragment,
                ])
                self.assertEqual(records, [])
                self.assertEqual(len(warnings), 1)
                self.assertIn(expected, warnings[0])

    def test_search_snippet_cannot_replace_unread_github_lines(self):
        collector = SourceCollector(tavily_key="example")
        with patch.object(collector, "_tavily", return_value=[
            {"url": "https://github.com/org/lib/blob/main/main.py#L999", "content": "Inexact summary"},
            {"url": "https://example.com/docs", "content": "Ordinary search summary"},
        ]), patch.object(collector, "_read_url", side_effect=[
            SourceError("GitHub line range is outside the file"), SourceError("publisher unavailable"),
        ]):
            records, warnings = collector.collect(phase="technology", urls=[], queries=["implementation"], limit=3)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["url"], "https://example.com/docs")
        self.assertIn("outside the file", warnings[0])

    def test_skips_bad_search_results_and_deduplicates_urls(self):
        collector = SourceCollector(tavily_key="example")
        with patch.object(collector, "_tavily", return_value=[
            {"url": "http://127.0.0.1/", "content": "private data"},
            {"url": "https://example.com/results/", "content": "Workflow evidence", "title": "Case"},
            {"url": "https://example.com/results", "content": "Duplicate"},
            {"url": "https://example.net/results", "content": "Alternative workflow"},
        ]), patch.object(collector, "_read_url", side_effect=SourceError("HTTP 403")) as read:
            records, warnings = collector.collect(phase="business", queries=["PO entry"], urls=[], limit=2)
        self.assertEqual(len(warnings), 2)
        self.assertTrue(all(warning.startswith("search result #") for warning in warnings))
        self.assertEqual(read.call_count, 2)
        self.assertEqual([row["url"] for row in records], ["https://example.com/results/", "https://example.net/results"])
        self.assertEqual(records[0]["kind"], "market")
        self.assertIn("Tavily search excerpt", records[0]["provenance"])

    def test_excluded_seed_does_not_consume_remaining_source_budget(self):
        collector = SourceCollector(tavily_key="example")
        fresh = {"url": "https://example.net/new", "excerpt": "New benchmark"}
        with patch.object(collector, "_tavily", return_value=[
            {"url": "https://example.com/seed", "content": "Already saved"},
            {"url": fresh["url"], "content": fresh["excerpt"]},
        ]), patch.object(collector, "_read_url", return_value=fresh) as read:
            records, warnings = collector.collect(
                phase="technology", queries=["benchmark"], urls=["https://example.com/seed/"],
                limit=1, exclude_urls=("https://example.com/seed",),
            )
        self.assertEqual(records, [fresh])
        self.assertEqual(warnings, [])
        read.assert_called_once_with(fresh["url"], "technology")

    def test_search_prefers_original_sources_and_bounds_original_reads(self):
        collector = SourceCollector(tavily_key="example")
        sha = "a" * 40
        pinned = f"https://github.com/org/repo/blob/{sha}/README.md"
        original = {"id": "", "title": "Original README", "url": pinned, "excerpt": "Source evidence",
                    "kind": "code", "date": "", "provenance": f"Pinned to {sha}"}
        hits = [{"title": "Search README", "url": "https://github.com/org/repo", "content": "Search summary"},
                {"title": "Duplicate README", "url": pinned, "content": "Search duplicate"}]
        hits.extend({"title": f"Hit {number}", "url": f"https://example.com/{number}", "content": "Search excerpt"}
                    for number in range(2, 6))
        with patch.object(collector, "_tavily", return_value=hits), \
                patch.object(collector, "_read_url", side_effect=[
                    original, SourceError("HTTP 403"), SourceError("unsupported content type"),
                ]) as read:
            records, warnings = collector.collect(phase="technology", queries=["technical repo"], urls=[], limit=6)
        self.assertEqual(len(records), 5)
        self.assertEqual(records[0], original)
        self.assertEqual(read.call_count, 3)
        self.assertTrue(all("Tavily search excerpt" in row["provenance"] for row in records[1:]))
        self.assertEqual(len(warnings), 2)

    def test_rejects_local_addresses_unsafe_redirects_and_credentials(self):
        for url in ("http://192.168.0.50/", "http://[::1]/", "http://localhost/", "file:///tmp/local",
                    "https://person:password@example.com/", "https://example.com:0/"):
            with self.subTest(url=url), self.assertRaises(SourceError):
                _address(url)
        collector = SourceCollector()
        connection = MagicMock()
        response = connection.getresponse.return_value.__enter__.return_value
        response.status = 302
        response.getheader.return_value = "http://127.0.0.1/config"
        with patch("tech_to_b2b.sources._public_ip", return_value="1.1.1.1"), \
                patch("tech_to_b2b.sources.http.client.HTTPConnection", return_value=connection), \
                patch("tech_to_b2b.sources.socket.create_connection") as connect:
            records, warnings = collector.collect(phase="business", queries=[], limit=2,
                                                  urls=["http://example.com/start"])
        self.assertEqual(records, [])
        self.assertIn("non-public address", warnings[0])
        self.assertEqual(connect.call_count, 1)

    def test_dns_checks_every_address(self):
        with patch("tech_to_b2b.sources.socket.getaddrinfo", return_value=[
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("1.1.1.1", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", ("10.1.2.3", 443)),
        ]), self.assertRaises(SourceError):
            _public_ip("example.com", 443)

    def test_html_fetch_uses_checked_ip_and_ignores_script(self):
        collector = SourceCollector()
        connection = MagicMock()
        response = connection.getresponse.return_value.__enter__.return_value
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "text/html; charset=utf-8"
        response.read.return_value = (
            "<title>Ca triển khai</title><nav>hidden navigation</nav>"
            "<script>hidden script</script><p>Quy trình xử lý đơn được doanh nghiệp mô tả.</p>"
        ).encode()
        with patch("tech_to_b2b.sources._public_ip", return_value="1.1.1.1"), \
                patch("tech_to_b2b.sources.http.client.HTTPConnection", return_value=connection), \
                patch("tech_to_b2b.sources.socket.create_connection") as connect:
            records, warnings = collector.collect(phase="business", queries=[], limit=1,
                                                  urls=["http://example.com/case"])
        self.assertEqual(warnings, [])
        self.assertEqual(records[0]["title"], "Ca triển khai")
        self.assertIn("Quy trình", records[0]["excerpt"])
        self.assertNotIn("hidden", records[0]["excerpt"])
        connect.assert_called_once_with(("1.1.1.1", 80), 20)


if __name__ == "__main__":
    unittest.main()
