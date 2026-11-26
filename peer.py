import shlex
import socket
import threading
import time
from pathlib import Path, PureWindowsPath

from config import (
    BROADCAST_INTERVAL,
    CHUNK_SIZE,
    DOWNLOAD_DIR,
    ENCODING,
    PEER_TIMEOUT,
    TCP_PORT,
    UDP_PORT,
)
from file_transfer import recv_exact, recv_file_to_path, recv_until
from ui import console, print_event, print_progress


class PeerNode:
    def __init__(self, name, tcp_port=TCP_PORT, udp_port=UDP_PORT,ip=None, broadcast_ip="255.255.255.255"):
        if not name or "|" in name or "\n" in name:
            raise ValueError("Name must be non-empty and cannot contain '|'.")
        self.name = name
        self.tcp_port = tcp_port
        self.udp_port = udp_port
        self.broadcast_ip = broadcast_ip
        self.ip =ip or self._find_local_ip()
        self.status = "online"
        self.peers = {}
        self.chats = {}
        self.chat_incoming = {}
        self.unread = {}
        self.unread_messages = {}
        self.lock = threading.RLock()
        self.stopping = threading.Event()
        self.udp_socket = None
        self.tcp_socket = None

    @staticmethod
    def _find_local_ip():
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            probe.connect(("8.8.8.8", 80))
            return probe.getsockname()[0]
        except OSError:
            return socket.gethostbyname(socket.gethostname())
        finally:
            probe.close()

    def start(self):
        self.tcp_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.tcp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.tcp_socket.bind(("", self.tcp_port))
        self.tcp_socket.listen()
        self.tcp_socket.settimeout(1)

        self.udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.udp_socket.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        self.udp_socket.bind(("", self.udp_port))
        self.udp_socket.settimeout(1)

        self._start_thread(self._accept_loop, "tcp-accept")
        self._start_thread(self._udp_listener, "udp-listener")
        self._start_thread(self._presence_loop, "udp-presence")
        print_event(
            f"{self.name} listening on {self.ip}:{self.tcp_port}; "
            f"UDP discovery port {self.udp_port}. Type /help."
        )
        self._command_loop()

    def _start_thread(self, target, name, *args):
        thread = threading.Thread(target=target, args=args, name=name, daemon=True)
        thread.start()
        return thread

    def _broadcast(self, message=None):
        if self.udp_socket is None:
            return
        if message is None:
            message = f"HELLO|{self.name}|{self.tcp_port}|{self.status}|"
        self.udp_socket.sendto(message.encode(ENCODING), (self.broadcast_ip, self.udp_port))

    def _presence_loop(self):
        next_broadcast = 0
        while not self.stopping.is_set():
            now = time.monotonic()
            if now >= next_broadcast:
                try:
                    self._broadcast()
                except OSError as exc:
                    if not self.stopping.is_set():
                        print_event(f"UDP broadcast failed: {exc}")
                next_broadcast = now + BROADCAST_INTERVAL
            self._expire_peers(now)
            self.stopping.wait(0.5)

    def _udp_listener(self):
        while not self.stopping.is_set():
            try:
                packet, address = self.udp_socket.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                if not self.stopping.is_set():
                    print_event("UDP listener stopped unexpectedly.")
                return
            try:
                fields = packet.decode(ENCODING).split("|")
                kind = fields[0]
                if kind == "HELLO" and len(fields) >= 4:
                    name, port, status = fields[1], int(fields[2]), fields[3]
                    if status not in ("online", "away") or not name:
                        continue
                    if name == self.name and port == self.tcp_port and address[0] == self.ip:
                        continue
                    self._update_peer(name, address[0], port, status)
                elif kind == "BYE" and len(fields) >= 3:
                    name, port = fields[1], int(fields[2])
                    self._remove_peer((name, address[0], port), "went offline")
            except (UnicodeDecodeError, ValueError):
                print_event(f"Ignored malformed UDP packet from {address[0]}.")

    def _update_peer(self, name, ip, port, status):
        key = (name, ip, port)
        now = time.monotonic()
        with self.lock:
            previous = self.peers.get(key)
            self.peers[key] = {"name": name, "ip": ip, "port": port,
                               "status": status, "last_seen": now}
        if previous is None:
            print_event(f"{name} is online at {ip}:{port} ({status})")
        elif previous["status"] != status:
            print_event(f"{name} is now {status}")

    def _expire_peers(self, now):
        expired = []
        with self.lock:
            for key, peer in list(self.peers.items()):
                if now - peer["last_seen"] > PEER_TIMEOUT:
                    expired.append(key)
                    del self.peers[key]
        for key in expired:
            self._remove_chat(key[0], announce=False, close=True)
            print_event(f"{key[0]} is offline")

    def _remove_peer(self, key, reason):
        with self.lock:
            existed = self.peers.pop(key, None) is not None
        if existed:
            self._remove_chat(key[0], announce=False, close=True)
            print_event(f"{key[0]} {reason}")

    def _accept_loop(self):
        while not self.stopping.is_set():
            try:
                conn, address = self.tcp_socket.accept()
            except socket.timeout:
                continue
            except OSError:
                if not self.stopping.is_set():
                    print_event("TCP listener stopped unexpectedly.")
                return
            self._start_thread(self._handle_incoming, f"tcp-peer-{address[0]}", conn, address)

    def _read_handshake(self, conn):
        prefix = recv_until(conn)
        if prefix != b"HI":
            raise ValueError("Expected HI handshake.")
        name = recv_until(conn).decode(ENCODING)
        port = int(recv_until(conn))
        purpose = recv_until(conn)
        if not name or "|" in name or not 1 <= port <= 65535:
            raise ValueError("Invalid peer identity.")
        if purpose not in (b"CHAT", b"FILE"):
            raise ValueError("Unknown connection purpose.")
        return name, port, purpose

    def _send_handshake(self, conn, purpose):
        conn.sendall(f"HI|{self.name}|{self.tcp_port}|{purpose}|".encode(ENCODING))

    def _handle_incoming(self, conn, address):
        peer_name = None
        try:
            conn.settimeout(10)
            peer_name, peer_port, purpose = self._read_handshake(conn)
            conn.settimeout(None)
            peer_key = (peer_name, address[0], peer_port)
            if purpose == b"CHAT":
                if not self._register_chat(peer_name, conn, incoming=True, peer_key=peer_key):
                    return
                with self.lock:
                    if getattr(self, "current_chat", None) is None:
                        self.current_chat = peer_name
                        print_event(f"Incoming chat from {peer_name}; chat is ready.")
                    else:
                        print_event(f"Incoming chat from {peer_name}; use /chat {peer_name}.")
                self._receive_chat(conn, peer_key)
            elif purpose == b"FILE":
                first_type = recv_until(conn)
                if first_type != b"FILE":
                    raise ValueError("Expected FILE frame.")
                filename = recv_until(conn).decode(ENCODING)
                size = int(recv_until(conn))
                if size < 0:
                    raise ValueError("Invalid file size.")
                self._receive_file(conn, filename, size)
            else:
                raise ValueError("Unknown connection purpose.")
        except (OSError, UnicodeDecodeError, ValueError, ConnectionError) as exc:
            if not self.stopping.is_set():
                print_event(f"Connection from {peer_name or address[0]} closed: {exc}")
        finally:
            try:
                conn.close()
            except OSError:
                pass

    def _receive_chat(self, conn, peer_key):
        peer_name = peer_key[0]
        try:
            while not self.stopping.is_set():
                frame_type = recv_until(conn)
                if frame_type == b"BYE":
                    break
                if frame_type != b"MSG":
                    raise ValueError("Unexpected frame on chat connection.")
                size = int(recv_until(conn))
                if size < 0:
                    raise ValueError("Invalid message size.")
                message = recv_exact(conn, size).decode(ENCODING)
                self._display_message(peer_name, message)
        except (OSError, UnicodeDecodeError, ValueError, ConnectionError) as exc:
            if not self.stopping.is_set():
                print_event(f"Chat with {peer_name} ended: {exc}")
        finally:
            self._remove_chat(peer_name, conn=conn, announce=True)

    def _register_chat(self, peer_name, conn, incoming, peer_key):
        with self.lock:
            existing = self.chats.get(peer_name)
            if existing is None or existing.fileno() < 0:
                self.chats[peer_name] = conn
                self.chat_incoming[peer_name] = incoming
                return True
            if existing is conn:
                return True
            old_incoming = self.chat_incoming.get(peer_name, False)
            local_key = (self.name.casefold(), self.ip, self.tcp_port)
            remote_key = (peer_key[0].casefold(), peer_key[1], peer_key[2])
            new_is_preferred = remote_key < local_key if incoming else local_key < remote_key
            old_is_preferred = (
                remote_key < local_key if old_incoming else local_key < remote_key
            )
            if new_is_preferred and not old_is_preferred:
                self.chats[peer_name] = conn
                self.chat_incoming[peer_name] = incoming
                existing.close()
                return True
            return False

    def _remove_chat(self, peer_name, conn=None, announce=False, close=False):
        with self.lock:
            current = self.chats.get(peer_name)
            if current is None or (conn is not None and current is not conn):
                return
            del self.chats[peer_name]
            self.chat_incoming.pop(peer_name, None)
        if close:
            current.close()
        if announce:
            print_event(f"Chat with {peer_name} closed")

    def _receive_file(self, conn, filename, size):
        safe_name = Path(PureWindowsPath(filename).name).name
        if not safe_name or safe_name in (".", ".."):
            raise ValueError("Invalid filename.")
        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        destination = DOWNLOAD_DIR / safe_name
        recv_file_to_path(conn, size, destination, safe_name)

    def _display_message(self, peer_name, message):
        with self.lock:
            current_name = getattr(self, "current_chat", None)
            if current_name != peer_name:
                self.unread[peer_name] = self.unread.get(peer_name, 0) + 1
                self.unread_messages.setdefault(peer_name, []).append(message)
                count = self.unread[peer_name]
            else:
                count = None
        if count is None:
            print_event(f"[{peer_name}] {message}")
        else:
            print_event(f"New message from {peer_name} ({count} unread)")

    def _list_peers(self):
        with self.lock:
            peers = sorted(self.peers.values(), key=lambda peer: (peer["name"].casefold(), peer["ip"]))
            unread_by_name = dict(self.unread)
        if not peers:
            print_event("No peers discovered yet.")
            return
        for index, peer in enumerate(peers, 1):
            unread = unread_by_name.get(peer["name"], 0)
            suffix = f", {unread} unread" if unread else ""
            print_event(
                f"{index}. {peer['name']}  {peer['ip']}:{peer['port']}  "
                f"{peer['status']}{suffix}"
            )

    def _select_peer(self, value):
        with self.lock:
            peers = sorted(self.peers.values(), key=lambda peer: (peer["name"].casefold(), peer["ip"]))
        if value.isdigit():
            index = int(value) - 1
            if 0 <= index < len(peers):
                return peers[index]
            return None
        return next((peer for peer in peers if peer["name"].casefold() == value.casefold()), None)

    def _open_chat(self, peer):
        with self.lock:
            existing = self.chats.get(peer["name"])
            if existing is not None and existing.fileno() >= 0:
                self.current_chat = peer["name"]
                unread = self.unread.pop(peer["name"], 0)
                messages = self.unread_messages.pop(peer["name"], [])
                print_event(f"Chat with {peer['name']} is already open.")
                self._show_unread(peer["name"], unread, messages)
                return
        conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        conn.settimeout(5)
        try:
            conn.connect((peer["ip"], peer["port"]))
            self._send_handshake(conn, "CHAT")
            conn.settimeout(None)
        except OSError as exc:
            conn.close()
            print_event(f"Could not connect to {peer['name']}: {exc}")
            return
        with self.lock:
            existing = self.chats.get(peer["name"])
            peer_key = (peer["name"], peer["ip"], peer["port"])
            if not self._register_chat(peer["name"], conn, incoming=False, peer_key=peer_key):
                conn.close()
                self.current_chat = peer["name"]
                return
            self.current_chat = peer["name"]
            unread = self.unread.pop(peer["name"], 0)
            messages = self.unread_messages.pop(peer["name"], [])
        self._start_thread(self._receive_chat, f"tcp-chat-{peer['name']}", conn, peer_key)
        print_event(f"Connected to {peer['name']} at {peer['ip']}:{peer['port']}")
        self._show_unread(peer["name"], unread, messages)

    @staticmethod
    def _show_unread(peer_name, count, messages):
        if count:
            print_event(f"{count} unread message(s) from {peer_name}:")
            for message in messages:
                print_event(f"[{peer_name}] {message}")

    def _send_message(self, text):
        with self.lock:
            peer_name = getattr(self, "current_chat", None)
            conn = self.chats.get(peer_name) if peer_name else None
        if conn is None:
            print_event("Open a chat first with /chat <name|number>.")
            return
        payload = text.encode(ENCODING)
        try:
            conn.sendall(f"MSG|{len(payload)}|".encode("ascii") + payload)
            print_event(f"[You -> {peer_name}] {text}")
        except OSError as exc:
            print_event(f"Could not send message: {exc}")
            self._remove_chat(peer_name, conn=conn, announce=True)

    def _send_file(self, peer, path_text):
        path = Path(path_text).expanduser()
        if not path.is_file():
            print_event(f"File not found: {path}")
            return
        filename = path.name
        if "|" in filename:
            print_event("File names containing '|' are not supported.")
            return
        conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        conn.settimeout(10)
        try:
            size = path.stat().st_size
            conn.connect((peer["ip"], peer["port"]))
            self._send_handshake(conn, "FILE")
            conn.sendall(f"FILE|{filename}|{size}|".encode(ENCODING))
            conn.settimeout(None)
            sent = 0
            with path.open("rb") as source:
                while True:
                    chunk = source.read(CHUNK_SIZE)
                    if not chunk:
                        break
                    conn.sendall(chunk)
                    sent += len(chunk)
                    print_progress("Sending", filename, sent, size)
            if size == 0:
                print_progress("Sending", filename, 0, 0)
            print_event(f"File sent to {peer['name']}: {filename}")
        except OSError as exc:
            print_event(f"File transfer to {peer['name']} failed: {exc}")
        finally:
            conn.close()

    def _command_loop(self):
        self.current_chat = None
        while not self.stopping.is_set():
            try:
                line = console.read_line().strip()
            except (KeyboardInterrupt, EOFError):
                line = "/quit"
            if not line:
                continue
            if line.startswith("/"):
                self._command(line)
            else:
                self._send_message(line)

    def _command(self, line):
        command, _, argument = line.partition(" ")
        argument = argument.strip()
        if command == "/send" and len(argument) >= 2:
            if argument[0] == argument[-1] and argument[0] in ("'", '"'):
                argument = argument[1:-1]
        elif command == "/chat":
            try:
                argument = " ".join(shlex.split(argument))
            except ValueError as exc:
                print_event(f"Invalid command: {exc}")
                return
        if command == "/help":
            print_event(
                "Commands: /list, /chat <name|number>, /leave, /send <file>, "
                "/status <online|away>, /help, /quit"
            )
        elif command == "/list":
            self._list_peers()
        elif command == "/status":
            if argument not in ("online", "away"):
                print_event("Usage: /status <online|away>")
            else:
                self.status = argument
                try:
                    self._broadcast()
                    print_event(f"Status is now {self.status}")
                except OSError as exc:
                    print_event(f"Could not broadcast status: {exc}")
        elif command == "/chat":
            if not argument:
                print_event("Usage: /chat <name|number>")
                return
            peer = self._select_peer(argument)
            if peer is None:
                print_event(f"Peer not found: {argument}")
            else:
                self._open_chat(peer)
        elif command == "/leave":
            with self.lock:
                peer_name = self.current_chat
                conn = self.chats.get(peer_name) if peer_name else None
                self.current_chat = None
            if conn is None:
                print_event("No active chat.")
                return
            try:
                conn.sendall(b"BYE|")
            except OSError:
                pass
            self._remove_chat(peer_name, conn=conn, announce=False)
            conn.close()
            print_event(f"Chat with {peer_name} closed")
        elif command == "/send":
            if not argument:
                print_event("Usage: /send <file>")
                return
            with self.lock:
                peer_name = self.current_chat
                peer = next(
                    (item for item in self.peers.values() if item["name"] == peer_name), None
                )
            if peer is None:
                print_event("Open a chat with an online peer before sending a file.")
                return
            self._start_thread(self._send_file, f"file-send-{peer_name}", peer, argument)
        elif command == "/quit":
            self.stop()
        else:
            print_event(f"Unknown command: {command}. Type /help.")

    def stop(self):
        if self.stopping.is_set():
            return
        self.stopping.set()
        try:
            self._broadcast(f"BYE|{self.name}|{self.tcp_port}|")
        except OSError:
            pass
        with self.lock:
            connections = list(self.chats.values())
            self.chats.clear()
        for conn in connections:
            try:
                conn.sendall(b"BYE|")
            except OSError:
                pass
            conn.close()
        for sock in (self.udp_socket, self.tcp_socket):
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
        print_event("Goodbye.")

