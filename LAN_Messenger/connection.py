import socket
import threading
import json
import base64
import time
from LAN_Messenger.crypto import Crypto

class ConnectionManager:
    def _log(self, *args, **kwargs):
        """Internal debug printer (no-op when debug==False)."""
        if getattr(self, 'debug', False):
            print(*args, **kwargs)
    def __init__(self, tcp_port, on_message_received, on_file_offer=None, on_file_progress=None,
                 my_username='Unknown', chat_db=None, debug=False):
        self.tcp_port = tcp_port
        self.on_message_received = on_message_received
        # whether to emit verbose traces; set False in production
        self.debug = debug
        # callback when a file offer arrives; should return True to accept
        self.on_file_offer = on_file_offer
        # callback for receive progress updates: (ip, filename, received_bytes, total_bytes)
        self.on_file_progress = on_file_progress
        self.my_username = my_username
        self.chat_db = chat_db  # optional database for storing messages
        self.running = True

        # crypto helper (same fixed key on all peers)
        self.crypto = Crypto()

        # lock used when sending to avoid racing opening/closing sockets
        self._send_lock = threading.Lock()
        # keep a socket per destination so we can stream multiple messages over one TCP
        self._out_sockets = {}  # (ip,port) -> socket
        # track the listening port we last used for each peer IP so we can reply
        self._peer_ports = {}  # ip -> port

        self.server_thread = threading.Thread(target=self._start_server, daemon=True)
        self.server_thread.start()

        self._log(f"[TCP] Listening for incoming connections on port {tcp_port}")

    def _start_server(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(('', self.tcp_port))
        server.listen(5)

        while self.running:
            try:
                client, addr = server.accept()
                self._log(f"[Accepted connection from {addr[0]}:{addr[1]}]")
                threading.Thread(target=self._handle_client, args=(client, addr), daemon=True).start()
            except Exception as e:
                if self.running:
                    self._log(f"[TCP server error] {e}")
                break

        server.close()

    def _handle_client(self, client: socket.socket, addr):
        ip = addr[0]
        self._log(f"[Connection from {ip}] started")

        # state for this connection
        current_file = None          # name of file being received
        current_size = 0             # total expected bytes
        received_bytes = 0           # accumulated bytes so far
        ignore_file = None           # filename we have declined

        try:
            while True:
                # first read 4-byte big‑endian length header
                header = client.recv(4)
                if not header:
                    print(f"[Connection closed by {ip} - normal]")
                    break
                if len(header) < 4:
                    # partial header, treat as closed
                    print(f"[Incomplete header from {ip}]")
                    break
                msglen = int.from_bytes(header, 'big')
                self._log(f"[Expecting {msglen} encrypted bytes from {ip}]")

                data = b""
                while len(data) < msglen:
                    chunk = client.recv(msglen - len(data))
                    if not chunk:
                        print(f"[Connection closed mid‑message by {ip}]")
                        break
                    data += chunk
                if len(data) != msglen:
                    break

                # decrypt
                try:
                    plaintext = self.crypto.decrypt(data)
                except Exception as e:
                    self._log(f"[Decryption error] {e}")
                    continue

                try:
                    msg_str = plaintext.decode('utf-8')
                    self._log(f"[Decoded string (first 500 chars)]: {msg_str[:500]}...")
                    msg = json.loads(msg_str)
                    self._log(f"[Parsed JSON keys]: {list(msg.keys())}")
                    self._log(f"[Full parsed msg (first 500 chars)]: {str(msg)[:500]}...")

                    # FORCE TYPE DEBUG
                    raw_type = msg.get('type')
                    self._log(f"[Raw 'type' value]: '{raw_type}' (length: {len(str(raw_type))}, type: {type(raw_type)})")

                    if raw_type is None:
                        self._log("[NO 'type' KEY FOUND] - treating as unknown")
                        if self.on_message_received:
                            self.on_message_received(ip, f"Unknown message (no type): {msg_str[:200]}...", 'System')
                        continue

                    cleaned_type = str(raw_type).strip().lower()
                    self._log(f"[Cleaned type]: '{cleaned_type}'")

                    if cleaned_type == 'text':
                        # store sender's reply port if provided
                        rp = msg.get('reply_port')
                        if rp:
                            self._peer_ports[ip] = rp
                        sender_name = msg.get('from', 'Unknown')
                        text = msg.get('text', '')
                        msg_id = msg.get('id')
                        msg_format = msg.get('format')  # Extract formatting info
                        msg_color = msg.get('color')      # optional color
                        self._log(f"[TEXT message] {text[:100]}...")
                        if self.on_message_received:
                            # Pass format and color info as well
                            self.on_message_received(
                                ip, text, sender_name,
                                msg_format=msg_format,
                                msg_id=msg_id,
                                msg_color=msg_color
                            )
                        # store in database if available
                        if self.chat_db and msg_id:
                            self.chat_db.store_message(
                                ip, self.tcp_port, sender_name, text,
                                msg_id, is_received=True,
                                msg_format=msg_format,
                                color=msg_color
                            )
                        # send back a read receipt if we know how to contact the sender
                        if msg_id:
                            reply_port = self._peer_ports.get(ip)
                            if reply_port:
                                self.send_message(ip, reply_port, self.my_username, {'type': 'read', 'from': self.my_username, 'id': msg_id})

                    elif cleaned_type == 'read':
                        # peer reporting they've seen one of our messages
                        rp = msg.get('reply_port')
                        if rp:
                            self._peer_ports[ip] = rp
                        msg_id = msg.get('id')
                        self._log(f"[READ RECEIPT] {msg_id}")
                        # notify GUI so it can mark message as seen
                        if self.on_message_received:
                            self.on_message_received(ip, f"__seen__:{msg_id}", msg.get('from', 'Unknown'))
                        # do not propagate as unknown text

                    elif cleaned_type == 'typing':
                        sender_name = msg.get('from', 'Unknown')
                        # provide a lightweight typing notification
                        if self.on_message_received:
                            self.on_message_received(ip, '__typing__', sender_name)

                    elif cleaned_type == 'file_start':
                        sender_name = msg.get('from', 'Unknown')
                        filename = msg.get('filename', 'unknown')
                        size = msg.get('size', 0)
                        print(f"[FILE_START] {filename} ({size:,} bytes)")

                        accept = True
                        if self.on_file_offer:
                            accept = self.on_file_offer(ip, filename, size, sender_name)
                        if not accept:
                            ignore_file = filename
                            if self.on_message_received:
                                self.on_message_received(ip, f"File {filename} denied by user", 'System')
                            # still create empty file to consume chunks later (no write) or skip creation
                            current_file = None
                            current_size = 0
                            received_bytes = 0
                            continue

                        # accepted
                        ignore_file = None
                        current_file = filename
                        current_size = size
                        received_bytes = 0

                        # ensure we start with a fresh file on disk
                        try:
                            open(f"received_{filename}", 'wb').close()
                        except Exception as e:
                            print(f"[Error creating file for incoming data] {e}")
                        if self.on_message_received:
                            self.on_message_received(ip, f"File incoming: {filename} ({size // 1024:,} KB)", sender_name)

                    elif cleaned_type == 'file_chunk':
                        filename = msg.get('filename', 'unknown')
                        if ignore_file == filename:
                            print(f"[Skipping chunk for declined file {filename}]")
                            continue
                        data_b64 = msg.get('data', '')
                        print(f"[FILE_CHUNK FOUND] filename: {filename}, base64 length: {len(data_b64)}")

                        try:
                            chunk_data = base64.b64decode(data_b64)
                            print(f"[Chunk decoded] {len(chunk_data):,} bytes")

                            with open(f"received_{filename}", 'ab') as f:
                                f.write(chunk_data)
                            print(f"[Chunk appended to received_{filename}]")

                            # update progress state
                            if current_file == filename and current_size:
                                received_bytes += len(chunk_data)
                                if self.on_file_progress:
                                    self.on_file_progress(ip, filename, received_bytes, current_size)

                        except Exception as e:
                            print(f"[Chunk decode/write error] {e}")

                    elif cleaned_type == 'file_end':
                        filename = msg.get('filename', 'unknown')
                        print(f"[FILE_END] {filename}")
                        if ignore_file == filename:
                            ignore_file = None
                            current_file = None
                            current_size = 0
                            received_bytes = 0
                        else:
                            if self.on_message_received:
                                self.on_message_received(ip, f"File {filename} received and saved (received_{filename})", 'System')
                            current_file = None
                            current_size = 0
                            received_bytes = 0

                    else:
                        print(f"[UNKNOWN TYPE] '{cleaned_type}' (original: '{raw_type}') - full msg: {msg}")
                        if self.on_message_received:
                            self.on_message_received(ip, f"Unknown message type: {cleaned_type} - raw: {msg_str[:200]}...", 'System')

                except UnicodeDecodeError as e:
                    print(f"[Decode error] {e} - raw data length: {len(plaintext)}")
                except json.JSONDecodeError as e:
                    print(f"[JSON error] {e} - raw first 300 chars: {plaintext[:300].decode('utf-8', errors='ignore')}")
                except Exception as e:
                    print(f"[Packet error] {e}")
        except Exception as e:
            print(f"[General error] {e}")
        finally:
            client.close()
            print(f"[Connection closed from {ip}]")

    def send_message(self, target_ip: str, target_port: int, my_username: str, text: str):
        # Single persistent socket per peer helps avoid reopen overhead
        key = (target_ip, target_port)
        with self._send_lock:
            sock = self._out_sockets.get(key)
            if sock is None:
                try:
                    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                    sock.connect((target_ip, target_port))
                    self._out_sockets[key] = sock
                    print(f"[Opened connection to {target_ip}:{target_port}]")
                except Exception as e:
                    print(f"[Send failed to {target_ip}:{target_port}] {e}")
                    return

        # prepare message
        # remember port for this peer so we can send receipts later
        self._peer_ports[target_ip] = target_port
        if isinstance(text, str):
            msg = {'type': 'text', 'from': my_username, 'text': text}
        else:
            # caller may have provided a dict containing format/color
            msg = text
        # include our listening port so receiver can reply back correctly
        if isinstance(msg, dict) and 'reply_port' not in msg:
            msg['reply_port'] = self.tcp_port
        
        # store outgoing message in database if available
        if self.chat_db and isinstance(msg, dict) and msg.get('type') == 'text':
            msg_id = msg.get('id')
            if msg_id:
                self.chat_db.store_message(
                    target_ip, target_port, my_username, msg.get('text', ''),
                    msg_id, is_received=False,
                    msg_format=msg.get('format'),
                    color=msg.get('color')
                )
        
        json_str = json.dumps(msg)
        # encrypt
        try:
            ciphertext = self.crypto.encrypt(json_str.encode('utf-8'))
        except Exception as e:
            self._log(f"[Encryption failure] {e}")
            return
        # prefix with 4‑byte length
        packet = len(ciphertext).to_bytes(4, 'big') + ciphertext
        try:
            sock.sendall(packet)
            self._log(f"[Encrypted sent to {target_ip}:{target_port}] {str(msg)[:100]}... ({len(packet)} bytes)")
        except Exception as e:
            self._log(f"[Send failed to {target_ip}:{target_port}] {e}")
            # on error, drop socket so next call will reopen
            with self._send_lock:
                if key in self._out_sockets:
                    try:
                        self._out_sockets[key].close()
                    except:
                        pass
                    del self._out_sockets[key]
            return

        # if this message marks end of a file transfer, close the socket
        if isinstance(msg, dict) and msg.get('type') == 'file_end':
            with self._send_lock:
                s = self._out_sockets.pop(key, None)
                if s:
                    try:
                        s.close()
                    except:
                        pass
                    print(f"[Closed connection to {target_ip}:{target_port} after file_end]")

    def stop(self):
        self.running = False
        print("[TCP] Listener stopped")