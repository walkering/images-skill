# ChatGPT2API ImageGen Skill

Codex skill for generating and editing images through a custom ChatGPT2API-compatible image API.

This skill uses `https://chat.codexcli.club` by default and calls:

- `POST /v1/images/generations` for text-to-image
- `POST /v1/images/edits` for image-to-image edits

It is designed to use your own personal API key from `chat.codexcli.club`, not the official image generation skill.

## Install

Clone this repository into your Codex skills directory:

```bash
git clone https://github.com/walkering/images-skill.git ~/.codex/skills/chatgpt2api-imagegen
```

On Windows PowerShell:

```powershell
git clone https://github.com/walkering/images-skill.git "$env:USERPROFILE/.codex/skills/chatgpt2api-imagegen"
```

Restart Codex after installing so the skill can be discovered.

## Configure

Create a personal API key at:

https://chat.codexcli.club/api-keys/

Then save it into the skill-local variable file:

```bash
python ~/.codex/skills/chatgpt2api-imagegen/scripts/chatgpt2api_image.py configure \
  --api-key "<personal-api-key>"
```

On Windows PowerShell:

```powershell
python "$env:USERPROFILE/.codex/skills/chatgpt2api-imagegen/scripts/chatgpt2api_image.py" configure --api-key "<personal-api-key>"
```

This creates `variables.env` inside the skill directory. The file is ignored by Git and should not be committed.

## Usage

Text-to-image:

```bash
python ~/.codex/skills/chatgpt2api-imagegen/scripts/chatgpt2api_image.py generate \
  --prompt "A minimal product poster" \
  --output-dir ./generated-images
```

Image edit:

```bash
python ~/.codex/skills/chatgpt2api-imagegen/scripts/chatgpt2api_image.py edit \
  --prompt "Turn this into a cyberpunk night scene" \
  --image ./input.png \
  --output-dir ./generated-images
```

Extra API parameters can be passed as `key=value`:

```bash
python ~/.codex/skills/chatgpt2api-imagegen/scripts/chatgpt2api_image.py generate \
  --prompt "A clean app icon" \
  --param size=1024x1024 \
  --param quality=high
```

## Key Resolution Order

The script resolves API keys in this order:

1. `--api-key`
2. `variables.env` in the skill directory
3. `CHAT_CODEXCLI_API_KEY`
4. `CHATGPT2API_IMAGE_API_KEY`
5. `OPENAI_API_KEY`

If no key is found, the skill will guide the user to create one at `https://chat.codexcli.club/api-keys/`.

## Repository Layout

```text
.
├── SKILL.md
├── agents/
│   └── openai.yaml
├── scripts/
│   └── chatgpt2api_image.py
└── README.md
```

## Safety

Do not commit `variables.env`, `.env`, generated images, or cache files. They are excluded by `.gitignore`.
