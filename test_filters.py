import unittest
from unittest.mock import MagicMock, patch
import os

# Устанавливаем фиктивные переменные окружения для теста
os.environ["BOT_TOKEN"] = "mock_token"
os.environ["CHAT_ID"] = "mock_id"

from roblox_hunter import RobloxHunter

class TestRobloxHunter(unittest.TestCase):
    def setUp(self):
        with patch.object(RobloxHunter, '_load_db', return_value=set()):
            self.hunter = RobloxHunter()
            self.hunter.send_telegram_message = MagicMock(return_value=True)
            self.hunter._save_to_db = MagicMock()

    def test_filter_matching_game(self):
        game = {
            "placeId": "123",
            "name": "Trending Game",
            "playerCount": 1000,
            "playerCount24hAgo": 400, # Используем новый ключ
            "likes": 950,
            "dislikes": 50
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_called_once()
        self.hunter._save_to_db.assert_called_with("123")

    def test_filter_too_few_players(self):
        game = {
            "placeId": "124",
            "name": "Few Players",
            "playerCount": 200,
            "playerCount24hAgo": 50,
            "likes": 100,
            "dislikes": 0
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

    def test_filter_low_rating(self):
        game = {
            "placeId": "126",
            "name": "Bad Game",
            "playerCount": 1000,
            "playerCount24hAgo": 400,
            "likes": 800,
            "dislikes": 200
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

    def test_filter_slow_growth(self):
        game = {
            "placeId": "127",
            "name": "Slow Growth",
            "playerCount": 1000,
            "playerCount24hAgo": 800,
            "likes": 1000,
            "dislikes": 0
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

if __name__ == '__main__':
    unittest.main()
