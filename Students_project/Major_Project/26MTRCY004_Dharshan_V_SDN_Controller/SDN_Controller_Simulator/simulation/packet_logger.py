from datetime import datetime

class PacketTraceLogger:
    def __init__(self):
        self.events = []
    def log(self, message):
        line = f"[{datetime.now().strftime('%H:%M:%S')}] {message}"
        self.events.append(line)
        print(line)
