import os
import sys
import threading


class Console:
    """Serialize output and redraw the active input line on Windows."""

    def __init__(self):
        self.lock = threading.RLock()
        self.reading = False
        self.buffer = []

    def write(self, text):
        with self.lock:
            if self.reading:
                sys.stdout.write("\r\033[K")
                sys.stdout.write(text + "\n> " + "".join(self.buffer))
            else:
                sys.stdout.write(text + "\n")
            sys.stdout.flush()

    def read_line(self):
        if os.name != "nt":
            with self.lock:
                self.reading = True
            try:
                return input("> ")
            finally:
                with self.lock:
                    self.reading = False

        import msvcrt

        with self.lock:
            self.buffer = []
            self.reading = True
            sys.stdout.write("> ")
            sys.stdout.flush()
        while True:
            key = msvcrt.getwch()
            with self.lock:
                if key in ("\r", "\n"):
                    line = "".join(self.buffer)
                    self.reading = False
                    self.buffer = []
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return line
                if key == "\003":
                    self.reading = False
                    self.buffer = []
                    raise KeyboardInterrupt
                if key == "\b":
                    if self.buffer:
                        self.buffer.pop()
                        sys.stdout.write("\b \b")
                        sys.stdout.flush()
                    continue
                if key in ("\x00", "\xe0"):
                    msvcrt.getwch()
                    continue
                if key.isprintable():
                    self.buffer.append(key)
                    sys.stdout.write(key)
                    sys.stdout.flush()


console = Console()


def print_event(message):
    console.write(message)


def print_progress(action, name, transferred, total):
    percent = 100 if total == 0 else int(transferred * 100 / total)
    print_event(f"{action} {name}: {percent}%")
