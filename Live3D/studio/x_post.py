"""X の公開投稿に対する公式埋め込み応答を JSON で表示する。"""

import json
import re
import sys
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import urlopen


OEMBED = "https://publish.x.com/oembed"
POST_HOSTS = {"x.com", "twitter.com", "www.x.com", "www.twitter.com", "mobile.twitter.com"}
POST_PATH = re.compile(
    r"/(?:[A-Za-z0-9_]{1,15}/status|i/web/status)/([1-9][0-9]{0,19})"
    r"(?:/(?:photo|video)/[1-9][0-9]*)?/?"
)


def post_id(url):
    parts = urlsplit(url.strip())
    if parts.scheme not in {"http", "https"} or parts.netloc.lower() not in POST_HOSTS:
        return None
    match = POST_PATH.fullmatch(parts.path)
    return match[1] if match else None


class PostEmbed(HTMLParser):
    def __init__(self, expected_id):
        super().__init__()
        self.expected_id = expected_id
        self.in_post = False
        self.in_text = False
        self.in_date = False
        self.text = []
        self.links = []
        self.date = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "blockquote":
            self.in_post = "twitter-tweet" in (attrs.get("class") or "").split()
        elif self.in_post and tag == "p":
            self.in_text = True
        elif self.in_text and tag == "br":
            self.text.append("\n")
        elif self.in_post and tag == "a":
            href = attrs.get("href") or ""
            if self.in_text and href.startswith(("http://", "https://")):
                self.links.append(href)
            elif not self.in_text and post_id(href) == self.expected_id:
                self.in_date = True

    def handle_endtag(self, tag):
        if tag == "p":
            self.in_text = False
        elif tag == "a":
            self.in_date = False
        elif tag == "blockquote":
            self.in_post = False

    def handle_data(self, value):
        if self.in_text:
            self.text.append(value)
        elif self.in_date:
            self.date.append(value)


def fetch_post(expected_id):
    params = urlencode({
        "url": f"https://x.com/i/status/{expected_id}",
        "omit_script": "true",
        "hide_thread": "true",
        "hide_media": "true",
        "dnt": "true",
    })
    with urlopen(f"{OEMBED}?{params}", timeout=15) as response:
        payload = json.load(response)
    if not isinstance(payload, dict) or post_id(str(payload.get("url", ""))) != expected_id:
        raise ValueError("Xの埋め込み応答から指定の投稿を確認できませんでした。")
    embed = PostEmbed(expected_id)
    embed.feed(str(payload.get("html", "")))
    embed.close()
    body = "".join(embed.text).strip()
    if not body and not embed.links:
        raise ValueError("Xの埋め込み応答に表示できる本文やリンクがありません。")
    return {
        "source": "x_oembed",
        "post_id": expected_id,
        "url": payload["url"].split("?")[0],
        "author_name": payload.get("author_name"),
        "author_url": payload.get("author_url"),
        "date_display": "".join(embed.date).strip() or None,
        "text": body,
        "links": list(dict.fromkeys(embed.links)),
    }


def command(args):
    try:
        expected_id = post_id(args.url)
        if not expected_id:
            print("x.com または twitter.com の投稿URLを指定してください。", file=sys.stderr)
            return 2
        result = fetch_post(expected_id)
    except HTTPError as exc:
        print(f"Xの埋め込みを取得できませんでした（HTTP {exc.code}）。", file=sys.stderr)
        return 1
    except (URLError, OSError, ValueError) as exc:
        print(f"Xの埋め込みを取得できませんでした。{exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0
