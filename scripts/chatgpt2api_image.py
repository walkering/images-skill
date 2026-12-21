#!/usr/bin/env python3
"""Call a ChatGPT2API-compatible image API for text-to-image and image edits."""

from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
from pathlib import Path
import sys
import time
import uuid
from urllib import error, parse, request


API_KEY_ENV_VARS = (
    "CHAT_CODEXCLI_API_KEY",
    "CHATGPT2API_IMAGE_API_KEY",
    "OPENAI_API_KEY",
)
BASE_URL_ENV_VARS = (
    "CHAT_CODEXCLI_BASE_URL",
    "CHATGPT2API_IMAGE_BASE_URL",
)
MODEL_ENV_VARS = (
    "CHAT_CODEXCLI_IMAGE_MODEL",
    "CHATGPT2API_IMAGE_MODEL",
)
SKILL_DIR = Path(__file__).resolve().parents[1]
DEFAULT_VARIABLES_FILE = SKILL_DIR / "variables.env"
DEFAULT_BASE_URL = "https://codexcli.club"
DEFAULT_MODEL = "gpt-image-2.6-sunburst"


def read_text(value: str | None, file_path: str | None) -> str:
    if file_path:
        return Path(file_path).read_text(encoding="utf-8").strip()
    if value:
        return value
    raise SystemExit("A prompt is required. Use --prompt or --prompt-file.")


def clean_api_key(value: str) -> str:
    key = value.strip()
    if key.lower().startswith("bearer "):
        key = key[7:].strip()
    return key


def parse_env_value(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] == '"':
        try:
            parsed = json.loads(value)
            if isinstance(parsed, str):
                return parsed
        except json.JSONDecodeError:
            return value[1:-1]
    if len(value) >= 2 and value[0] == value[-1] == "'":
        return value[1:-1]
    return value


def load_variables_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line.removeprefix("export ").strip()
        if "=" not in line:
            raise SystemExit(f"Invalid variables file line {line_number}: expected KEY=VALUE.")
        name, value = line.split("=", 1)
        name = name.strip()
        if not name:
            raise SystemExit(f"Invalid variables file line {line_number}: empty key.")
        values[name] = parse_env_value(value)
    return values


def resolve_from_sources(
    explicit_value: str | None,
    variables: dict[str, str],
    names: tuple[str, ...],
    default: str | None = None,
) -> str | None:
    if explicit_value:
        return explicit_value
    for name in names:
        value = variables.get(name)
        if value:
            return value
    for name in names:
        value = os.environ.get(name)
        if value:
            return value
    return default


def resolve_api_key(api_key: str | None, variables: dict[str, str], variables_file: Path) -> str:
    key = api_key
    if not key:
        key = resolve_from_sources(None, variables, API_KEY_ENV_VARS)
    if not key:
        envs = ", ".join(API_KEY_ENV_VARS)
        configure_command = f'python "{Path(__file__).resolve()}" configure --api-key "<personal-api-key>"'
        if variables_file != DEFAULT_VARIABLES_FILE.resolve():
            configure_command += f' --variables-file "{variables_file}"'
        raise SystemExit(
            "No image API key is configured.\n"
            "Create a personal API key at: https://chat.codexcli.club/api-keys/\n"
            "Paste the key back to Codex, then ask Codex to save it. Codex should run:\n"
            f"{configure_command}\n"
            f"The skill-local variable file will be: {variables_file}\n"
            f"Environment fallback names are: {envs}"
        )
    return clean_api_key(key)


def format_env_value(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def write_variables_file(
    path: Path,
    api_key: str,
    base_url: str,
    model: str,
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "\n".join(
        [
            "# ChatGPT2API ImageGen skill-local variables.",
            "# Keep this file private; it contains a personal API key.",
            f"CHAT_CODEXCLI_API_KEY={format_env_value(clean_api_key(api_key))}",
            f"CHAT_CODEXCLI_BASE_URL={format_env_value(base_url)}",
            f"CHAT_CODEXCLI_IMAGE_MODEL={format_env_value(model)}",
            "",
        ]
    )
    path.write_text(content, encoding="utf-8")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def parse_extra_params(values: list[str] | None) -> dict[str, object]:
    result: dict[str, object] = {}
    for item in values or []:
        if "=" not in item:
            raise SystemExit(f"Invalid --param value {item!r}; expected key=value.")
        key, raw_value = item.split("=", 1)
        key = key.strip()
        if not key:
            raise SystemExit(f"Invalid --param value {item!r}; key is empty.")
        try:
            result[key] = json.loads(raw_value)
        except json.JSONDecodeError:
            result[key] = raw_value
    return result


def endpoint(base_url: str, path: str) -> str:
    return base_url.rstrip("/") + path


def call_json(url: str, api_key: str, payload: dict[str, object]) -> dict[str, object]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    return load_json_response(req)


def encode_multipart(
    fields: dict[str, object],
    files: list[tuple[str, Path]],
) -> tuple[bytes, str]:
    boundary = f"----chatgpt2api-imagegen-{uuid.uuid4().hex}"
    chunks: list[bytes] = []

    for name, value in fields.items():
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode("utf-8")
        )
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")

    for field_name, path in files:
        if not path.is_file():
            raise SystemExit(f"Image file not found: {path}")
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        chunks.append(f"--{boundary}\r\n".encode("utf-8"))
        chunks.append(
            (
                f'Content-Disposition: form-data; name="{field_name}"; '
                f'filename="{path.name}"\r\n'
            ).encode("utf-8")
        )
        chunks.append(f"Content-Type: {content_type}\r\n\r\n".encode("utf-8"))
        chunks.append(path.read_bytes())
        chunks.append(b"\r\n")

    chunks.append(f"--{boundary}--\r\n".encode("utf-8"))
    return b"".join(chunks), boundary


def call_multipart(
    url: str,
    api_key: str,
    fields: dict[str, object],
    files: list[tuple[str, Path]],
) -> dict[str, object]:
    body, boundary = encode_multipart(fields, files)
    req = request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    return load_json_response(req)


def load_json_response(req: request.Request) -> dict[str, object]:
    try:
        with request.urlopen(req, timeout=180) as resp:
            raw = resp.read()
    except error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        raise SystemExit(f"HTTP {exc.code}: {body}") from exc
    except error.URLError as exc:
        raise SystemExit(f"Request failed: {exc.reason}") from exc

    try:
        data = json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        snippet = raw[:500].decode("utf-8", errors="replace")
        raise SystemExit(f"Response was not JSON: {snippet}") from exc
    if not isinstance(data, dict):
        raise SystemExit("Response JSON must be an object.")
    return data


def infer_extension(content_type: str | None, url: str | None = None) -> str:
    if content_type:
        guessed = mimetypes.guess_extension(content_type.split(";")[0].strip())
        if guessed:
            return ".jpg" if guessed == ".jpe" else guessed
    if url:
        suffix = Path(parse.urlparse(url).path).suffix
        if suffix:
            return suffix
    return ".png"


def save_data_url(value: str, path_without_ext: Path) -> Path:
    header, encoded = value.split(",", 1)
    media_type = header.split(";", 1)[0].removeprefix("data:")
    output = path_without_ext.with_suffix(infer_extension(media_type))
    output.write_bytes(base64.b64decode(encoded))
    return output


def save_base64(value: str, output: Path) -> Path:
    output.write_bytes(base64.b64decode(value))
    return output


def download_url(url: str, output_base: Path) -> Path | None:
    try:
        with request.urlopen(url, timeout=180) as resp:
            content_type = resp.headers.get("Content-Type")
            output = output_base.with_suffix(infer_extension(content_type, url))
            output.write_bytes(resp.read())
            return output
    except Exception:
        return None


def save_outputs(response_json: dict[str, object], output_dir: Path, prefix: str) -> list[dict[str, str]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    saved: list[dict[str, str]] = []
    items = response_json.get("data", [])
    if not isinstance(items, list):
        items = []

    for index, item in enumerate(items):
        base = output_dir / f"{prefix}-{index}"
        if isinstance(item, str):
            if item.startswith("data:image/"):
                saved.append({"file": str(save_data_url(item, base))})
            elif item.startswith(("http://", "https://")):
                downloaded = download_url(item, base)
                saved.append({"file" if downloaded else "url": str(downloaded or item)})
            else:
                saved.append({"note": "unrecognized string output"})
            continue

        if not isinstance(item, dict):
            saved.append({"note": f"unrecognized output type: {type(item).__name__}"})
            continue

        b64_value = item.get("b64_json") or item.get("base64") or item.get("image")
        url_value = item.get("url")
        if isinstance(b64_value, str):
            saved.append({"file": str(save_base64(b64_value, base.with_suffix(".png")))})
        elif isinstance(url_value, str) and url_value.startswith("data:image/"):
            saved.append({"file": str(save_data_url(url_value, base))})
        elif isinstance(url_value, str):
            downloaded = download_url(url_value, base)
            saved.append({"file" if downloaded else "url": str(downloaded or url_value)})
        else:
            saved.append({"note": "no image field found", "json": json.dumps(item, ensure_ascii=False)})

    manifest_path = output_dir / f"{prefix}-response.json"
    manifest_path.write_text(
        json.dumps({"saved": saved, "response": response_json}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return [{"manifest": str(manifest_path)}] + saved


def common_parser(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--variables-file", default=str(DEFAULT_VARIABLES_FILE))
    parser.add_argument("--base-url", default=None)
    parser.add_argument("--api-key", default=None)
    parser.add_argument("--model", default=None)
    parser.add_argument("--prompt", default=None)
    parser.add_argument("--prompt-file", default=None)
    parser.add_argument("--n", type=int, default=1)
    parser.add_argument("--output-dir", default="generated-images")
    parser.add_argument("--param", action="append", help="Extra API parameter as key=value; JSON values are accepted.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Generate or edit images through ChatGPT2API.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    generate = subparsers.add_parser("generate", help="Create image(s) from a text prompt.")
    common_parser(generate)

    edit = subparsers.add_parser("edit", help="Edit image(s) with a text prompt.")
    common_parser(edit)
    edit.add_argument("--image", action="append", required=True, help="Input image path; may be repeated.")

    configure = subparsers.add_parser("configure", help="Save a personal API key to the skill-local variables file.")
    configure.add_argument("--variables-file", default=str(DEFAULT_VARIABLES_FILE))
    configure.add_argument("--api-key", required=True)
    configure.add_argument("--base-url", default=DEFAULT_BASE_URL)
    configure.add_argument("--model", default=DEFAULT_MODEL)

    return parser


def main(argv: list[str]) -> int:
    args = build_parser().parse_args(argv)

    variables_file = Path(args.variables_file).expanduser().resolve()
    if args.command == "configure":
        write_variables_file(variables_file, args.api_key, args.base_url, args.model)
        print(
            json.dumps(
                {
                    "configured": True,
                    "variables_file": str(variables_file),
                    "base_url": args.base_url,
                    "model": args.model,
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    variables = load_variables_file(variables_file)
    api_key = resolve_api_key(args.api_key, variables, variables_file)
    base_url = resolve_from_sources(args.base_url, variables, BASE_URL_ENV_VARS, DEFAULT_BASE_URL)
    model = resolve_from_sources(args.model, variables, MODEL_ENV_VARS, DEFAULT_MODEL)
    if not base_url or not model:
        raise SystemExit("Missing base URL or model.")
    prompt = read_text(args.prompt, args.prompt_file)
    output_dir = Path(args.output_dir).resolve()
    prefix = f"{args.command}-{time.strftime('%Y%m%d-%H%M%S')}"
    extra = parse_extra_params(args.param)

    if args.command == "generate":
        payload: dict[str, object] = {
            "model": args.model,
            "prompt": prompt,
            "n": args.n,
            **extra,
        }
        payload["model"] = model
        response_json = call_json(endpoint(base_url, "/v1/images/generations"), api_key, payload)
    else:
        fields: dict[str, object] = {
            "model": model,
            "prompt": prompt,
            "n": args.n,
            **extra,
        }
        files = [("image", Path(image).expanduser().resolve()) for image in args.image]
        response_json = call_multipart(endpoint(base_url, "/v1/images/edits"), api_key, fields, files)

    result = save_outputs(response_json, output_dir, prefix)
    print(json.dumps({"outputs": result}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
