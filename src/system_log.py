from datetime import datetime
from zoneinfo import ZoneInfo

TZ_VN = ZoneInfo("Asia/Ho_Chi_Minh")

class LogSystem:
    log_file_path = "bot.log"
    msg_types = {
        'e': 'Error',
        'w': 'Warning',
        'n': 'Notification',
        'm': 'Message'
    }
    instance = None

    def __new__(cls):
        if cls.instance is None:
            cls.instance = super().__new__(cls)
        return cls.instance
    
    def clear(self):
        open(LogSystem.log_file_path, 'w', encoding="utf-8").close()

    def write(self, type:str, content:str):
        with open(LogSystem.log_file_path, "a", encoding="utf-8") as log:
            msgtype = "Unknown message type"
            time = str(datetime.now(TZ_VN))
            if type in LogSystem.msg_types:
                msgtype = LogSystem.msg_types[type]
            log.write(f"{time} - {msgtype}: {content}\n")