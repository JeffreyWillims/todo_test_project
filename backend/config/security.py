import base64
import os
import secrets

from cryptography.fernet import Fernet


class SecretManager:
    """
    KMS-like secret management for production.
    Uses AES-128-CBC (Fernet) implementation.
    """

    @staticmethod
    def get_master_key() -> bytes:
        """
        Получает мастер-ключ из ENV.
        В Dev-режиме генерирует временный (с предупреждением).
        """
        key = os.getenv("SECRET_ENCRYPTION_KEY")
        if not key:
            # Fallback для разработки. В проде это вызовет ошибку в settings.py
            return base64.urlsafe_b64encode(secrets.token_bytes(32))
        return key.encode() if isinstance(key, str) else key

    @classmethod
    def encrypt_bot_token(cls, token: str) -> str:
        """Encrypt token"""
        f = Fernet(cls.get_master_key())
        return f.encrypt(token.encode()).decode()

    @classmethod
    def decrypt_bot_token(cls, encrypted_token: str) -> str:
        """Decrypt token"""
        f = Fernet(cls.get_master_key())
        return f.decrypt(encrypted_token.encode()).decode()
