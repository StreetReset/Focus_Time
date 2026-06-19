@echo off
uv sync --dev
uv run pyinstaller FocusTime.spec
