# config.py - All important settings in one place

UDP_PORT = 5000                    # Port used for discovery (hello messages)
BROADCAST_INTERVAL = 6             # How often we broadcast (seconds)
PEER_TIMEOUT = 30                  # If no message in 30s, user is offline
import random

TCP_PORT_MIN = 50000
TCP_PORT_MAX = 60000
# config.py (add at bottom)
from cryptography.fernet import Fernet

FERNET_KEY = b'p0xk2sPfWkq64Pu8RIlhXSXbRkTSr68c3e3nuLL_1yo='  #(**For encryption, but due to internet limitations its not done on testing PC**)
# Real way: Fernet.generate_key() → copy output → paste heresss