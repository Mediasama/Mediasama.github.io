import requests
import time
import json
import os
import logging
import re
from datetime import datetime
from dotenv import load_dotenv

# Загрузка переменных из .env файла
load_dotenv()

# --- КОНСТАНТЫ АВТОРИЗАЦИИ (Берутся из .env) ---
BOT_TOKEN = os.getenv("BOT_TOKEN")
CHAT_ID = os.getenv("CHAT_ID")

# --- НАСТРОЙКИ API И ФИЛЬТРОВ ---
API_URL = "https://api.romonitorstats.com/v1/trending/games"
CHECK_INTERVAL = 1800  # 30 минут
RETRY_INTERVAL = 300   # 5 минут при ошибке

# Настройки фильтров
MIN_PLAYERS = 300
MAX_PLAYERS = 4000
MIN_LIKE_RATIO = 90.0
MIN_GROWTH_RATE = 2.0

# Маппинг ключей API
KEY_PLACE_ID = "placeId"
KEY_NAME = "name"
KEY_PLAYERS_CURRENT = "playerCount"
KEY_PLAYERS_24H = "playerCount24hAgo"
KEY_LIKES = "likes"
KEY_DISLIKES = "dislikes"

# --- ЛОГИРОВАНИЕ ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger("RobloxHunter")

# Путь к базе данных уведомленных игр
DB_FILE = "notified_games.txt"

def escape_markdown(text):
    """Экранирует специальные символы Markdown V1."""
    if not text:
        return ""
    # Для MarkdownV1 нужно экранировать _, *, [, `
    return re.sub(r'([_*\[`])', r'\\\1', str(text))

class RobloxHunter:
    def __init__(self):
        if not BOT_TOKEN or not CHAT_ID:
            logger.critical("[!!!] ОШИБКА: BOT_TOKEN или CHAT_ID не найдены в .env файле!")
            # Не выходим сразу, чтобы можно было запустить тесты с моками
            # Но в реальной работе это критично.
        self.notified_games = self._load_db()

    def _load_db(self):
        """Загружает список уже отправленных PlaceID из файла."""
        if not os.path.exists(DB_FILE):
            return set()
        try:
            with open(DB_FILE, "r") as f:
                return set(line.strip() for line in f if line.strip())
        except Exception as e:
            logger.error(f"[-] Ошибка загрузки БД: {e}")
            return set()

    def _save_to_db(self, place_id):
        """Сохраняет новый PlaceID в файл и в память."""
        self.notified_games.add(str(place_id))
        try:
            with open(DB_FILE, "a") as f:
                f.write(f"{place_id}\n")
        except Exception as e:
            logger.error(f"[-] Ошибка сохранения в БД: {e}")

    def send_telegram_message(self, text):
        """Отправляет сообщение в Telegram."""
        if not BOT_TOKEN or not CHAT_ID:
            return False
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": CHAT_ID,
            "text": text,
            "parse_mode": "Markdown",
            "disable_web_page_preview": False
        }
        try:
            response = requests.post(url, json=payload, timeout=10)
            response.raise_for_status()
            return True
        except Exception as e:
            logger.error(f"[-] Ошибка отправки в Telegram: {e}")
            if response is not None:
                logger.error(f"[-] Ответ Telegram: {response.text}")
            return False

    def fetch_trending_games(self):
        """Получает данные о трендовых играх из API."""
        try:
            logger.info("[~] Запрос к API трендов...")
            response = requests.get(API_URL, timeout=15)
            response.raise_for_status()
            data = response.json()
            if isinstance(data, list):
                return data
            elif isinstance(data, dict) and 'data' in data:
                return data['data']
            else:
                logger.warning("[-] Неизвестный формат ответа API")
                return []
        except Exception as e:
            logger.error(f"[-] Ошибка сети/API: {e}")
            return None

    def process_games(self, games):
        """Обрабатывает список игр, фильтрует и отправляет уведомления."""
        if not games:
            return

        for game in games:
            try:
                place_id = str(game.get(KEY_PLACE_ID) or "")
                name = game.get(KEY_NAME, "Unknown")

                if not place_id or place_id in self.notified_games:
                    continue

                # Безопасное приведение к int (защита от None)
                current_players = int(game.get(KEY_PLAYERS_CURRENT) or 0)
                players_24h = int(game.get(KEY_PLAYERS_24H) or 0)
                likes = int(game.get(KEY_LIKES) or 0)
                dislikes = int(game.get(KEY_DISLIKES) or 0)

                # 1. Фильтр по онлайну
                if not (MIN_PLAYERS <= current_players <= MAX_PLAYERS):
                    continue

                # 2. Фильтр по рейтингу
                total_votes = likes + dislikes
                like_ratio = (likes / total_votes * 100) if total_votes > 0 else 0

                if like_ratio < MIN_LIKE_RATIO:
                    continue

                # 3. Фильтр по росту
                if players_24h > 0:
                    growth_rate = current_players / players_24h
                else:
                    growth_rate = float('inf') if current_players > 0 else 0

                if growth_rate < MIN_GROWTH_RATE:
                    continue

                logger.info(f"[+] Найден самородок: {name} ({place_id})")

                # Экранируем имя для Markdown
                safe_name = escape_markdown(name)

                msg = (
                    f"🔥 *Найден потенциальный хит!*\n"
                    f"🎮 *Название:* {safe_name}\n"
                    f"📈 *Текущий онлайн:* {current_players:,} игроков\n"
                    f"📊 *Скорость роста:* в {growth_rate:.1f} раз за сутки (было: {players_24h})\n"
                    f"👍 *Рейтинг игроков:* {like_ratio:.1f}% ({likes:,} лайков)\n"
                    f"📅 *Статус:* Свежий релиз / Крупный апдейт\n"
                    f"🔗 [ОТКРЫТЬ В ROBLOX](https://www.roblox.com/games/{place_id})"
                )

                if self.send_telegram_message(msg):
                    self._save_to_db(place_id)
                    time.sleep(1)

            except Exception as e:
                logger.error(f"[-] Ошибка при обработке игры {game.get(KEY_PLACE_ID)}: {e}")

    def run(self):
        """Основной цикл работы скрипта."""
        if not BOT_TOKEN or not CHAT_ID:
             logger.critical("[!!!] Бот не может быть запущен без BOT_TOKEN и CHAT_ID в .env")
             return

        logger.info("[+] Скрипт запущен")
        self.send_telegram_message("🤖 Бот-охотник за трендами Roblox успешно запущен в Termux!")

        while True:
            games = self.fetch_trending_games()

            if games is not None:
                logger.info(f"[~] Проверяю базу ({len(games)} игр)...")
                self.process_games(games)
                logger.info(f"[~] Проверка завершена. Сплю {CHECK_INTERVAL // 60} минут.")
                time.sleep(CHECK_INTERVAL)
            else:
                logger.error(f"[-] Сеть недоступна, повтор через {RETRY_INTERVAL // 60} минут.")
                time.sleep(RETRY_INTERVAL)

if __name__ == "__main__":
    hunter = RobloxHunter()
    try:
        hunter.run()
    except KeyboardInterrupt:
        logger.info("[!] Скрипт остановлен.")
    except Exception as e:
        logger.critical(f"[!!!] Критическая ошибка: {e}")
