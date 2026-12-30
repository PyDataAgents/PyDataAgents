from __future__ import annotations
from loguru import logger


from pydag.utils.logs.LogStore import LogEntry, LogStore
from pydag.utils.logs.SQLiteLogStore import SQLiteLogStore
from pydag.utils.logs.InMemoryLogStore import InMemoryLogStore

def logstore_sink(message):
    """ """
    record = message.record

    LOGS.add(
        LogEntry(
            timestamp=record["time"].strftime("%Y-%m-%d %H:%M:%S"),
            level=record["level"].name,
            message=record["message"],
            thread=record["thread"].name
        )
    )

def add_memory_logstore(max_entries : int = 1000):
    LOGS.set_store(InMemoryLogStore(max_entries=max_entries))
    logger.add(
        logstore_sink,
        level="DEBUG"
    )

def add_sqlite_logstore(file_name : str = "logs.db"):
    LOGS.set_store(SQLiteLogStore(file_name=file_name))
    logger.add(
        logstore_sink,
        level="DEBUG"
    )

class LogManager:
    """ """

    def __init__(self):
        self._store: LogStore | None = None

    def set_store(self, store: LogStore):
        self._store = store

    def add(self, entry: LogEntry):
        if self._store:
            self._store.add(entry)

    def query(self, text: str = None, level : str = None, limit : int = None, thread : str = None) -> list[LogEntry]:
        if not self._store:
            return []

        return self._store.query(
            text=text,
            level=level,
            limit=limit,
            thread=thread
        )
    
    def get_thread_names(self) -> list[str]:
        return self._store.get_thread_names()

LOGS : LogManager = LogManager()

def log_progress(current, total, width : int = 15, one_line : bool = False):
    progress = current / total
    filled = int(width * progress)
    bar = "█" * filled + "░" * (width - filled)
    if one_line:
        remaining = width - filled
        logger.opt(raw=True, colors=True).info(
            "\rProcessing [<green>{}</><dim>{}</>] {:6.1%}{}",
            "█" * filled,
            "░" * remaining,
            progress,
            "\n" if current == total else ""
        )
    else:
        logger.info("\n\tProcessing [{}] {:6.1%} ({}/{})", bar, progress, current, total)