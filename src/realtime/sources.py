from __future__ import annotations

import json
import queue
import socket
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator

import pandas as pd


class EventSource(ABC):
    @abstractmethod
    def stream(self) -> Iterator[dict]:
        raise NotImplementedError


class DatasetTestSource(EventSource):
    """Режим 2: поток событий из тестовой выборки UNSW-NB15 (как записано в CSV, без «burst»-смеси)."""

    def __init__(self, csv_path: str, loop: bool = True):
        self.csv_path = csv_path
        self.loop = loop

    def stream(self) -> Iterator[dict]:
        df = pd.read_csv(self.csv_path)
        while True:
            for _, row in df.iterrows():
                event = row.to_dict()
                rid = int(event.get("id", 0))
                event["srcip"] = event.get("srcip") or f"10.0.{rid % 250}.{(rid * 3) % 250}"
                event["dstip"] = event.get("dstip") or f"172.16.{(rid * 5) % 250}.{(rid * 7) % 250}"
                event["event_ts"] = time.time()
                yield event
            if not self.loop:
                break


class KaliSocketSource(EventSource):
    """
    Режим 3: одна VM (Kali) — поток JSON-строк по TCP с агента на Kali (Zeek + sender или tools/local_attack_sender).
    Слушает 0.0.0.0:port; первое входящее подключение = поток событий. Никаких данных IDS не генерирует.
    """

    def __init__(self, host: str = "0.0.0.0", port: int = 9999):
        self.host = host
        self.port = port
        self._srv: socket.socket | None = None

    def stop(self) -> None:
        s = self._srv
        self._srv = None
        if s is not None:
            try:
                s.close()
            except OSError:
                pass

    def stream(self) -> Iterator[dict]:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._srv = srv
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind((self.host, self.port))
        srv.listen(1)
        try:
            conn, _ = srv.accept()
        except OSError:
            try:
                srv.close()
            except OSError:
                pass
            return
        with conn:
            buf = b""
            while True:
                chunk = conn.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        yield json.loads(line.decode("utf-8"))
                    except json.JSONDecodeError:
                        continue


# Совместимость со старым именем
VMReadySocketSource = KaliSocketSource


class DeveloperInjectSource(EventSource):
    """
    Очередь событий из консоли разработчика (ручная/демо отправка «пакетов»).
    """

    def __init__(self, max_queue: int = 50_000):
        self._queue: queue.Queue[dict] = queue.Queue(maxsize=max_queue)
        self._stopped = False

    def push(self, event: dict) -> None:
        self._queue.put(dict(event))

    def push_many(self, events: list[dict]) -> None:
        for ev in events:
            self.push(ev)

    def stop(self) -> None:
        self._stopped = True

    def stream(self) -> Iterator[dict]:
        while not self._stopped:
            try:
                yield self._queue.get(timeout=0.3)
            except queue.Empty:
                continue


def local_capture_available(cfg: dict) -> bool:
    rc = cfg.get("realtime", {}).get("local_capture", {})
    p = rc.get("tshark_path")
    if p and Path(str(p)).is_file():
        return True
    from src.realtime.local_capture import tshark_available

    return tshark_available()
