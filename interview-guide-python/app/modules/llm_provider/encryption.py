"""API Key AES encryption/decryption for LLM Provider storage."""

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

# 加密密钥，从环境变量读取，默认使用固定密钥（仅开发环境）
_ENCRYPTION_KEY: str | None = None


def _get_key() -> bytes:
    global _ENCRYPTION_KEY
    if _ENCRYPTION_KEY is None:
        _ENCRYPTION_KEY = os.environ.get("API_KEY_ENCRYPTION_SECRET", "interview-guide-default-key-2024")
    return hashlib.sha256(_ENCRYPTION_KEY.encode()).digest()


def encrypt_api_key(plain_text: str) -> str:
    """AES-256-CBC 加密 API Key."""
    key = _get_key()
    iv = os.urandom(16)
    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    encryptor = cipher.encryptor()

    # PKCS7 padding
    block_size = 16
    padding_length = block_size - (len(plain_text) % block_size)
    padded = plain_text + chr(padding_length) * padding_length

    encrypted = encryptor.update(padded.encode()) + encryptor.finalize()
    return base64.b64encode(iv + encrypted).decode()


def decrypt_api_key(encrypted_text: str) -> str:
    """AES-256-CBC 解密 API Key."""
    key = _get_key()
    data = base64.b64decode(encrypted_text)
    iv = data[:16]
    encrypted = data[16:]

    cipher = Cipher(algorithms.AES(key), modes.CBC(iv), backend=default_backend())
    decryptor = cipher.decryptor()
    decrypted = decryptor.update(encrypted) + decryptor.finalize()

    # Remove PKCS7 padding
    padding_length = decrypted[-1]
    return decrypted[:-padding_length].decode()
