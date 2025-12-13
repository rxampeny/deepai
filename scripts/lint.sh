#!/bin/bash
# Run linting checks without modifying code

set -e

echo "🔍 Running code quality checks..."
echo ""

echo "📦 Checking import order with isort..."
uv run isort --check-only backend/ main.py
echo "✅ Import order is correct"
echo ""

echo "⬛ Checking code formatting with black..."
uv run black --check backend/ main.py
echo "✅ Code formatting is correct"
echo ""

echo "🔎 Running flake8..."
uv run flake8 backend/ main.py
echo "✅ No linting issues found"
echo ""

echo "✅ All linting checks passed!"
