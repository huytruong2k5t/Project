#!/usr/bin/env python3
"""Capture UART log at 115200 8N1 (no flow control) until HW_DONE or timeout."""

from __future__ import annotations

import argparse
import ctypes
from ctypes import wintypes
from pathlib import Path
import re
import sys
import time


def read_via_pyserial(port: str, baud: int, out_path: Path, timeout_s: float) -> str:
    import serial  # type: ignore

    ser = serial.Serial(
        port=port,
        baudrate=baud,
        bytesize=8,
        parity="N",
        stopbits=1,
        timeout=0.1,
        rtscts=False,
        dsrdtr=False,
    )
    ser.reset_input_buffer()
    chunks: list[str] = []
    deadline = time.monotonic() + timeout_s
    try:
        with out_path.open("w", encoding="utf-8", newline="\n") as logf:
            while time.monotonic() < deadline:
                raw = ser.read(4096)
                if raw:
                    txt = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "")
                    sys.stdout.write(txt)
                    sys.stdout.flush()
                    logf.write(txt)
                    logf.flush()
                    chunks.append(txt)
                    if "HW_DONE" in "".join(chunks):
                        break
    finally:
        ser.close()
    return "".join(chunks)


class DCB(ctypes.Structure):
    _fields_ = [
        ("DCBlength", wintypes.DWORD),
        ("BaudRate", wintypes.DWORD),
        ("fBits", wintypes.DWORD),
        ("wReserved", wintypes.WORD),
        ("XonLim", wintypes.WORD),
        ("XoffLim", wintypes.WORD),
        ("ByteSize", wintypes.BYTE),
        ("Parity", wintypes.BYTE),
        ("StopBits", wintypes.BYTE),
        ("XonChar", ctypes.c_char),
        ("XoffChar", ctypes.c_char),
        ("ErrorChar", ctypes.c_char),
        ("EofChar", ctypes.c_char),
        ("EvtChar", ctypes.c_char),
        ("wReserved1", wintypes.WORD),
    ]


class COMMTIMEOUTS(ctypes.Structure):
    _fields_ = [
        ("ReadIntervalTimeout", wintypes.DWORD),
        ("ReadTotalTimeoutMultiplier", wintypes.DWORD),
        ("ReadTotalTimeoutConstant", wintypes.DWORD),
        ("WriteTotalTimeoutMultiplier", wintypes.DWORD),
        ("WriteTotalTimeoutConstant", wintypes.DWORD),
    ]


def read_via_win32(port: str, baud: int, out_path: Path, timeout_s: float) -> str:
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.GetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(DCB)]
    k32.GetCommState.restype = wintypes.BOOL
    k32.SetCommState.argtypes = [wintypes.HANDLE, ctypes.POINTER(DCB)]
    k32.SetCommState.restype = wintypes.BOOL
    k32.SetCommTimeouts.argtypes = [wintypes.HANDLE, ctypes.POINTER(COMMTIMEOUTS)]
    k32.SetCommTimeouts.restype = wintypes.BOOL
    k32.PurgeComm.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.PurgeComm.restype = wintypes.BOOL
    k32.ReadFile.argtypes = [
        wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p,
    ]
    k32.ReadFile.restype = wintypes.BOOL
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.CloseHandle.restype = wintypes.BOOL

    GENERIC_READ_WRITE = 0x80000000 | 0x40000000
    OPEN_EXISTING = 3
    INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
    PURGE_RXCLEAR = 0x0008

    dev_name = f"\\\\.\\{port}"
    handle = k32.CreateFileW(dev_name, GENERIC_READ_WRITE, 0, None, OPEN_EXISTING, 0, None)
    if handle == INVALID_HANDLE_VALUE:
        raise OSError(f"Cannot open serial port {port} (WinError {ctypes.get_last_error()})")

    chunks: list[str] = []
    try:
        dcb = DCB()
        dcb.DCBlength = ctypes.sizeof(DCB)
        if not k32.GetCommState(handle, ctypes.byref(dcb)):
            raise OSError(f"GetCommState failed ({ctypes.get_last_error()})")
        dcb.BaudRate = baud
        dcb.ByteSize = 8
        dcb.Parity = 0
        dcb.StopBits = 0
        dcb.fBits = 1  # fBinary=1, all hardware/software flow control disabled
        if not k32.SetCommState(handle, ctypes.byref(dcb)):
            raise OSError(f"SetCommState failed ({ctypes.get_last_error()})")

        timeouts = COMMTIMEOUTS(10, 0, 50, 0, 50)
        k32.SetCommTimeouts(handle, ctypes.byref(timeouts))
        k32.PurgeComm(handle, PURGE_RXCLEAR)

        buf = ctypes.create_string_buffer(4096)
        nread = wintypes.DWORD(0)
        deadline = time.monotonic() + timeout_s
        with out_path.open("w", encoding="utf-8", newline="\n") as logf:
            while time.monotonic() < deadline:
                ok = k32.ReadFile(handle, buf, 4096, ctypes.byref(nread), None)
                if ok and nread.value > 0:
                    raw = buf.raw[: nread.value]
                    txt = raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "")
                    sys.stdout.write(txt)
                    sys.stdout.flush()
                    logf.write(txt)
                    logf.flush()
                    chunks.append(txt)
                    if "HW_DONE" in "".join(chunks):
                        break
    finally:
        k32.CloseHandle(handle)
    return "".join(chunks)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("port", help="Serial port name, e.g. COM5")
    ap.add_argument("out_log", type=Path, help="Output log path")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--timeout", type=float, default=120.0)
    args = ap.parse_args()

    args.out_log.parent.mkdir(parents=True, exist_ok=True)

    try:
        import serial  # noqa: F401

        full = read_via_pyserial(args.port, args.baud, args.out_log, args.timeout)
    except ImportError:
        full = read_via_win32(args.port, args.baud, args.out_log, args.timeout)

    if "HW_DONE" not in full:
        print("ERROR: timed out waiting for HW_DONE", file=sys.stderr)
        return 1
    if not re.search(r"HW_RESULT\s+total=\d+\s+pass=\d+\s+fail=0\b", full):
        print("ERROR: HW_RESULT fail != 0 or missing", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
