from datetime import datetime, timezone
from sqlalchemy import BigInteger, Column, DateTime, Integer, JSON, String, TypeDecorator

from app.database import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator):
    """DateTime type that always stores and returns timezone-aware UTC datetimes in SQLite."""
    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is not None:
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc)
        return None

    def process_result_value(self, value, dialect):
        if value is not None:
            if value.tzinfo is None:
                return value.replace(tzinfo=timezone.utc)
            return value.astimezone(timezone.utc)
        return None


class UserCorrelation(Base):
    """
    Table to correlate Telegram users with their profiles on RemiliaNET.
    Stores OAuth tokens to keep sessions alive indefinitely (using refresh_token)
    and an extra_data JSON field for future extensibility.
    """
    __tablename__ = "user_correlations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    telegram_id = Column(BigInteger, unique=True, index=True, nullable=False)
    telegram_username = Column(String, nullable=True)
    telegram_first_name = Column(String, nullable=True)

    remilia_handle = Column(String, index=True, nullable=True)
    remilia_display_name = Column(String, nullable=True)

    # Auth tokens to act on behalf of the user
    access_token = Column(String, nullable=True)
    refresh_token = Column(String, nullable=True)
    token_expires_at = Column(UTCDateTime, nullable=True)

    # Extensible JSON field for stats, profiles, etc.
    extra_data = Column(JSON, default=dict, nullable=False)

    created_at = Column(UTCDateTime, default=utc_now, nullable=False)
    updated_at = Column(UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False)

    def __repr__(self) -> str:
        return f"<UserCorrelation tg_id={self.telegram_id} remilia=@{self.remilia_handle}>"


class OAuthSession(Base):
    """
    Temporary sessions to store state and PKCE code_verifier
    while the user completes login on RemiliaNET.
    """
    __tablename__ = "oauth_sessions"

    state = Column(String, primary_key=True)
    telegram_id = Column(BigInteger, nullable=False, index=True)
    code_verifier = Column(String, nullable=False)
    created_at = Column(UTCDateTime, default=utc_now, nullable=False)
    expires_at = Column(UTCDateTime, nullable=False)

    def __repr__(self) -> str:
        return f"<OAuthSession state={self.state} tg_id={self.telegram_id}>"


class PokeRecord(Base):
    """
    Historical log of every poke successfully sent through the bot.
    Enables computing stats between pairs of users and group rankings.
    """
    __tablename__ = "poke_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    from_telegram_id = Column(BigInteger, index=True, nullable=False)
    from_handle = Column(String, index=True, nullable=False)
    target_handle = Column(String, index=True, nullable=False)
    created_at = Column(UTCDateTime, default=utc_now, nullable=False)

    def __repr__(self) -> str:
        return f"<PokeRecord from=@{self.from_handle} to=@{self.target_handle}>"


class ChatSettings(Base):
    """
    Stores configuration for Telegram chats and groups, such as the selected language.
    """
    __tablename__ = "chat_settings"

    chat_id = Column(BigInteger, primary_key=True)
    language = Column(String(10), default="en", nullable=False)
    created_at = Column(UTCDateTime, default=utc_now, nullable=False)
    updated_at = Column(UTCDateTime, default=utc_now, onupdate=utc_now, nullable=False)

    def __repr__(self) -> str:
        return f"<ChatSettings chat_id={self.chat_id} lang={self.language}>"


class EchoPhrase(Base):
    """
    Stores custom silent echo phrases configured per Telegram chat.
    """
    __tablename__ = "echo_phrases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    chat_id = Column(BigInteger, index=True, nullable=False)
    phrase = Column(String, nullable=False)
    created_at = Column(UTCDateTime, default=utc_now, nullable=False)

    def __repr__(self) -> str:
        return f"<EchoPhrase chat_id={self.chat_id} phrase='{self.phrase}'>"


