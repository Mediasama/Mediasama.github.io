#!/bin/bash

echo "[~] Проверка зависимостей..."
pip install requests python-dotenv

echo "[+] Запуск бота в фоновом режиме..."
# Запуск скрипта с перенаправлением вывода в лог и защитой от закрытия сессии (nohup)
nohup python3 roblox_hunter.py > bot_output.log 2>&1 &

echo "[+] Бот успешно запущен!"
echo "[~] Чтобы посмотреть логи, введите: tail -f bot_output.log"
echo "[~] Чтобы остановить бота, введите: pkill -f roblox_hunter.py"
