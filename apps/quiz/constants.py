"""Game rules from the specification (docs §2, §3, §4). Single source of truth."""

from datetime import timedelta

# Question pool
POOL_SIZE_PER_CATEGORY = 40
CHOICES_PER_QUESTION = 4
CHOICE_TEXT_MAX_LENGTH = 200

# Target difficulty mix of a category's pool (easy, medium, hard) and of one game.
POOL_DIFFICULTY_MIX = {1: 14, 2: 16, 3: 10}
GAME_DIFFICULTY_MIX = {1: 7, 2: 8, 3: 5}

# Readability limits for the question bank: a question must be readable in 5 s.
QUESTION_TEXT_MAX_LENGTH = 100
CODE_MAX_LINES = 2
CODE_LINE_MAX_LENGTH = 50
CHOICE_DISPLAY_MAX_LENGTH = 40

# A game
QUESTIONS_PER_GAME = 20
GAME_TTL = timedelta(minutes=30)

# Timing (milliseconds, measured with the server clock)
TIME_LIMIT_MS = 5_000
LATENCY_TOLERANCE_MS = 500

# Scoring
BASE_POINTS = 100
MAX_SPEED_BONUS = 50
MAX_POINTS_PER_QUESTION = BASE_POINTS + MAX_SPEED_BONUS
MAX_GAME_SCORE = QUESTIONS_PER_GAME * MAX_POINTS_PER_QUESTION

# Anti-cheat: a game is suspicious when at least this share of its correct
# answers came faster than SUSPICIOUS_ANSWER_MS (decision from 2026-12-15).
SUSPICIOUS_ANSWER_MS = 100
SUSPICIOUS_CORRECT_RATIO = 0.8

# Nickname
NICKNAME_MIN_LENGTH = 2
NICKNAME_MAX_LENGTH = 15

# Leaderboard
LEADERBOARD_SIZE = 10
