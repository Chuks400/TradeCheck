"""Windows DPAPI-backed storage for a local Gemini API key."""
from __future__ import annotations
import ctypes
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KEY_FILE = ROOT / ".secrets" / "gemini_api_key.dpapi"


class DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD),
                ("pbData", ctypes.POINTER(ctypes.c_ubyte))]


def _input_blob(data: bytes):
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    blob = DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
    return blob, buffer


def _windows_crypto():
    if __import__("os").name != "nt":
        raise RuntimeError("The encrypted local key store currently requires Windows DPAPI.")
    crypt32 = ctypes.WinDLL("Crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("Kernel32", use_last_error=True)
    crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(DATA_BLOB), wintypes.LPCWSTR, ctypes.POINTER(DATA_BLOB),
        wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID,
        wintypes.DWORD, ctypes.POINTER(DATA_BLOB)]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [wintypes.HLOCAL]
    kernel32.LocalFree.restype = wintypes.HLOCAL
    return crypt32, kernel32


def _protect(data: bytes) -> bytes:
    crypt32, kernel32 = _windows_crypto()
    source, keepalive = _input_blob(data)
    target = DATA_BLOB()
    if not crypt32.CryptProtectData(ctypes.byref(source), "TradeCheck Gemini API key",
                                    None, None, None, 0x1, ctypes.byref(target)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)


def _unprotect(data: bytes) -> bytes:
    crypt32, kernel32 = _windows_crypto()
    source, keepalive = _input_blob(data)
    target = DATA_BLOB()
    description = wintypes.LPWSTR()
    if not crypt32.CryptUnprotectData(ctypes.byref(source), ctypes.byref(description),
                                      None, None, None, 0x1, ctypes.byref(target)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)
        if description:
            kernel32.LocalFree(description)


def store_api_key(api_key: str) -> None:
    if not isinstance(api_key, str) or len(api_key.strip()) < 20:
        raise ValueError("The API key is empty or too short.")
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    encrypted = _protect(api_key.strip().encode("utf-8"))
    KEY_FILE.write_bytes(encrypted)


def load_api_key() -> str:
    if not KEY_FILE.exists():
        return ""
    try:
        return _unprotect(KEY_FILE.read_bytes()).decode("utf-8").strip()
    except Exception as exc:
        raise RuntimeError("The locally encrypted Gemini key could not be decrypted for this Windows account.") from exc


def delete_api_key() -> bool:
    if KEY_FILE.exists():
        KEY_FILE.unlink()
        return True
    return False
