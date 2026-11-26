from config import CHUNK_SIZE, MAX_HEADER
from ui import print_event, print_progress


def recv_until(sock, delimiter=b"|", limit=MAX_HEADER):
    """Read a small protocol field without consuming bytes from the next field."""
    data = bytearray()
    while len(data) < limit:
        byte = sock.recv(1)
        if not byte:
            raise ConnectionError("Peer closed the connection.")
        if byte == delimiter:
            return bytes(data)
        data.extend(byte)
    raise ValueError("Protocol header is too long.")


def recv_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(min(CHUNK_SIZE, size - len(data)))
        if not chunk:
            raise ConnectionError("Connection ended before the full message arrived.")
        data.extend(chunk)
    return bytes(data)


def recv_file_to_path(sock, size, destination, display_name):
    temporary_path = destination.with_name(destination.name + ".part")
    received = 0
    last_percent = -1
    try:
        with temporary_path.open("wb") as output:
            while received < size:
                chunk = sock.recv(min(CHUNK_SIZE, size - received))
                if not chunk:
                    raise ConnectionError("File transfer ended early.")
                output.write(chunk)
                received += len(chunk)
                percent = int(received * 100 / size)
                if percent != last_percent:
                    print_progress("Receiving", display_name, received, size)
                    last_percent = percent
        temporary_path.replace(destination)
        print_event(f"Received {display_name} -> {destination} (100%)")
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise
