#!/usr/bin/env bash
# Запуск программы
cd "$(dirname "$0")" || exit 1
exec python3 main.py
