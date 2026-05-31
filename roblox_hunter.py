import requests
import time
import json
import os
import logging
from datetime import datetime

# --- КОНСТАНТЫ АВТОРИЗАЦИИ ---
BOT_TOKEN = "8955921905:AAEoovnPlqVap5RLkDLcC4gR-Q3YB96Lnao"
CHAT_ID = "8593418538"

# --- НАСТРОЙКИ API И ФИЛЬТРОВ ---
API_URL = "https://api.romonitorstats.com/v1/trending/games"
CHECK_INTERVAL = 1800  # 30 минут
RETRY_INTERVAL = 300   # 5 минут при ошибке

# Настройки фильтров
MIN_PLAYERS = 300
MAX_PLAYERS = 4000
MIN_LIKE_RATIO = 90.0
MIN_GROWTH_RATE = 2.0

# Маппинг ключей API (можно изменить, если формат API другой)
KEY_PLACE_ID = "placeId"
KEY_NAME = "name"
KEY_PLAYERS_CURRENT = "playerCount"
KEY_PLAYERS_24H = "playerCount24h"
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

class RobloxHunter:
    def __init__(self):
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
            return False

    def fetch_trending_games(self):
        """Получает данные о трендовых играх из API."""
        try:
            logger.info("[~] Запрос к API трендов...")
            response = requests.get(API_URL, timeout=15)
            response.raise_for_status()
            data = response.json()
            # Предполагаем, что данные приходят в списке или в поле 'data'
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
                place_id = str(game.get(KEY_PLACE_ID))
                name = game.get(KEY_NAME, "Unknown")

                # Проверка на дубликаты
                if place_id in self.notified_games:
                    continue

                # Извлечение данных для фильтров
                current_players = int(game.get(KEY_PLAYERS_CURRENT, 0))
                players_24h = int(game.get(KEY_PLAYERS_24H, 0))
                likes = int(game.get(KEY_LIKES, 0))
                dislikes = int(game.get(KEY_DISLIKES, 0))

                # 1. Фильтр по онлайну (300 - 4000)
                if not (MIN_PLAYERS <= current_players <= MAX_PLAYERS):
                    continue

                # 2. Фильтр по рейтингу (>90%)
                total_votes = likes + dislikes
                if total_votes > 0:
                    like_ratio = (likes / total_votes) * 100
                else:
                    like_ratio = 0

                if like_ratio < MIN_LIKE_RATIO:
                    continue

                # 3. Фильтр по росту (>2.0x)
                if players_24h > 0:
                    growth_rate = current_players / players_24h
                else:
                    # Если вчера был 0, а сегодня > 300, это огромный рост
                    growth_rate = float('inf') if current_players > 0 else 0

                if growth_rate < MIN_GROWTH_RATE:
                    continue

                # Если все проверки пройдены — отправляем уведомление
                logger.info(f"[+] Найден самородок: {name} ({place_id})")

                msg = (
                    f"🔥 *Найден потенциальный хит!*\n"
                    f"🎮 *Название:* {name}\n"
                    f"📈 *Текущий онлайн:* {current_players:,} игроков\n"
                    f"📊 *Скорость роста:* в {growth_rate:.1f} раз за сутки (было: {players_24h})\n"
                    f"👍 *Рейтинг игроков:* {like_ratio:.1f}% ({likes:,} лайков)\n"
                    f"📅 *Статус:* Свежий релиз / Крупный апдейт\n"
                    f"🔗 [ОТКРЫТЬ В ROBLOX](https://www.roblox.com/games/{place_id})"
                )

                if self.send_telegram_message(msg):
                    self._save_to_db(place_id)
                    # Небольшая пауза между сообщениями, чтобы не спамить Telegram API
                    time.sleep(1)

            except Exception as e:
                logger.error(f"[-] Ошибка при обработке игры {game.get(KEY_PLACE_ID)}: {e}")

    def run(self):
        """Основной цикл работы скрипта."""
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
                logger.error(f"[-] Сеть недоступна или ошибка API, повтор через {RETRY_INTERVAL // 60} минут.")
                time.sleep(RETRY_INTERVAL)

if __name__ == "__main__":
    hunter = RobloxHunter()
    try:
        hunter.run()
    except KeyboardInterrupt:
        logger.info("[!] Скрипт остановлен пользователем.")
    except Exception as e:
        logger.critical(f"[!!!] Критическая ошибка: {e}")
