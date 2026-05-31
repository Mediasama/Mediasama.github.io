import unittest
from unittest.mock import MagicMock, patch
from roblox_hunter import RobloxHunter

class TestRobloxHunter(unittest.TestCase):
    def setUp(self):
        # Mocking persistence to avoid creating files
        with patch.object(RobloxHunter, '_load_db', return_value=set()):
            self.hunter = RobloxHunter()
            self.hunter.send_telegram_message = MagicMock(return_value=True)
            self.hunter._save_to_db = MagicMock()

    def test_filter_matching_game(self):
        # Game that meets all criteria
        game = {
            "placeId": "123",
            "name": "Trending Game",
            "playerCount": 1000,
            "playerCount24h": 400,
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
            "playerCount24h": 50,
            "likes": 100,
            "dislikes": 0
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

    def test_filter_too_many_players(self):
        game = {
            "placeId": "125",
            "name": "Giant Game",
            "playerCount": 5000,
            "playerCount24h": 2000,
            "likes": 10000,
            "dislikes": 100
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

    def test_filter_low_rating(self):
        game = {
            "placeId": "126",
            "name": "Bad Game",
            "playerCount": 1000,
            "playerCount24h": 400,
            "likes": 800,
            "dislikes": 200 # 80%
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

    def test_filter_slow_growth(self):
        game = {
            "placeId": "127",
            "name": "Slow Growth",
            "playerCount": 1000,
            "playerCount24h": 800, # 1.25x
            "likes": 1000,
            "dislikes": 0
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

    def test_deduplication(self):
        self.hunter.notified_games.add("123")
        game = {
            "placeId": "123",
            "name": "Already Notified",
            "playerCount": 1000,
            "playerCount24h": 400,
            "likes": 1000,
            "dislikes": 0
        }
        self.hunter.process_games([game])
        self.hunter.send_telegram_message.assert_not_called()

if __name__ == '__main__':
    unittest.main()
