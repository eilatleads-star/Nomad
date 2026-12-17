"""Configuration. Error messages contain variable names, never values."""
import os
import re
from dataclasses import dataclass
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, reset_tzpath

# Use the pinned tzdata wheel consistently on Linux, macOS and Windows.
reset_tzpath(())


class ConfigError(ValueError):
    pass


def load_dotenv(path: Path = Path('.env')) -> None:
    if not path.exists():
        return
    try:
        for lineno, raw in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            key, sep, value = line.partition('=')
            if not sep or not re.fullmatch(r'[A-Z][A-Z0-9_]*', key.strip()):
                raise ConfigError(f'.env line {lineno}')
            value = value.strip()
            if value[:1] in ('"', "'"):
                if len(value) < 2 or value[-1] != value[0]:
                    raise ConfigError(f'.env line {lineno}')
                value = value[1:-1]
            os.environ.setdefault(key.strip(), value)
    except (OSError, UnicodeError) as exc:
        raise ConfigError('.env unreadable') from exc


def timezone(name: str) -> ZoneInfo:
    if not re.fullmatch(r'(UTC|[A-Za-z][A-Za-z0-9_+\-/]{1,70}/[A-Za-z0-9_+\-/]{1,70})', name):
        raise ConfigError('invalid timezone')
    try:
        return ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError) as exc:
        raise ConfigError('invalid timezone') from exc


def number(key: str, default: int, low: int, high: int) -> int:
    raw = os.getenv(key, str(default))
    if not re.fullmatch(r'[0-9]{1,18}', raw) or not low <= int(raw) <= high:
        raise ConfigError(key)
    return int(raw)


def model_id(key: str, default: str) -> str:
    raw = os.getenv(key, default)
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._:-]{0,127}', raw):
        raise ConfigError(key)
    return raw


def telegram_token() -> str:
    token = os.getenv('TELEGRAM_BOT_TOKEN', '').strip()
    if not re.fullmatch(r'[1-9][0-9]{3,17}:[A-Za-z0-9_-]{20,100}', token):
        raise ConfigError('TELEGRAM_BOT_TOKEN')
    return token


@dataclass(frozen=True, repr=False)
class Config:
    telegram_token: str
    owner: int
    openai_key: str
    db: Path
    tz: str
    fast: str
    deep: str
    daily: int
    monthly: int
    extraction: bool
    output: int
    model_timeout: int

    @classmethod
    def read(cls) -> 'Config':
        token = telegram_token()
        owner = number('TELEGRAM_ALLOWED_USER_ID', 0, 1, (1 << 52) - 1)
        tz = os.getenv('BOT_TIMEZONE', 'UTC')
        timezone(tz)
        extract = os.getenv('AUTO_MEMORY_PROPOSALS', '1')
        if extract not in ('0', '1'):
            raise ConfigError('AUTO_MEMORY_PROPOSALS')
        db = os.getenv('DB_PATH', './data/nomad.sqlite3')
        if not db.strip():
            raise ConfigError('DB_PATH')
        key = os.getenv('OPENAI_API_KEY', '').strip()
        if key and not re.fullmatch(r'[A-Za-z0-9_.-]{10,512}', key):
            raise ConfigError('OPENAI_API_KEY')
        return cls(token, owner, key, Path(db), tz, model_id('OPENAI_FAST_MODEL', 'gpt-6-luna'),
                   model_id('OPENAI_DEEP_MODEL', 'gpt-6.1-terra'), number('API_DAILY_CALL_LIMIT', 24, 0, 500),
                   number('API_MONTHLY_CALL_LIMIT', 400, 0, 10000), extract == '1',
                   number('API_MAX_OUTPUT_TOKENS', 1200, 64, 4000), number('API_TIMEOUT_SECONDS', 35, 3, 90))
