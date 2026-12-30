# Siri
It is my personal interst project where I miss siri in my laptop...so, I wanna talk with siri while using my laptop
Siri is a local-first personal assistant for Windows. Phase 2 provides the custom-painted PySide6 orb shell and isolated gallery mode. Voice, audio, and Ollama behavior are intentionally deferred to their specified phases.

# Ms. Minutes – AI-Powered Desktop Voice Assistant

**Ms. Minutes** is a local-first AI desktop voice assistant for Windows, designed to understand natural-language instructions and help users interact with their computers through voice and an LLM-powered command system.

The project combines local language models, speech recognition, and controlled Windows system operations to create a practical desktop assistant.

## Core Technologies

- **Python** – Core application development
- **Ollama + Qwen3 (4B)** – Local LLM inference
- **faster-whisper** – Speech-to-text processing
- **PySide6** – Desktop user interface
- **Windows APIs / pycaw** – System-level interactions

## Architecture

The application follows a modular execution architecture:

`CommandService → Policy → Executor → Verification`

- **CommandService:** Processes user instructions.
- **Policy:** Validates requested actions.
- **Executor:** Performs approved operations.
- **Verification:** Checks execution results.

## Key Features

- Local LLM-powered natural-language command understanding.
- Speech recognition using faster-whisper.
- Windows system control integration.
- Modular command and plugin architecture.
- Policy-based action validation.
- Confirmation mechanisms for sensitive operations.
- Local-first design with Ollama.

## Project Structure

```text
Ms-Minutes/
├── app/
│   ├── ai/
│   ├── applications/
│   ├── commands/
│   ├── core/
│   ├── plugins/
│   ├── security/
│   ├── storage/
│   ├── system_controls/
│   ├── timers/
│   ├── ui/
│   └── voice/
├── assets/
├── docs/
├── scripts/
├── tests/
├── ARCHITECTURE.md
├── DECISIONS.md
├── requirements.txt
└── pyproject.toml
```

## Getting Started

1. Install Python and [Ollama](https://ollama.com/).
2. Install the project dependencies:

```bash
pip install -r requirements.txt
```

3. Pull the local model:

```bash
ollama pull qwen3:4b
```

4. Copy `config.example.toml` to `config.toml` and configure local settings.

5. Run the project using its application entry point.

## Testing

```bash
python -m unittest discover -s tests -v
```

## Development Philosophy

Ms. Minutes focuses on local AI inference, modular software architecture, controlled tool execution, and verification rather than blindly executing LLM-generated commands.

**Status:** Active development.


