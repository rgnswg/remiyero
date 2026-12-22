import time

from app.anti_spam import AntiSpamManager, BURST_THRESHOLD


def test_duplicate_command_throttling_respects_reply_target():
    mgr = AntiSpamManager()

    # First /poke replying to message 10 -> allowed
    assert mgr.is_command_throttled(user_id=1, chat_id=-100, command_text="/poke", reply_to_msg_id=10) is False

    # Immediate duplicate /poke replying to the SAME message 10 -> dropped
    assert mgr.is_command_throttled(user_id=1, chat_id=-100, command_text="/poke", reply_to_msg_id=10) is True

    # /poke replying to a DIFFERENT message 11 -> allowed!
    assert mgr.is_command_throttled(user_id=1, chat_id=-100, command_text="/poke", reply_to_msg_id=11) is False


def test_distinct_commands_not_blocked_until_burst_threshold():
    mgr = AntiSpamManager()

    # First (BURST_THRESHOLD - 1) distinct commands should be allowed
    for i in range(BURST_THRESHOLD - 1):
        assert mgr.is_command_throttled(user_id=2, chat_id=-200, command_text=f"/cmd{i}") is False

    # The BURST_THRESHOLD-th rapid command triggers lockout
    assert mgr.is_command_throttled(user_id=2, chat_id=-200, command_text="/cmd_burst") is True

    # Subsequent commands during lockout are dropped
    assert mgr.is_command_throttled(user_id=2, chat_id=-200, command_text="/help") is True


def test_poke_cooldown_window_suppresses_and_expires():
    mgr = AntiSpamManager()

    assert mgr.is_poke_in_cooldown(user_id=5, target_handle="~Alice") is False

    mgr.record_poke_cooldown(user_id=5, target_handle="@alice", duration_seconds=5.0)
    assert mgr.is_poke_in_cooldown(user_id=5, target_handle="ALICE") is True
    assert mgr.is_poke_in_cooldown(user_id=5, target_handle="bob") is False

    # Simulate expiry
    mgr._poke_cooldown_tracker[(5, "alice")] = time.time() - 1.0
    assert mgr.is_poke_in_cooldown(user_id=5, target_handle="alice") is False
