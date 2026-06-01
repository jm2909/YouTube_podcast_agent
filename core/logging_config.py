from __future__ import annotations
import logging, os, sys
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler
from pathlib import Path

def setup_logging(log_level="INFO", log_dir="./logs", log_file="podcast_agent.log",
                  rotation="daily", max_bytes=10_485_760, backup_count=7) -> None:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    log_path = os.path.join(log_dir, log_file)
    level    = getattr(logging, log_level.upper(), logging.INFO)
    fmt      = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)-35s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    root = logging.getLogger()
    root.setLevel(level)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(level); ch.setFormatter(fmt); root.addHandler(ch)
    fh = (RotatingFileHandler(log_path, maxBytes=max_bytes, backupCount=backup_count, encoding="utf-8")
          if rotation == "size" else
          TimedRotatingFileHandler(log_path, when="midnight", backupCount=backup_count, encoding="utf-8"))
    fh.setLevel(level); fh.setFormatter(fmt); root.addHandler(fh)
    for noisy in ("httpx", "httpcore", "urllib3", "asyncio", "multipart", "whisper"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    logging.getLogger(__name__).info("Logging ready — level=%s  file=%s", log_level, log_path)

def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
