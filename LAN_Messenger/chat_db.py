"""SQLite database for storing chat history."""
import sqlite3
import os
import json
from datetime import datetime


class ChatDatabase:
    """Handle local storage of messages with SQLite."""

    def __init__(self, db_path="chat_history.db"):
        self.db_path = db_path
        self.init_db()

    def init_db(self):
        """Initialize database schema if it doesn't exist."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp TEXT NOT NULL,
                    peer_ip TEXT NOT NULL,
                    peer_port INTEGER NOT NULL,
                    sender TEXT NOT NULL,
                    content TEXT NOT NULL,
                    msg_id TEXT UNIQUE,
                    is_received INTEGER DEFAULT 1,
                    read_at TEXT,
                    msg_format TEXT,
                    color TEXT
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_peer 
                ON messages(peer_ip, peer_port, timestamp)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_content 
                ON messages(content)
            """)
            conn.commit()
            # if upgrading from an older schema, add any missing columns
            cur = conn.execute("PRAGMA table_info(messages)")
            existing = [row[1] for row in cur.fetchall()]
            if 'msg_format' not in existing:
                conn.execute("ALTER TABLE messages ADD COLUMN msg_format TEXT")
            if 'color' not in existing:
                conn.execute("ALTER TABLE messages ADD COLUMN color TEXT")
            conn.commit()
            print("[DB] Database initialized")

    def store_message(self, peer_ip, peer_port, sender, content, msg_id=None, is_received=True,
                      timestamp=None, msg_format=None, color=None):
        """Store a message in the database.

        Additional data for formatting/color are stored as JSON strings so the
        history can be rendered with the original appearance.
        """
        if timestamp is None:
            timestamp = datetime.now().isoformat()
        
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    INSERT INTO messages 
                    (timestamp, peer_ip, peer_port, sender, content, msg_id,
                     is_received, msg_format, color)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    timestamp, peer_ip, peer_port, sender, content, msg_id,
                    1 if is_received else 0,
                    json.dumps(msg_format) if msg_format else None,
                    color
                ))
                conn.commit()
                print(f"[DB] Stored message from {sender} to {peer_ip}:{peer_port}")
        except sqlite3.IntegrityError as e:
            print(f"[DB] Message already exists (duplicate id): {e}")
        except Exception as e:
            print(f"[DB] Error storing message: {e}")

    def get_history(self, peer_ip, peer_port, limit=100):
        """Get chat history for a peer, ordered by timestamp ascending."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                rows = conn.execute("""
                    SELECT * FROM messages
                    WHERE peer_ip = ? AND peer_port = ?
                    ORDER BY timestamp ASC
                    LIMIT ?
                """, (peer_ip, peer_port, limit)).fetchall()
                results = []
                for row in rows:
                    d = dict(row)
                    # parse formatting JSON back into a dict
                    fmt = d.get('msg_format')
                    if fmt:
                        try:
                            d['msg_format'] = json.loads(fmt)
                        except Exception:
                            d['msg_format'] = None
                    else:
                        d['msg_format'] = None
                    results.append(d)
                return results
        except Exception as e:
            print(f"[DB] Error retrieving history: {e}")
            return []

    def search_messages(self, keyword, peer_ip=None, peer_port=None):
        """Search messages by keyword, optionally filtered by peer."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.row_factory = sqlite3.Row
                if peer_ip and peer_port:
                    rows = conn.execute("""
                        SELECT * FROM messages
                        WHERE content LIKE ? AND peer_ip = ? AND peer_port = ?
                        ORDER BY timestamp DESC
                    """, (f"%{keyword}%", peer_ip, peer_port)).fetchall()
                else:
                    rows = conn.execute("""
                        SELECT * FROM messages
                        WHERE content LIKE ?
                        ORDER BY timestamp DESC
                    """, (f"%{keyword}%",)).fetchall()
                results = []
                for row in rows:
                    d = dict(row)
                    fmt = d.get('msg_format')
                    if fmt:
                        try:
                            d['msg_format'] = json.loads(fmt)
                        except Exception:
                            d['msg_format'] = None
                    else:
                        d['msg_format'] = None
                    results.append(d)
                return results
        except Exception as e:
            print(f"[DB] Error searching messages: {e}")
            return []

    def mark_as_read(self, msg_id):
        """Mark a message as read."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute("""
                    UPDATE messages SET read_at = ? WHERE msg_id = ?
                """, (datetime.now().isoformat(), msg_id))
                conn.commit()
        except Exception as e:
            print(f"[DB] Error marking as read: {e}")

    def clear_history(self, peer_ip=None, peer_port=None):
        """Clear chat history for a peer or all history."""
        try:
            with sqlite3.connect(self.db_path) as conn:
                if peer_ip and peer_port:
                    conn.execute("""
                        DELETE FROM messages
                        WHERE peer_ip = ? AND peer_port = ?
                    """, (peer_ip, peer_port))
                else:
                    conn.execute("DELETE FROM messages")
                conn.commit()
                print("[DB] History cleared")
        except Exception as e:
            print(f"[DB] Error clearing history: {e}")