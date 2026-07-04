---
name: chatgpt2api-imagegen
description: Generate and edit raster images through the user's custom ChatGPT2API-compatible image API at chat.codexcli.club. Use when the user asks for 文生图, 图生图, 生图, image generation, image edits, posters, thumbnails, product visuals, or explicitly says to use their own API instead of the official imagegen skill.
---

# ChatGPT2API ImageGen

## Core Rules

- Use the user's custom API, not the official `imagegen` skill or official image generation tools, unless the user explicitly overrides this.
- Default base URL: `https://chat.codexcli.club`.
- Default model: `gpt-image-2`.
- Text-to-image endpoint: `POST /v1/images/generations` with JSON.
- Image-edit endpoint: `POST /v1/images/edits` with multipart form data.
- Prefer the skill-local variable file at `<skill-dir>/variables.env` so users do not need to set a key every time.
- Resolve generation API keys in this order: explicit `--api-key`, `<skill-dir>/variables.env`, `CHAT_CODEXCLI_API_KEY`, `CHATGPT2API_IMAGE_API_KEY`, then `OPENAI_API_KEY`.
- Do not print the full API key in logs or final responses. Redact it if it must be referenced.
- Save generated files into the user's workspace, then return absolute file paths and Markdown image previews when possible.

## Key Setup

If no API key is configured, guide the user to [https://chat.codexcli.club/api-keys/](https://chat.codexcli.club/api-keys/) to create a personal API key, then ask them to paste the key back into the chat.

When the user provides the key, create the skill-local variable file for them:

```bash
python "<skill-dir>/scripts/chatgpt2api_image.py" configure \
  --api-key "<personal-api-key>"
```

This writes `<skill-dir>/variables.env` with:

```dotenv
CHAT_CODEXCLI_API_KEY="<personal-api-key>"
CHAT_CODEXCLI_BASE_URL="https://chat.codexcli.club"
CHAT_CODEXCLI_IMAGE_MODEL="gpt-image-2"
```

After configuration, run image generation without passing `--api-key`.

## Preferred Workflow

Use the bundled script for reliable calls and output handling:

```bash
python "<skill-dir>/scripts/chatgpt2api_image.py" generate \
  --prompt "一张极简产品海报" \
  --output-dir "<workspace>/generated-images"
```

For image edits:

```bash
python "<skill-dir>/scripts/chatgpt2api_image.py" edit \
  --prompt "改成赛博朋克夜景" \
  --image "<workspace>/input.png" \
  --output-dir "<workspace>/generated-images"
```

Pass `--api-key` only when configuring the variable file or when the user explicitly wants a one-off override.

## Direct Curl Reference

Text-to-image:

```bash
curl https://chat.codexcli.club/v1/images/generations \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <personal-api-key>" \
  -d '{"model":"gpt-image-2","prompt":"一张极简产品海报","n":1}'
```

Image edit:

```bash
curl https://chat.codexcli.club/v1/images/edits \
  -H "Authorization: Bearer <personal-api-key>" \
  -F "model=gpt-image-2" \
  -F "prompt=改成赛博朋克夜景" \
  -F "image=@./input.png"
```

When using PowerShell, prefer a single-line curl command or PowerShell backticks for line continuation. Do not use a Unix backslash followed by a space before `-H`.

## Script Notes

- Use `--param key=value` to pass extra API fields such as `size=1024x1024`, `quality=high`, or provider-specific options.
- The script writes a `response.json` manifest and downloads/saves returned `b64_json`, `url`, or data-URL image outputs.
- If the API returns only remote URLs and they cannot be downloaded, include the URLs in the final answer.
- If no API key can be resolved, do not continue generation. Tell the user to create a key at `https://chat.codexcli.club/api-keys/`, paste it into chat, and then configure `variables.env` for them.
