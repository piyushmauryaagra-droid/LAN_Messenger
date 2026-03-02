# test_crypto.py (create this file in your project folder)
from crypto import Crypto

c = Crypto()
original = b"hello world this is a test"
enc = c.encrypt(original)
dec = c.decrypt(enc)

print("Original:", original)
print("Decrypted:", dec)
print("Match?", dec == original)