from app.logger import logger


def test_logger_writes_message():
    messages: list[str] = []
    handler_id = logger.add(messages.append, format="{level} - {message}")

    try:
        logger.info("hello logger")
    finally:
        logger.remove(handler_id)

    assert "INFO - hello logger" in messages[0]
