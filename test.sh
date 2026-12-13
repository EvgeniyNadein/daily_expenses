#!/usr/bin/env bash
# Запуск тестов
cd "$(dirname "$0")" || exit 1
exec python3 -m pytest -v
