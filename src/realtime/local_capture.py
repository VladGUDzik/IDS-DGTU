from __future__ import annotations

import queue
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator


def tshark_path() -> str | None:
    return shutil.which("tshark")


def tshark_available() -> bool:
    return tshark_path() is not None


@dataclass
class _FlowState:
    init_src: str
    init_dst: str
    init_sport: int
    init_dport: int
    proto: str
    first_ts: float
    last_ts: float
    sbytes: int = 0
    dbytes: int = 0
    spkts: int = 0
    dpkts: int = 0
    syn: int = 0
    ack: int = 0


def _endpoint_pair(sip: str, sport: int, dip: str, dport: int) -> frozenset[tuple[str, int]]:
    return frozenset({(sip, sport), (dip, dport)})


class LocalWindowsFlowSource:
    """
    Захват трафика на Windows через tshark (Wireshark CLI), агрегация в flow для flow_heuristic.
    """

    def __init__(self, config: dict):
        rc = config.get("realtime", {}).get("local_capture", {})
        self._iface = str(rc.get("interface", "1"))
        self._idle_sec = float(rc.get("idle_flush_sec", 1.5))
        self._tshark = rc.get("tshark_path") or tshark_path()
        self._proc: subprocess.Popen[str] | None = None
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()
        self._out_q: queue.Queue[dict | None] = queue.Queue(maxsize=5000)

    def stop(self) -> None:
        self._stop.set()
        if self._proc and self._proc.poll() is None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=3.0)
            except Exception:
                try:
                    self._proc.kill()
                except Exception:
                    pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self._proc = None
        self._thread = None

    def stream(self) -> Iterator[dict]:
        exe = self._tshark
        if not exe or (not Path(exe).is_file() and not shutil.which(exe)):
            return iter(())

        self._stop.clear()
        self._thread = threading.Thread(target=self._run_capture, daemon=True)
        self._thread.start()
        try:
            while not self._stop.is_set():
                try:
                    item = self._out_q.get(timeout=0.5)
                except queue.Empty:
                    continue
                if item is None:
                    break
                yield item
        finally:
            self.stop()

    def _run_capture(self) -> None:
        cmd = [
            str(self._tshark),
            "-i",
            self._iface,
            "-l",
            "-n",
            "-q",
            "-Y",
            "ip",
            "-T",
            "fields",
            "-E",
            "separator=|",
            "-e",
            "frame.time_epoch",
            "-e",
            "ip.src",
            "-e",
            "ip.dst",
            "-e",
            "tcp.srcport",
            "-e",
            "tcp.dstport",
            "-e",
            "udp.srcport",
            "-e",
            "udp.dstport",
            "-e",
            "ip.proto",
            "-e",
            "frame.len",
            "-e",
            "tcp.flags.syn",
            "-e",
            "tcp.flags.ack",
        ]
        creationflags = 0
        if hasattr(subprocess, "CREATE_NO_WINDOW"):
            creationflags = subprocess.CREATE_NO_WINDOW  # type: ignore[attr-defined]
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
                creationflags=creationflags,
            )
        except OSError:
            self._out_q.put(None)
            return

        flows: dict[tuple[str, frozenset[tuple[str, int]]], _FlowState] = {}
        last_emit_check = time.monotonic()

        assert self._proc.stdout is not None
        for raw in self._proc.stdout:
            if self._stop.is_set():
                break
            line = raw.strip()
            if not line or "|" not in line:
                continue
            parts = line.split("|")
            while len(parts) < 11:
                parts.append("")
            (
                ts_s,
                src_s,
                dst_s,
                tcps_s,
                tcpd_s,
                udps_s,
                udpd_s,
                proto_s,
                flen_s,
                syn_s,
                ack_s,
            ) = parts[:11]
            try:
                ts = float(ts_s)
                proto_n = int(proto_s) if proto_s else -1
                flen = int(flen_s) if flen_s else 0
            except ValueError:
                continue

            if proto_n == 6:
                proto = "tcp"
            elif proto_n == 17:
                proto = "udp"
            else:
                continue

            try:
                sp = int(tcps_s) if tcps_s else (int(udps_s) if udps_s else 0)
                dp = int(tcpd_s) if tcpd_s else (int(udpd_s) if udpd_s else 0)
            except ValueError:
                continue
            if not src_s or not dst_s:
                continue

            ep = _endpoint_pair(src_s, sp, dst_s, dp)
            key = (proto, ep)

            if key not in flows:
                flows[key] = _FlowState(
                    init_src=src_s,
                    init_dst=dst_s,
                    init_sport=sp,
                    init_dport=dp,
                    proto=proto,
                    first_ts=ts,
                    last_ts=ts,
                )
            st = flows[key]
            st.last_ts = ts
            payload = max(flen - 40, 0) if flen > 40 else flen

            if src_s == st.init_src and dst_s == st.init_dst:
                st.sbytes += payload
                st.spkts += 1
            elif src_s == st.init_dst and dst_s == st.init_src:
                st.dbytes += payload
                st.dpkts += 1

            if proto == "tcp":
                if syn_s == "1":
                    st.syn += 1
                if ack_s == "1":
                    st.ack += 1

            now_m = time.monotonic()
            if now_m - last_emit_check > 0.25:
                last_emit_check = now_m
                self._flush_idle(flows)

        self._flush_all(flows)
        self._out_q.put(None)

    def _flush_idle(self, flows: dict[Any, _FlowState]) -> None:
        wall = time.time()
        to_del: list[Any] = []
        for key, st in list(flows.items()):
            if wall - st.last_ts > self._idle_sec:
                self._emit_flow(st)
                to_del.append(key)
        for k in to_del:
            del flows[k]

    def _flush_all(self, flows: dict[Any, _FlowState]) -> None:
        for st in list(flows.values()):
            self._emit_flow(st)
        flows.clear()

    def _emit_flow(self, st: _FlowState) -> None:
        dur = max(st.last_ts - st.first_ts, 1e-6)
        well_known = {20, 21, 22, 25, 53, 80, 443, 445, 3389, 8080, 8000}
        dst_port = 0
        for p in (st.init_sport, st.init_dport):
            if p in well_known:
                dst_port = p
                break
        if dst_port == 0:
            dst_port = max(st.init_sport, st.init_dport, 0)
        svc = (
            "http"
            if dst_port in (80, 8080, 8000, 443)
            else "ssh"
            if dst_port == 22
            else "dns"
            if dst_port == 53
            else "other"
        )
        ev = {
            "__schema": "flow_v1",
            "srcip": st.init_src,
            "dstip": st.init_dst,
            "dst_port": int(dst_port),
            "proto": st.proto,
            "service": svc,
            "dur": float(dur),
            "sbytes": int(st.sbytes),
            "dbytes": int(st.dbytes),
            "spkts": int(st.spkts),
            "dpkts": int(st.dpkts),
            "flags_syn": int(st.syn),
            "flags_ack": int(st.ack),
        }
        try:
            self._out_q.put_nowait(ev)
        except queue.Full:
            pass
