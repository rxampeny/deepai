#!/bin/bash
# Format code with isort and black

set -e

echo "🎨 Running code formatters..."
echo ""

echo "📦 Running isort..."
uv run isort backend/ main.py
echo ""

echo "⬛ Running black..."
uv run black backend/ main.py
echo ""

echo "✅ Code formatting complete!"
