# crypto.py
from cryptography.fernet import Fernet, InvalidToken

class Crypto:
    def __init__(self):
        # VALID FIXED KEY - same on both instances
        key = b'p0xk2sPfWkq64Pu8RIlhXSXbRkTSr68c3e3nuLL_1yo='
        print(f"[Crypto] LOADED KEY: {key[:20]}... (len={len(key)})")
        self.cipher = Fernet(key)

    def encrypt(self, data: bytes) -> bytes:
        return self.cipher.encrypt(data)

    def decrypt(self, data: bytes) -> bytes:
        try:
            return self.cipher.decrypt(data)
        except InvalidToken:
            print("[Crypto] Invalid token - key mismatch or corrupted packet")
            return b"[Decryption failed]"