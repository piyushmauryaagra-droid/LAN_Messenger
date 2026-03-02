# discovery.py
import socket
import threading
import json
import time

class Discovery:
    def __init__(self, username, tcp_port, on_peer_update):
        self.username = username
        self.tcp_port = tcp_port
        self.on_peer_update = on_peer_update
        self.peers = {}
        self.running = False

        # Fixed UDP port for both broadcast and listen (everyone uses 5000)
        self.udp_port = 5000

        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)  # allow multiple listeners on same port
        self.sock.bind(('', self.udp_port))  # listen on 5000

        print(f"[Discovery] Listening & broadcasting on UDP port {self.udp_port} for {username}")

    def start(self):
        self.running = True
        threading.Thread(target=self._listen, daemon=True).start()
        threading.Thread(target=self._broadcast, daemon=True).start()

    def _broadcast(self):
        while self.running:
            msg = json.dumps({
                'username': self.username,
                'tcp_port': self.tcp_port
            }).encode('utf-8')
            self.sock.sendto(msg, ('<broadcast>', 5000))
            time.sleep(5)

    def _listen(self):
        while self.running:
            data, addr = self.sock.recvfrom(1024)
            try:
                msg = json.loads(data.decode('utf-8'))
                ip = addr[0]
                port = msg['tcp_port']
                username = msg['username']
                self.peers[(ip, port)] = {'username': username, 'last_seen': time.time()}
                self.on_peer_update(self.peers)
                print(f"[Discovered] {username} at {ip}:{port}")
            except Exception as e:
                print(f"[Discovery error] {e}")

    def stop(self):
        self.running = False