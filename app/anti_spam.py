import logging
import time
from typing import Any, Callable
from aiogram import BaseMiddleware, types

logger = logging.getLogger("remibot.anti_spam")

# ── Anti-Spam Configuration Constants ─────────────────────────────────
# Cooldown (seconds) before allowing the exact same command (and same reply target) again
DUPLICATE_COMMAND_COOLDOWN: float = 3.0

# Number of rapid command attempts before triggering a penalty lockout
BURST_THRESHOLD: int = 5
BURST_WINDOW: float = 3.0

# Lockout duration (seconds) applied to users who exceed the burst threshold
PENALTY_LOCKOUT_DURATION: float = 8.0

# Short anti-spam window (seconds) to suppress repeated poke attempts AFTER showing a cooldown notice
POKE_COOLDOWN_SPAM_WINDOW: float = 10.0


class AntiSpamManager:
    """
    In-memory state tracker for command throttling and target-specific cooldowns.
    Periodically purges stale entries to prevent memory growth.
    """
    def __init__(self) -> None:
        # (user_id, chat_id) -> (last_command_signature, timestamp)
        self._last_command_text: dict[tuple[int, int], tuple[str, float]] = {}
        # (user_id, chat_id) -> list of timestamps for burst detection
        self._burst_tracker: dict[tuple[int, int], list[float]] = {}
        # (user_id, chat_id) -> penalty expiry timestamp
        self._lockout_tracker: dict[tuple[int, int], float] = {}

        # (user_id, target_handle_lower) -> suppression expiry timestamp
        self._poke_cooldown_tracker: dict[tuple[int, str], float] = {}

        self._last_cleanup = time.time()

    def _cleanup_stale_entries(self) -> None:
        """Removes expired tracking entries every 60 seconds."""
        now = time.time()
        if now - self._last_cleanup < 60.0:
            return
        self._last_cleanup = now

        # Purge lockouts
        self._lockout_tracker = {k: v for k, v in self._lockout_tracker.items() if v > now}
        # Purge poke cooldowns
        self._poke_cooldown_tracker = {k: v for k, v in self._poke_cooldown_tracker.items() if v > now}
        # Purge command text older than 30s
        self._last_command_text = {k: v for k, v in self._last_command_text.items() if now - v[1] < 30.0}
        # Purge bursts
        self._burst_tracker = {
            k: [ts for ts in v if now - ts < BURST_WINDOW]
            for k, v in self._burst_tracker.items()
            if any(now - ts < BURST_WINDOW for ts in v)
        }

    def is_command_throttled(
        self,
        user_id: int,
        chat_id: int,
        command_text: str,
        reply_to_msg_id: int | None = None,
    ) -> bool:
        """
        Determines whether a command should be silently dropped due to spamming.
        Checks:
        1. Active penalty lockout.
        2. Identical repeated command cooldown (within 3s, including reply target).
        3. Rapid command burst limit (>= 5 commands within 3s).
        """
        self._cleanup_stale_entries()
        now = time.time()
        key = (user_id, chat_id)
        clean_text = command_text.strip().lower()
        signature = f"{clean_text}#reply:{reply_to_msg_id or 0}"

        # 1. Check if user is currently under penalty lockout
        lockout_expiry = self._lockout_tracker.get(key)
        if lockout_expiry and now < lockout_expiry:
            logger.info(
                f"[SPAM DROP] User {user_id} in chat {chat_id} is locked out "
                f"({lockout_expiry - now:.1f}s remaining) -> ignored '{clean_text}'"
            )
            return True

        # 2. Check duplicate command cooldown (exact same command + same reply target)
        last_text_entry = self._last_command_text.get(key)
        if last_text_entry:
            last_sig, last_text_time = last_text_entry
            if last_sig == signature and (now - last_text_time) < DUPLICATE_COMMAND_COOLDOWN:
                logger.info(
                    f"[SPAM DROP] User {user_id} repeated '{clean_text}' "
                    f"({now - last_text_time:.1f}s ago)"
                )
                return True

        # 3. Check burst rate
        bursts = [ts for ts in self._burst_tracker.get(key, []) if now - ts < BURST_WINDOW]
        bursts.append(now)
        self._burst_tracker[key] = bursts

        if len(bursts) >= BURST_THRESHOLD:
            self._lockout_tracker[key] = now + PENALTY_LOCKOUT_DURATION
            logger.info(
                f"[SPAM LOCKOUT] User {user_id} triggered lockout for "
                f"{PENALTY_LOCKOUT_DURATION}s in chat {chat_id}"
            )
            return True

        # Update last allowed state
        self._last_command_text[key] = (signature, now)
        return False

    def record_poke_cooldown(
        self,
        user_id: int,
        target_handle: str,
        duration_seconds: float = POKE_COOLDOWN_SPAM_WINDOW,
    ) -> None:
        """
        Registers a short anti-spam suppression window for a poke target AFTER the user
        has already been notified of cooldown, so rapid repeat spam is ignored.
        """
        clean_target = target_handle.strip().lstrip("@").lstrip("~").lower()
        expiry = time.time() + max(duration_seconds, 3.0)
        self._poke_cooldown_tracker[(user_id, clean_target)] = expiry
        logger.info(
            f"[POKE SPAM WINDOW] Suppressing repeat pokes for {duration_seconds:.1f}s: "
            f"user {user_id} -> ~{clean_target}"
        )

    def is_poke_in_cooldown(self, user_id: int, target_handle: str) -> bool:
        """Returns True if the user is within the short anti-spam window for the poke target."""
        clean_target = target_handle.strip().lstrip("@").lstrip("~").lower()
        expiry = self._poke_cooldown_tracker.get((user_id, clean_target))
        if expiry and time.time() < expiry:
            logger.info(
                f"[POKE SPAM DROP] Suppressed repeated poke from {user_id} to ~{clean_target} "
                f"({expiry - time.time():.1f}s left in spam window)"
            )
            return True
        return False


# Global anti-spam manager singleton
anti_spam_manager = AntiSpamManager()


class AntiSpamMiddleware(BaseMiddleware):
    """
    Aiogram middleware that intercepts commands and silently drops them
    if the sender is spamming, repeating identical commands, or exceeding rate limits.
    """
    async def __call__(
        self,
        handler: Callable[[types.TelegramObject, dict[str, Any]], Any],
        event: types.TelegramObject,
        data: dict[str, Any]
    ) -> Any:
        if isinstance(event, types.Message):
            # Only throttle messages that look like bot commands
            text = event.text or ""
            if text.startswith("/"):
                user = event.from_user
                chat = event.chat
                reply_id = event.reply_to_message.message_id if event.reply_to_message else None
                if user and chat:
                    if anti_spam_manager.is_command_throttled(user.id, chat.id, text, reply_to_msg_id=reply_id):
                        # Silently ignore the spam command
                        return None

        return await handler(event, data)


__all__ = [
    "anti_spam_manager",
    "AntiSpamMiddleware",
    "DUPLICATE_COMMAND_COOLDOWN",
    "BURST_THRESHOLD",
    "PENALTY_LOCKOUT_DURATION",
    "POKE_COOLDOWN_SPAM_WINDOW",
]
