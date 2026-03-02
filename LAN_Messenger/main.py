import os
import sys

if __name__ == "__main__" and __package__ is None:
    pkg_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, pkg_root)
    __package__ = "LAN_Messenger"

import tkinter as tk
from tkinter import simpledialog

import random
import socket

from LAN_Messenger.config import UDP_PORT, TCP_PORT_MIN, TCP_PORT_MAX
from LAN_Messenger.discovery import Discovery
from LAN_Messenger.gui import MessengerGUI
from LAN_Messenger.connection import ConnectionManager
from LAN_Messenger.chat_db import ChatDatabase     


def main():
    temp_root = tk.Tk()
    temp_root.withdraw()

    username = simpledialog.askstring("LAN Messenger", "Enter your username:")
    temp_root.destroy()

    if not username or username.strip() == "":
        print("Username required. Exiting.")
        sys.exit(0)

    username = username.strip()

    tcp_port = random.randint(TCP_PORT_MIN, TCP_PORT_MAX)

    # ── Initialise the database ───────────────────────────────────────────────
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "chat_history.db")
    chat_db = ChatDatabase(db_path)                    # ← NEW

    # ── Create GUI, now with DB ───────────────────────────────────────────────
    gui = MessengerGUI(username, tcp_port, None, chat_db=chat_db)   # ← FIXED

    # ── Enhanced callback to handle format info ─────────────────────────────────
    def on_message_received(ip, text, sender_name, msg_format=None, msg_id=None, msg_color=None):
        """Enhanced message handler that passes format/color info.

        Typing notifications are handled silently so they don't spam the
        console; the GUI will still display the indicator.
        """
        if text != '__typing__':
            print(f"[GUI CALLBACK] Received from {sender_name}: text={text[:50] if len(text) > 50 else text}, format={msg_format}, color={msg_color}")

        gui.display_message(
            sender_name or "Unknown",
            text,
            is_me=(sender_name == username),
            msg_id=msg_id,
            msg_format=msg_format,
            msg_color=msg_color
        )

    # Connection manager
    connection = ConnectionManager(
        tcp_port,
        on_message_received=on_message_received,
        on_file_offer=gui.handle_file_offer,
        on_file_progress=gui.update_receive_progress,
        my_username=username,
        chat_db=chat_db,
    )

    gui.send_message_callback = connection.send_message

    discovery = Discovery(username, tcp_port, gui.update_peers)
    discovery.start()

    print(f"✅ LAN Messenger started as '{username}'")
    print(f"   Listening on UDP port {UDP_PORT}")
    print(f"   TCP port for incoming connections: {tcp_port}")  
    print(f"   My IP: {socket.gethostbyname(socket.gethostname())}")
    print(f"   DB: {db_path}")

    def on_closing():
        discovery.stop()
        connection.stop()
        gui.root.destroy()

    gui.root.protocol("WM_DELETE_WINDOW", on_closing)
    gui.run()

    print("Shutting down...")


if __name__ == "__main__":
    main()