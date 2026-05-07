import argparse
import json
import os
import sys
import urllib.error
import urllib.request


DEFAULT_BASE_URL = "http://127.0.0.1:8100"


def fail(message: str, exit_code: int = 1) -> None:
    print(f"[FAIL] {message}", file=sys.stderr)
    raise SystemExit(exit_code)


def get_base_url() -> str:
    return os.getenv("TJ_RAG_API_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def http_get_text(path: str, timeout: int = 180) -> str:
    url = get_base_url() + path

    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status != 200:
                fail(f"GET {path} returned HTTP {resp.status}: {body}")
            return body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        fail(f"GET {path} failed HTTP {exc.code}: {body}")
    except urllib.error.URLError as exc:
        fail(f"GET {path} failed: {exc}")


def http_post_text(path: str, payload: dict, timeout: int = 240) -> str:
    url = get_base_url() + path
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status != 200:
                fail(f"POST {path} returned HTTP {resp.status}: {body}")
            return body
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        fail(f"POST {path} failed HTTP {exc.code}: {body}")
    except urllib.error.URLError as exc:
        fail(f"POST {path} failed: {exc}")


def cmd_health() -> None:
    text = http_get_text("/health", timeout=30)
    print(text)


def cmd_ask(question: str) -> None:
    question = question.strip()
    if len(question) < 2:
        fail("question 太短。")

    text = http_post_text(
        "/ask-text",
        {"question": question},
        timeout=240,
    )
    print(text)


def cmd_storage_audit() -> None:
    text = http_get_text("/storage-audit/text", timeout=240)
    print(text)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Local CLI caller for trade-journal RAG API text endpoints."
    )

    parser.add_argument(
        "--base-url",
        default=None,
        help=f"API base URL. Default: {DEFAULT_BASE_URL}. Also supports TJ_RAG_API_BASE_URL.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("health", help="Call GET /health.")

    ask_parser = subparsers.add_parser("ask", help="Call POST /ask-text.")
    ask_parser.add_argument("question", nargs="+", help="Question text.")

    subparsers.add_parser("storage-audit", help="Call GET /storage-audit/text.")

    args = parser.parse_args()

    if args.base_url:
        os.environ["TJ_RAG_API_BASE_URL"] = args.base_url

    if args.command == "health":
        cmd_health()
    elif args.command == "ask":
        cmd_ask(" ".join(args.question))
    elif args.command == "storage-audit":
        cmd_storage_audit()
    else:
        fail(f"unknown command: {args.command}")


if __name__ == "__main__":
    main()
