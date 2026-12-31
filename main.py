from dotenv import load_dotenv

from src.manager import Manager
# from src.bot_alice_google import Alice
from src.bot_grok_google import Grok
from src.bot_yuki_google import Yuki

if __name__=="__main__":
    load_dotenv()
    manager = Manager()
    # manager.add_bot("Alice", Alice())
    manager.add_bot("Yuki", Yuki())
    manager.add_bot("Grok", Grok())
    manager.run()