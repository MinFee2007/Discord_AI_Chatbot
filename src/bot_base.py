import json
import os
import discord
import asyncio
import requests
import chess
import re
import random
import aiohttp
from datetime import datetime
from zoneinfo import ZoneInfo
from discord.ext import commands
from google import genai
from google.genai import types, chats, errors

from src.system_log import LogSystem
from utility.output_weather import WeatherRequest
from utility.output_chess import ChessGameSetup, ChessResponse
from utility.manager_chess import ChessManager

TZ_VN = ZoneInfo("Asia/Ho_Chi_Minh")

class BaseBot:
    def __init__(self, token_env_var=None, bot_name=None, model_name=None, history_filepath=None, prompt_filepath=None, permission_filepath=None, forbidden_channels_filepath=None, forbidden_users_filepath=None, message_limit=60):
        self.token_env_var = token_env_var
        self.bot_name = bot_name
        self.model_name = model_name
        self.history_filepath = history_filepath
        self.prompt_filepath = prompt_filepath
        self.permission_filepath = permission_filepath
        self.forbidden_channels_filepath = forbidden_channels_filepath
        self.forbidden_users_filepath = forbidden_users_filepath
        self.message_limit = message_limit
        self.chat_history: dict[int, list[dict[str, str]]] = {}
        self.is_sleeping = False
        self.bot_permission_users:list[int] = []
        self.forbidden_channels:list[int] = []
        self.forbidden_users:list[int] = []
        self.active_chess_game:dict[int,dict] = {} # {channel_id:{"manager":ChessManager(), "player_id": int, "bot_color":chess.BLACK|chess.WHITE}}
        self.default_chess_max_depth: int = 20
        self.default_chess_time_limit_ns: int = 10_00_000_000
        self.default_chess_max_qs_depth: int = 10
        self.chess_manager_config = {} # {channel_id:{"max_depth":int,"time_limit_ns":int,"max_qs_depth":int}}

        # Configure intents and initialize the client as an instance attribute
        self.intents = discord.Intents.default()
        self.intents.message_content = True

        # Can use either discord_client or discord_bot (commands.Bot is a subclass of discord.Client, which adds a built-in command framework for prefix commands, argument parsing, and cogs - modular plugins)
        # self.discord_client = discord.Client(intents=self.intents)
        self.discord_bot = commands.Bot(command_prefix="!", intents=self.intents)
        
        # Load previous chat history
        self.pull_history_file()

        # Get user(s) with command permission
        with open(self.permission_filepath,"r",encoding="utf-8") as file:
            for id in file:
                self.bot_permission_users.append(int(id.strip()))

        # Get forbidden channels which the bot are not allowed to operate in
        with open(self.forbidden_channels_filepath,"r",encoding="utf-8") as file:
            for id in file:
                self.forbidden_channels.append(int(id.strip()))

        # Get forbidden user(s)
        with open(self.forbidden_users_filepath,"r",encoding="utf-8") as file:
            for id in file:
                self.forbidden_users.append(int(id.strip()))

    def check_admin_permission(self, author: discord.User | discord.Member):
        if len(self.bot_permission_users) > 0 and (author.id == self.bot_permission_users[0]):
            return True
        return False

    def check_mod_permission(self, author: discord.User | discord.Member):
        if (author.id in self.bot_permission_users) and (author.id not in self.forbidden_users):
            return True
        return False

    def check_normal_permission(self, author: discord.User | discord.Member):
        if author.id in self.forbidden_users:
            return False
        return True

    def check_channel_permission(self, channel: discord.TextChannel | discord.StageChannel | discord.VoiceChannel | discord.Thread | discord.DMChannel | discord.GroupChannel | discord.PartialMessageable):
        if channel is None:
            return False
        if (channel.id in self.forbidden_channels):
            return False
        return True

    async def can_execute_action(
        self,
        message: discord.Message|discord.Interaction,
        role: str = "normal", # "admin" | "mod" | "normal"
        check_sleep: bool = False,
        deny_msg: str = "Access denied",
        sleep_msg: str = "Bot is in sleep mode."
    ) -> bool:
        # discord.Message.author = discord.Interaction.user
        author = message.author if isinstance(message,discord.Message) else message.user
        # Check for forbidden channel/user
        is_forbidden = (not self.check_normal_permission(author)) or (not self.check_channel_permission(message.channel))

        # Check user permission
        if role == "admin":
            has_role = self.check_admin_permission(author)
        elif role == "mod":
            has_role = self.check_mod_permission(author)
        else:
            has_role = True

        if not has_role or is_forbidden:
            # The user doesn't have the role or is forbidden
            if not is_forbidden:
                if isinstance(message,discord.Message):
                    await message.reply(deny_msg)
                else:
                    await message.response.send_message(deny_msg)
            return False

        # Check for sleeping mode
        if check_sleep and self.is_sleeping:
            if self.check_channel_permission(message.channel):
                if isinstance(message,discord.Message):
                    await message.reply(sleep_msg)
                else:
                    await message.response.send_message(sleep_msg)
            return False
        
        return True

    async def run(self):
        if not self.token_env_var:
            LogSystem().write('e', "Bot's token environment variable has not been initialized yet")
            return
        token = os.getenv(self.token_env_var)
        if not token:
            LogSystem().write('e', f"Unable to find environment variable {self.token_env_var}")
            return
        async with self.discord_bot:
            await self.discord_bot.start(token)

    def push_history_file(self):
        if not self.history_filepath:
            LogSystem().write('e',"Bot's history file has not been initialized yet.")
            return
        # Automatically create history file
        dir_name = os.path.dirname(self.history_filepath)
        if dir_name:
            os.makedirs(dir_name, exist_ok=True)
        with open(self.history_filepath, 'w', encoding='utf-8') as file:
            json.dump(self.chat_history,indent=4,ensure_ascii=False,fp=file)
    
    def pull_history_file(self):
        if not self.history_filepath:
            LogSystem().write('e',"Bot's history file has not been initialized yet.")
            return
        if os.path.exists(self.history_filepath):
            try:
                with open(self.history_filepath, 'r', encoding='utf-8') as file:
                    raw_data = json.load(file)
                    self.chat_history = {int(k): v for k, v in raw_data.items()}
            except Exception as e:
                LogSystem().write('e', f"Error loading history file: {e}")
                self.chat_history = {}
        else:
            LogSystem().write('e', "Unable to find history file")
            self.chat_history = {}

    def clear_history_id(self,target_channel_id:int):
        """Clear chat history at specific channel id"""
        # Clean chat history in cache
        if target_channel_id in self.chat_history:
            self.chat_history[target_channel_id] = []
        
        # Update history file
        self.push_history_file()

    def clear_history_all(self):
        """Clear entire chat history"""
        self.chat_history.clear()
        self.push_history_file()

    def abandon_channel(self, target_channel_id: int):
        """Add a channel into forbidden channels"""
        if target_channel_id not in self.forbidden_channels:
            self.forbidden_channels.append(target_channel_id)
            with open(self.forbidden_channels_filepath,"a",encoding="utf-8") as file:
                file.write(f"{target_channel_id}\n")

    def unabandon_channel(self, target_channel_id: int):
        """Remove a channel from forbidden channels"""
        if target_channel_id in self.forbidden_channels:
            self.forbidden_channels.remove(target_channel_id)
            with open(self.forbidden_channels_filepath,"w",encoding="utf-8") as file:
                for id in self.forbidden_channels:
                    file.write(f"{id}\n")

    def ban_user(self, user_id:int):
        """Add a user into forbidden users"""
        if user_id not in self.forbidden_users:
            self.forbidden_users.append(user_id)
            with open(self.forbidden_users_filepath,"a",encoding="utf-8") as file:
                file.write(f"{user_id}\n")

    def unban_user(self, user_id:int):
        """Remove a user from forbidden users"""
        if user_id in self.forbidden_users:
            self.forbidden_users.remove(user_id)
            with open(self.forbidden_users_filepath,"w",encoding="utf-8") as file:
                for id in self.forbidden_users:
                    file.write(f"{id}\n")

    def handle_user_message(self, message: discord.Message) -> str:
        """Handle user message"""
        # Replace the raw bot ping(s) with bot name call
        user_message = message.content.replace(f'<@{self.discord_bot.user.id}>', self.bot_name).replace(f'<@!{self.discord_bot.user.id}>', self.bot_name)
        if not user_message:
            raise Exception(f"Trouble with handling user's message")

        # Replace the raw user ping(s) with name call
        for member in message.mentions:
            if member.id == self.discord_bot.user.id:
                continue
            user_message = user_message.replace(f"<@{member.id}>",f"{member.display_name}").replace(f"<@!{member.id}>",f"{member.display_name}")

        return user_message

    def ensure_chat_session(self, channel_id: int):
        """Create new channel/chat session if it does not exist yet"""
        if channel_id not in self.chat_history:
            self.chat_history[channel_id] = []

    async def get_response(self,prompt:str,channel_id:int=0,response_config:types.GenerateContentConfig|None=None,use_current_chat_session=False):
        """Send a prompt to the model and get response"""
        pass

    def push_chat_history(self,channel_id:int,user_prompt:str,response:str):
        """Add user's and assistant's messages to chat history"""
        # Append user's message to chat history
        self.chat_history[channel_id].append({
            'role': 'user',
            'content': user_prompt
        })

        # Append assistant's message to chat history
        self.chat_history[channel_id].append({
            'role': 'assistant',
            'content': response
        })

        # Limit chat history length
        if len(self.chat_history[channel_id]) > self.message_limit:
            # Keep a specific number of earliest messages
            self.chat_history[channel_id] = self.chat_history[channel_id][-self.message_limit:]

    async def send_reply(self, message: discord.Message, text: str):
        """Send messages with guaranteed fragmentation for long message lengths."""
        max_len = 1950
        for i in range(0, len(text), max_len):
            chunk = text[i:i + max_len]
            if i == 0:
                await message.reply(chunk)
            else:
                await message.channel.send(chunk)

    async def chat(self,message:discord.Message):
        # Get the channel ID
        channel_id = message.channel.id
        # Get the username
        user_id = message.author.id
        # Get the user's nickname
        user_nickname = message.author.display_name
        # Handle user message
        user_message = self.handle_user_message(message=message)

        # Format into prompt
        user_prompt = "At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_nickname} said: " + user_message
        LogSystem().write('m',user_prompt)

        # Create new channel chat history/chat session and add system prompt in it if it has not existed yet
        self.ensure_chat_session(channel_id=channel_id)

        async with message.channel.typing():
            # Send a prompt to the model and get response
            reply = await self.get_response(prompt=user_prompt, channel_id=channel_id, use_current_chat_session=True)
            
            # Format the response
            formatted_reply = "At " + str(datetime.now(TZ_VN)) + f", assistant {self.bot_name} said: " + reply
            LogSystem().write('m', formatted_reply)

            # Update chat history
            self.push_chat_history(channel_id=channel_id, user_prompt=user_prompt, response=reply)

            # Update history file
            self.push_history_file()
            
            # Send reply
            await self.send_reply(message=message,text=reply)

    async def weather_forecast(self,message:discord.Message):
        """Weather forecasting"""
        # Get the channel ID
        channel_id = message.channel.id
        # Get the username
        user_id = message.author.id
        # Get the user's nickname
        user_nickname = message.author.display_name
        # Handle user message
        user_message = self.handle_user_message(message=message)

        # Format into prompt
        user_prompt = "At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_nickname} said: " + user_message
        LogSystem().write('m',user_prompt)

        # Create new channel chat history/chat session and add system prompt in it if it has not existed yet
        self.ensure_chat_session(channel_id=channel_id)

        async with message.channel.typing():
            # Extract destinations and days without polluting chat history
            extraction_prompt = (
                f"{user_prompt}\n\n"
                "Analyze the user's message above and extract the requested real-world destinations "
                "and number of forecast days (0 for current weather only, up to 3 days ahead). "
                "If the user is not actually asking for a weather report or forecast, return empty lists."
            )
            config = types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=WeatherRequest
            )
            weather_request: WeatherRequest = await self.get_response(extraction_prompt, channel_id, config, False)
            reply = None

            # Case where the user did not ask for weather information
            if not weather_request or len(weather_request.destinations) == 0:
                reply = await self.get_response(prompt=user_prompt, channel_id=channel_id, use_current_chat_session=True)

            # Case where the user did ask for weather information
            else:
                # Fetch real weather data from WeatherAPI
                weather_info = await self.get_weather(weather_request=weather_request)

                # Build final prompt with weather context for bot
                if weather_info:
                    weather_json = json.dumps(weather_info, ensure_ascii=False, indent=2)
                    final_prompt = (
                        f"{user_prompt}\n\n"
                        f"[System Weather Data]:\n{weather_json}\n\n"
                        f"System Instruction: Use the real-time weather data above to answer the user naturally in your persona as {self.bot_name}. "
                        "Mention temperatures in Celsius (and optionally Fahrenheit if helpful), weather conditions, and relevant forecast details clearly."
                    )
                else:
                    final_prompt = (
                        f"{user_prompt}\n\n"
                        "System Instruction: The system tried to look up the weather for the requested location(s), "
                        "but could not find valid weather data or the weather service is currently unavailable. "
                        f"Apologize politely in character as {self.bot_name} and ask them to double-check the location name."
                    )
                # Send prompt to model and get response based on system instruction
                reply = await self.get_response(prompt=final_prompt, channel_id=channel_id, use_current_chat_session=True)

            # Log, save history, reply
            formatted_reply = f"At {datetime.now(TZ_VN)}, assistant {self.bot_name} said: {reply}"
            LogSystem().write('m', formatted_reply)

            self.push_chat_history(channel_id=channel_id, user_prompt=user_prompt, response=reply)
            self.push_history_file()

            await self.send_reply(message=message,text=reply)

    def set_chess_manager_config(self, channel_id: int, max_depth: int, time_limit_ns: int, max_qs_depth: int):
        """Configure chess setting"""
        if not (1 <= max_depth <= 20):
            raise Exception("'max_depth' must be between 1 and 20.")
        if not (1_000_000_000 <= time_limit_ns <= 10_000_000_000):  # 1s to 10s
            raise Exception("'time_limit_ns' must be between 1,000,000,000 (1s) and 10,000,000,000 (10s).")
        if not (3 <= max_qs_depth <= 10):
            raise Exception("'max_qs_depth' must be between 3 and 10.")

        self.chess_manager_config[channel_id] = {
            "max_depth": max_depth,
            "time_limit_ns": time_limit_ns,
            "max_qs_depth": max_qs_depth
        }

    def show_chess_manager_config(self, channel_id: int):
        """Show chess engine configuration"""
        if channel_id in self.chess_manager_config:
            reply = (
                "Chess engine configuration:\n"
                f"- max_depth={self.chess_manager_config[channel_id]['max_depth']}\n"
                f"- time_limit_ns={self.chess_manager_config[channel_id]['time_limit_ns']}\n"
                f"- max_qs_depth={self.chess_manager_config[channel_id]['max_qs_depth']}"
            )
        else:
            reply = (
                "Chess engine configuration (have not been configured yet):\n"
                f"- max_depth={self.default_chess_max_depth}\n"
                f"- time_limit_ns={self.default_chess_time_limit_ns}\n"
                f"- max_qs_depth={self.default_chess_max_qs_depth}"
            )
        return reply

    async def check_chess_over(self, interaction: discord.Interaction, bot_turn:bool, move_str:str|None=None, user_comment:str|None=None) -> bool:
        """Check if the chess game is over, and handle it (return True on game over, False on vice versa)"""
        user_id = interaction.user.id
        user_name = interaction.user.name
        user_display_name = interaction.user.display_name
        channel_id = interaction.channel.id

        chess_manager: ChessManager = self.active_chess_game[channel_id]["manager"]
        bot_color: chess.Color = self.active_chess_game[channel_id]["bot_color"]
        outcome: chess.Outcome = chess_manager.get_outcome()
        if not outcome:
            # The game is still in progress
            return False
        # get_last_move
        last_move: chess.Move = chess_manager.get_last_move()
        # Create the board image if it's not bot turn since if it's the bot's turn, it would already have sent the board image from its last move
        board_img = None
        if not bot_turn:
            board_img_bytestream = await asyncio.to_thread(
                chess_manager.render_board_image,
                last_move=last_move,
                player_color=(not bot_color)
            )
            board_img = discord.File(fp=board_img_bytestream, filename="board.png")
        # Create a user move notification if it's the user turn
        user_move_notification = ""
        if move_str:
            comment_part = f"and said: {user_comment}" if user_comment else "without saying anything."
            user_move_notification = f"At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_display_name} made a move ({move_str}) {comment_part}\n"
        # Create a board state notification
        board_state_notification = f"\nSystem Notification:\nHere's the state of the board based on Forsyth-Edwards Notation (FEN) format: {chess_manager.board_to_fen(None)}\n"

        # 3 scenarios of a terminal chess state
        if outcome.winner is None:
            # Draw
            LogSystem().write('n',f"The result of the chess game between {user_name} and {self.bot_name} in channel {channel_id} is a draw")
            instruction = "System Instruction: This game of chess is a draw. Say something to your opponent."
        elif outcome.winner == bot_color:
            # Winner is bot
            LogSystem().write('n',f"The winner of the chess game between {user_name} and {self.bot_name} in channel {channel_id} is {self.bot_name}")
            instruction = "System Instruction: You won the chess game. Say something to your opponent."
        else:
            # Winner is user
            LogSystem().write('n',f"The winner of the chess game between {user_name} and {self.bot_name} in channel {channel_id} is {user_name}")
            instruction = "System Instruction: You lost the chess game. Say something to your opponent."
        
        prompt = user_move_notification + board_state_notification + instruction
        reply = await self.get_response(prompt, channel_id, use_current_chat_session=True)
        if interaction.response.is_done():
            await interaction.followup.send(reply, file=board_img)
        else:
            await interaction.response.send_message(reply, file=board_img)
        del self.active_chess_game[channel_id]
        return True

    async def generate_chess_move(self, channel_id:int, user_id:int, user_nickname:str, first_move:bool, user_move:str, user_comment:str|None) -> ChessResponse:
        """Generate the bot move"""
        # Get chess manager of the channel
        chess_manager: ChessManager = self.active_chess_game[channel_id]["manager"]
        # Bot side
        bot_color = "white" if self.active_chess_game[channel_id]["bot_color"] == chess.WHITE else "black"
        # Handled user comment
        comment_part = f"and said: {user_comment}" if user_comment else "without saying anything."
        # Getting best moves recommended for bot
        best_moves = await asyncio.to_thread(
            chess_manager.get_best_move,
            time_limit_ns=None,
            top_k=3
        )
        # Format into the best moves list
        formatted_best_moves = []
        for move, score in best_moves:
            formatted_best_moves.append(f"(move: {move.uci()}, score: {score})")

        # Build prompt
        if first_move:
            prompt = "At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_nickname} invited you to play a chess game {comment_part}"
        else:
            prompt = "At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_nickname} made a move ({user_move}) {comment_part}"
        prompt += (f"\nSystem Instruction:\nHere's the state of the board based on Forsyth-Edwards Notation (FEN) format: {chess_manager.board_to_fen(None)}\n"
                    f"Make your move as " + bot_color + "\n"
                    f"Recommended best move(s):\n" + "".join(move_str + "\n" for move_str in formatted_best_moves))
        # Config
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ChessResponse
        )
        return await self.get_response(prompt, channel_id, response_config = config, use_current_chat_session = True)

    async def play_bot_turn(self, interaction:discord.Interaction, first_move:bool, user_move:str, user_comment:str|None):
        """Play the bot's turn"""
        user_id = interaction.user.id
        user_name = interaction.user.name
        user_display_name = interaction.user.display_name
        channel_id = interaction.channel.id

        chess_manager:ChessManager = self.active_chess_game[channel_id]["manager"]
        bot_color = self.active_chess_game[channel_id]["bot_color"]
        try:
            # Bot makes the move
            bot_response:ChessResponse = await self.generate_chess_move(channel_id, user_id, user_display_name, first_move, user_move, user_comment)
            bot_comment = bot_response.comment if bot_response.comment else "Your turn"
            bot_move = chess_manager.make_move(bot_response.move)
        except Exception as e:
            # Bot made an illegal move or got an error, rerun the move finding algorithm and get the best move
            LogSystem().write("e",f"Error detected in chess game with {user_name} in {channel_id} when playing {self.bot_name}'s turn: {e}")
            fallback_moves = await asyncio.to_thread(
                chess_manager.get_best_move,
                time_limit_ns=None,
                top_k=1
            )
            bot_move:chess.Move = fallback_moves[0][0]
            bot_comment = f"Error: {e}\nPlease keep playing, this doesn't happen all the time, I guess."
            chess_manager.board.push(bot_move)

        # Create the board image for the player
        board_img_bytestream = await asyncio.to_thread(
            chess_manager.render_board_image,
            last_move=bot_move,
            player_color=(not bot_color)
        )
        board_img = discord.File(fp=board_img_bytestream, filename="board.png")

        # Reply
        if interaction.response.is_done():
            await interaction.followup.send(bot_comment, file=board_img)
        else:
            await interaction.response.send_message(bot_comment, file=board_img)

    async def start_chess(self, interaction:discord.Interaction, cmd_content:str|None = None):
        """Start a chess game with a player"""
        user_id = interaction.user.id
        user_name = interaction.user.name
        user_display_name = interaction.user.display_name
        channel_id = interaction.channel.id
        # Process user message
        if cmd_content is None:
            cmd_content = ""
        user_comment = cmd_content.replace(f'<@{self.discord_bot.user.id}>', self.bot_name).replace(f'<@!{self.discord_bot.user.id}>', self.bot_name)
        
        LogSystem().write('n',f"User with ID {user_id} and nickname {user_name} started a chess game with {self.bot_name} in channel {channel_id}")

        # Build the starting setup of a chess game based on user's message
        prompt = str(f"{user_comment}\n\n"
                    f"Analyze this text and determine the starting setup for the chess game.")
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ChessGameSetup
        )
        game_setup:ChessGameSetup = await self.get_response(prompt, channel_id, config, False)
        # Determine the player and bot color side
        if game_setup.player_color == "white":
            player_color = chess.WHITE
            bot_color = chess.BLACK
        elif game_setup.player_color == "black":
            player_color = chess.BLACK
            bot_color = chess.WHITE
        else:
            bot_color = random.choice([chess.WHITE, chess.BLACK])
            player_color = not bot_color

        # Determine whether the bot should have the first turn
        if game_setup.bot_goes_first is not None:
            bot_is_first = game_setup.bot_goes_first
        else:
            bot_is_first = (bot_color == chess.WHITE)

        # Set up the board
        fen_parts = game_setup.board_setup.split(" ")
        if len(fen_parts) >= 2:
            first_mover_color = bot_color if bot_is_first else player_color
            fen_parts[1] = "w" if first_mover_color == chess.WHITE else "b"
            normalized_fen = " ".join(fen_parts)
        else:
            normalized_fen = game_setup.board_setup

        # Initialize the chess game
        max_depth = self.default_chess_max_depth
        time_limit_ns = self.default_chess_time_limit_ns
        max_qs_depth = self.default_chess_max_qs_depth
        if channel_id in self.chess_manager_config:
            max_depth = self.chess_manager_config[channel_id]["max_depth"]
            time_limit_ns = self.chess_manager_config[channel_id]["time_limit_ns"]
            max_qs_depth = self.chess_manager_config[channel_id]["max_qs_depth"]
        self.active_chess_game[channel_id] = {
            "manager": ChessManager(max_depth, time_limit_ns, max_qs_depth),
            "player_id": user_id,
            "bot_color": bot_color
        }

        # Set up the board
        chess_manager: ChessManager = self.active_chess_game[channel_id]["manager"]
        try:
            chess_manager.fen_to_board(None, normalized_fen)
        except ValueError:
            del self.active_chess_game[channel_id]
            raise Exception(f"User {user_name} was unable to set up initial chess board in channel {channel_id} with FEN format: {game_setup.board_setup}")

        # Start the first turn
        if bot_is_first:
            # Bot gets the first turn, move and show chess board, wait for user's reply
            await self.play_bot_turn(interaction, True, None, user_comment)
            if await self.check_chess_over(interaction, True):
                return
        else:
            # User gets the first turn, show chess board, wait for user's reply
            self.ensure_chat_session(channel_id)
            comment_part = user_comment
            prompt = "At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_display_name} invited you to play a chess game and said: {comment_part}"
            bot_response = await self.get_response(prompt, channel_id, response_config=None, use_current_chat_session=True)
            board_img_bytestream = await asyncio.to_thread(
                chess_manager.render_board_image,
                last_move=None,
                player_color=(not bot_color)
            )
            board_img = discord.File(fp=board_img_bytestream, filename="board.png")
            if interaction.response.is_done():
                await interaction.followup.send(bot_response, file=board_img)
            else:
                await interaction.response.send_message(bot_response, file=board_img)

    async def play_chess_turn(self, interaction:discord.Interaction, move_str:str, user_comment:str):
        """Handle user's chess turn, then automatically play the bot's turn right after with checking if the game is over"""
        channel_id = interaction.channel.id
        # Extract move and comment from the message
        user_comment = user_comment.replace(f'<@{self.discord_bot.user.id}>', self.bot_name).replace(f'<@!{self.discord_bot.user.id}>', self.bot_name)
        chess_manager:ChessManager = self.active_chess_game[channel_id]["manager"]

        # Validate move
        if not move_str:
            raise Exception("Invalid move")
        try:
            # Make the move
            chess_manager.make_move(move_str)
        except ValueError:
            raise Exception("Invalid move")

        # Check if the game is over
        if await self.check_chess_over(interaction, False, move_str, user_comment):
            return

        # Bot's turn
        await self.play_bot_turn(interaction, False, move_str, user_comment)
        if await self.check_chess_over(interaction, True):
            return

    async def chess_surrender(self, interaction:discord.Interaction, msg:str|None=None):
        """Handle user's surrender in chess"""
        channel_id = interaction.channel.id
        user_display_name = interaction.user.display_name
        comment_part = f"and said: {msg}" if msg else "without saying anything."

        del self.active_chess_game[channel_id]
        reply = await self.get_response(f"System Notification: Your opponent {user_display_name} surrendered the chess game {comment_part}\nSay something to them.", channel_id, use_current_chat_session=True)
        if interaction.response.is_done():
            await interaction.followup.send(reply)
        else:
            await interaction.response.send_message(reply)

    async def show_board(self, interaction:discord.Interaction):
        """Reveal the board without making a move"""
        channel_id = interaction.channel.id
        chess_manager: ChessManager = self.active_chess_game[channel_id]["manager"]
        bot_color = self.active_chess_game[channel_id]["bot_color"]
        bot_move: chess.Move = chess_manager.get_last_move()
        board_img_bytestream = await asyncio.to_thread(
            chess_manager.render_board_image,
            last_move=bot_move,
            player_color=(not bot_color)
        )
        board_img = discord.File(fp=board_img_bytestream, filename="board.png")
        if interaction.response.is_done():
            await interaction.followup.send(file=board_img)
        else:
            await interaction.response.send_message(file=board_img)

    async def end_chess_game(self, interaction:discord.Interaction, target_channel_id:int):
        """Force the chess game to end in a channel"""
        # End chess game
        if target_channel_id not in self.active_chess_game:
            raise Exception(f"Unable to find chess game occurring at channel {target_channel_id}")

        player_id = self.active_chess_game[target_channel_id]["player_id"]
        user_id = interaction.user.id
        user_name = interaction.user.name
        user_display_name = interaction.user.display_name
        channel_id = interaction.channel.id
        del self.active_chess_game[target_channel_id]
        prompt = (
            "At " + str(datetime.now(TZ_VN)) + f", user with ID {user_id} and nickname {user_display_name} ended the chess game from channel {channel_id}\n"
            f"System Instruction:\nIf the person who ended the chess game is your chess opponent. Say something to them (make sure to call out for them, their user_id is {player_id}, call their nickname out loud by saying '<@{player_id}>').\n"
            f"If the person who ended the chess game is someone else, notify your opponent (make sure to call out for them) and tell them who ended the chess game (make sure to mention both ID and nickname) before saying bye."
        )
        response = await self.get_response(prompt, target_channel_id, use_current_chat_session=True)
        if target_channel_id == channel_id:
            # Reply with bot's response if the command is in the same channel where the chess game is occurring
            if interaction.response.is_done():
                await interaction.followup.send(response)
            else:
                await interaction.response.send_message(response)
        else:
            # Reply with normal notification in current channel and with bot's response in the channel where the chess game is occurring if the command is in different channel
            if interaction.response.is_done():
                await interaction.followup.send(f"Successfully ended chess game at {target_channel_id}")
            else:
                await interaction.response.send_message(f"Successfully ended chess game at {target_channel_id}")
            chess_channel = self.discord_bot.get_channel(target_channel_id)
            if chess_channel:
                await chess_channel.send(response)
            else:
                raise Exception(f"Unable to send end chess game notification to channel {target_channel_id}")
        LogSystem().write("n",f"User {user_name} ended the chess game between {player_id} and {self.bot_name} in channel {target_channel_id}")
            

    def parse_search_x_message(self, raw_content: str, bot_id: int) -> list[str] | None:
        """
        Seperate 3 search prompts following syntax:
        <@bot>, search X:
        <search_prompt1>
        <search_prompt2>
        <search_prompt3>
        Return None if syntax is wrong or no search prompt
        """
        cleaned = (
            raw_content
            .replace(f"<@{bot_id}>", "")
            .replace(f"<@!{bot_id}>", "")
            .lstrip(", \t")
            .strip()
        )
        lines = cleaned.splitlines()
        if not lines:
            return None

        LogSystem().write("n", f"cleaned={cleaned!r} | lines={lines!r}")

        first_line = lines[0].strip()
        if not re.match(r"^search\s+X\s*:$", first_line, flags=re.IGNORECASE):
            LogSystem().write("e", "Error parsing 1")
            return None

        prompts = [line.strip() for line in lines[1:] if line.strip()]
        if not prompts:
            LogSystem().write("e", "Error parsing 2")
            return None

        return prompts[:3]

    async def call_x_crawler_actor(self, search_prompts: list[str], poll_interval: float=5.0, max_wait_seconds: float=600.0, on_progress=None) -> list[dict]:
        """Start Apify Actor run asynchronously, poll until finished, and fetch dataset items"""
        apify_token = os.getenv("APIFY_TOKEN")
        apify_actor_id = os.getenv("APIFY_ACTOR_ID")
        if not apify_token or not apify_actor_id:
            raise RuntimeError("Missing APIFY_TOKEN or APIFY_ACTOR_ID in environment variables")

        # Define Apify API POST request to start the Actor's crawling process
        start_url = f"https://api.apify.com/v2/acts/{apify_actor_id}/runs"
        params = {"token": apify_token}
        payload = {"search_prompts": search_prompts[:3]}

        # Set up aiohttp client
        req_timeout = aiohttp.ClientTimeout(total=30)
        loop = asyncio.get_running_loop()
        start_time = loop.time()
        deadline = start_time + max_wait_seconds

        # Start the process of interacting with Apify Actor
        async with aiohttp.ClientSession(timeout=req_timeout) as session:
            # Call to start Actor via HTTP POST request
            async with session.post(start_url, params=params, json=payload) as resp:
                if resp.status not in (200, 201):
                    err_text = await resp.text()
                    raise RuntimeError(f"Failed to start Apify Actor ({resp.status}): {err_text}")
                start_json: dict = await resp.json()

            # Get the current run ID and dataset ID to check for run status
            run_data = start_json.get("data") or {}
            run_id = run_data.get("id")
            dataset_id = run_data.get("defaultDatasetId")
            if not run_id or not dataset_id:
                raise RuntimeError(f"Invalid Apify run response: {start_json}")

            # on_progress shall be a function object that would be used for notifying about the crawling process in Discord
            # Initial call to notify the start of the crawling process
            if callable(on_progress):
                await on_progress("RUNNING", 0, run_id)

            # Update Apify Actor status while running
            status_url = f"https://api.apify.com/v2/actor-runs/{run_id}"
            while True:
                if loop.time() >= deadline:
                    raise TimeoutError(f"Apify Actor run {run_id} exceeded max wait time ({max_wait_seconds}s)")

                await asyncio.sleep(poll_interval)
                # Get status via HTTP GET request
                async with session.get(status_url, params=params) as resp:
                    if resp.status != 200:
                        err_text = await resp.text()
                        raise RuntimeError(f"Failed to poll Apify run {run_id} ({resp.status}): {err_text}")
                    status_json: dict = await resp.json()
                # Get run status
                run_info = status_json.get("data") or {}
                status = run_info.get("status")
                # Get elapsed time since the start of the process
                elapsed = int(loop.time() - start_time)

                if status == "SUCCEEDED":
                    if callable(on_progress):
                        await on_progress("SUCCEEDED", elapsed, run_id)
                    break
                if status in ("FAILED", "ABORTED", "TIMED-OUT", "TIMING-OUT"):
                    raise RuntimeError(f"Apify Actor run {run_id} ended with status: {status}")

                if callable(on_progress):
                    await on_progress(status or "RUNNING", elapsed, run_id)

            # Get and return crawl result
            dataset_url = f"https://api.apify.com/v2/datasets/{dataset_id}/items"
            # Get crawl result through HTTP GET request
            async with session.get(dataset_url, params={"token": apify_token}) as resp:
                if resp.status != 200:
                    err_text = await resp.text()
                    raise RuntimeError(f"Failed to fetch Apify dataset {dataset_id} ({resp.status}): {err_text}")
                items = await resp.json()
                return items if isinstance(items, list) else []

    def _flatten_x_dataset_items(self, items: list[dict], requested_prompts: list[str]) -> dict[str, list[dict]]:
        """Format output from Actor.push_data(crawl_data) to {prompt: [posts]}"""
        grouped: dict[str, list[dict]] = {p: [] for p in requested_prompts}
        for item in items:
            if not isinstance(item, dict):
                continue
            for prompt_key, posts in item.items():
                if not isinstance(posts, list):
                    continue
                if prompt_key not in grouped:
                    grouped[prompt_key] = []
                grouped[prompt_key].extend(p for p in posts if isinstance(p, dict))
        return grouped

    def format_x_search_results(self, grouped_posts:dict[str, list[dict]]) -> dict[str:list[discord.Embed]]:
        """Format the result {prompt: [posts]} into Discord embeds"""
        formatted_result: dict[str:list[discord.Embed]] = {}
        search_count = 1
        for search_prompt, posts in grouped_posts.items():
            post_count = 1
            embeds:list[discord.Embed] = []
            for post in posts:
                embed = discord.Embed(color=discord.Color.dark_red(), title=f"Post no. {post_count}:")
                embed.add_field(name="Post time", value=f"{post.get("post_time", "N/A")} (post in {post.get("time_of_posting","N/A")})", inline=False)
                embed.add_field(name="Content", value=f"{post.get("text","N/A")}", inline=False)
                embed.add_field(name="Author", value=f"[**{post.get("author_name","N/A")}**]({post.get("author_link","N/A")})")
                embed.add_field(name="Link", value=f"[**Click here**]({post.get("link","N/A")})")
                embeds.append(embed)
                post_count += 1
            formatted_result[search_prompt] = embeds
            search_count += 1
        return formatted_result
    
    # def format_x_search_results(self, grouped_posts: dict[str, list[dict]]) -> str:
    #     """Format the result {prompt: [posts]} into Discord text"""
    #     search_count = 1
    #     reply = ""
    #     for search_prompt, posts in grouped_posts.items():
    #         reply += f"# SEARCH PROMPT NO.{search_count}: {search_prompt}\n"
    #         post_count = 1
    #         for post in posts:
    #             reply += f"## Post no.{post_count}:\n"
    #             reply += f"-> Post time: {post["post_time"]} ({post["time_of_posting"]})\n"
    #             reply += f"-> Post text: {post["text"]}\n"
    #             reply += f"-> Post author: [**{post["author_name"]}**]({post["author_link"]})\n"
    #             reply += f"-> Post link: [**Click here**]({post["link"]})\n"
    #             post_count += 1
    #         reply += "\n"
    #         search_count += 1
    #     return reply

    async def search_x(self, message: discord.Message):
        """Search for posts on X via Apify Actor and reply on Discord"""
        LogSystem().write("n", f"raw={message.content!r}")
        search_prompts = self.parse_search_x_message(message.content, self.discord_bot.user.id)
        if not search_prompts:
            await message.reply(
                "The command syntax is wrong, here's the command syntax:\n"
                f"`@{self.bot_name}, search X:`\n"
                "`<search_prompt1>`\n"
                "`<search_prompt2>` *(Maximum 3 search prompts)*"
            )
            return

        # Initial status
        status_msg = await message.reply(
            f"Searching X for {len(search_prompts)} prompt(s)... starting Apify Actor."
        )

        # Elapsed time since the last status update notification
        last_edit_elapsed = -30

        # This is the on_progress function object which would be called in self.call_x_crawler_actor()
        async def update_status(state: str, elapsed: int, run_id: str):
            # Calling this variable from out of scope
            nonlocal last_edit_elapsed
            # Update every ~15s (or when the crawling process is done) to avoid rate limit
            if state != "SUCCEEDED" and (elapsed - last_edit_elapsed) < 30:
                # Not time to notify yet so return
                return
            last_edit_elapsed = elapsed
            try:
                if state == "SUCCEEDED":
                    await status_msg.edit(content=f"X search finished in {elapsed}s. Formatting results...")
                else:
                    await status_msg.edit(
                        content=f"Searching X ({state})... elapsed: {elapsed}s (Run `{run_id}`)"
                    )
            except Exception:
                pass

        # Overall crawling process
        async with message.channel.typing():
            # Call for Actor
            raw_items = await self.call_x_crawler_actor(search_prompts, on_progress=update_status)
            grouped_posts = self._flatten_x_dataset_items(raw_items, search_prompts)
            reply = self.format_x_search_results(grouped_posts)
        # Delete the status message after the process is done
        try:
            await status_msg.delete()
        except Exception:
            pass
        # Send the result
        await self.send_reply(message=message, text=reply)

    def __del__(self):
        try:
            if self.bot_name:
                LogSystem().write('n',f"Bot {self.bot_name} has stopped working")
        except Exception:
            pass

class OllamaBot(BaseBot):
    def __init__(self, token_env_var=None, bot_name=None, model_name=None, history_file=None, prompt_file=None):
        super().__init__(
            token_env_var,
            bot_name, model_name,
            history_file,
            prompt_file
        )

class GoogleBot(BaseBot):
    def __init__(self, token_env_var=None, bot_name=None, model_name=None, history_filepath=None, prompt_filepath=None, permission_filepath=None, forbidden_channels_filepath=None, forbidden_users_filepath=None, message_limit=60):
        super().__init__(
            token_env_var,
            bot_name,
            model_name,
            history_filepath,
            prompt_filepath,
            permission_filepath,
            forbidden_channels_filepath,
            forbidden_users_filepath,
            message_limit
        )
        self.genai_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        self.config = None
        with open(self.prompt_filepath,'r', encoding="utf-8") as file:
            sysprompt = file.read()
            self.config = types.GenerateContentConfig(
                system_instruction=sysprompt,
                safety_settings=[
                    types.SafetySetting(
                        category='HARM_CATEGORY_HATE_SPEECH',
                        threshold='BLOCK_ONLY_HIGH'
                    )
                ]
            )
        self.chats: dict[int,chats.Chat] = {}

    def clear_history_id(self,target_channel_id:int):
        """Clear chat history at specific channel id"""
        super().clear_history_id(target_channel_id=target_channel_id)
        if target_channel_id in self.chats:
            del self.chats[target_channel_id]

    def clear_history_all(self):
        """Clear entire chat history"""
        super().clear_history_all()
        self.chats.clear()

    def format_history(self,channel_id:int):
        """Make a formatted history for Google GenAI chat creating function"""
        formatted_history = []
        if channel_id in self.chat_history:
            for msg in self.chat_history[channel_id]:
                role = "model" if msg["role"] == "assistant" else msg["role"]
                formatted_history.append({
                    "role": role,
                    "parts": [{"text":msg["content"]}]
                })

        else: self.chat_history[channel_id] = []

        return formatted_history

    def ensure_chat_session(self, channel_id: int):
        """Create new channel chat session if it does not exist yet"""
        if channel_id not in self.chats:
            formatted_history = self.format_history(channel_id)
            self.chats[channel_id] = self.genai_client.chats.create(
                model=self.model_name,
                config=self.config,
                history=formatted_history if formatted_history else None
            )

    async def get_response(self,prompt:str, channel_id:int=0, response_config:types.GenerateContentConfig|None=None, use_current_chat_session=False):
        """Send a prompt to the model and get response"""
        # Get chat session based on channel id
        if use_current_chat_session:
            self.ensure_chat_session(channel_id)
            chat_session = self.chats[channel_id]

        # If use_current_chat == True and response_config is not None then it leads to the bot forgetting the sysprompt (response_config overwriting self.config error)
        if response_config is not None and self.config is not None:
            if response_config.system_instruction is None:
                response_config.system_instruction = self.config.system_instruction
            if response_config.safety_settings is None:
                response_config.safety_settings = self.config.safety_settings

        # Retry mechanism config
        attempt = 0
        max_retries = 3
        retry_delay = 2
        response = None

        # Generate a response in another thread with a retry mechanism
        while attempt <= max_retries:
            try:
                if use_current_chat_session:
                    response = await asyncio.to_thread(
                        chat_session.send_message,
                        message=prompt,
                        config=response_config
                    )
                else:
                    response = await asyncio.to_thread(
                        self.genai_client.models.generate_content,
                        model=self.model_name,
                        contents=prompt,
                        config=response_config
                    )
                break
            except (errors.APIError, ConnectionError, TimeoutError, OSError) as e:
                if isinstance(e, errors.APIError) and e.code not in (503, 429):
                    raise Exception(f"Unable to get response from {self.bot_name}: {e}")
                if attempt < max_retries:
                    LogSystem().write('w', f"Model is having issue responding: {e}\nRetrying (attempt {attempt+1}/{max_retries}) in {retry_delay}s...")
                    await asyncio.sleep(retry_delay)
                    attempt += 1
                    retry_delay *= 2
                    continue
                else:
                    raise Exception(f"Timeout while getting response from {self.bot_name}: {e}")
        if response_config:
            return response.parsed
        return response.text

    async def get_weather(self, weather_request:WeatherRequest):
        """Fetch and parse weather information from WeatherAPI"""
        weather_info:dict = {}
        weather_api_url = "https://api.weatherapi.com/v1/forecast.json"
        api_key = os.getenv("WEATHER_API_KEY")

        if not api_key:
            LogSystem().write('e', "WEATHER_API_KEY is not set in environment variables.")
            return weather_info

        count = min(len(weather_request.destinations), len(weather_request.forecast_days),3)

        for i in range(count):
            destination = weather_request.destinations[i]
            # WeatherAPI 'days' parameter requires at least 1 (1 = today only, 2 = today + tomorrow, etc.)
            req_days = max(0, min(weather_request.forecast_days[i], 3))
            api_days = 1 if req_days == 0 else req_days + 1
            
            # Retry mechanism config
            attempt = 0
            max_retries = 3
            retry_delay = 2

            # Parameters for HTTP request
            params = {
                'key': api_key,
                'q': destination,
                'days': api_days,
                'aqi': 'no',
                'alerts': 'no'
            }
            while attempt <= max_retries:
                try:
                    response = await asyncio.to_thread(
                        requests.get,
                        url=weather_api_url,
                        params=params,
                        timeout=10
                    )
                    response.raise_for_status()
                    data = response.json()

                    # Extract data and format weather info
                    location_name = f"{data['location']['name']}, {data['location']['country']}"
                    city_data = {
                        "local_time": data["location"]["localtime"],
                        "current": {
                            "condition": data["current"]["condition"]["text"],
                            "temp_c": data["current"]["temp_c"],
                            "feelslike_c": data["current"]["feelslike_c"],
                            "humidity": data["current"]["humidity"],
                            "wind_kph": data["current"]["wind_kph"],
                            "uv": data["current"]["uv"]
                        }
                    }

                    # Include daily forecast
                    if "forecast" in data:
                        city_data["forecast"] = {}
                        for day_entry in data["forecast"]["forecastday"]:
                            date_str = day_entry["date"]
                            day_summary = day_entry["day"]
                            city_data["forecast"][date_str] = {
                                "condition": day_summary["condition"]["text"],
                                "maxtemp_c": day_summary["maxtemp_c"],
                                "mintemp_c": day_summary["mintemp_c"],
                                "avgtemp_c": day_summary["avgtemp_c"],
                                "avghumidity": day_summary["avghumidity"],
                                "daily_chance_of_rain": day_summary["daily_chance_of_rain"],
                                "maxwind_kph": day_summary["maxwind_kph"],
                                # Sample key 3-hour intervals to keep context concise
                                "hourly_highlights": {
                                    h["time"].split(" ")[1]: {
                                        "temp_c": h["temp_c"],
                                        "condition": h["condition"]["text"],
                                        "chance_of_rain": h["chance_of_rain"]
                                    }
                                    for h in day_entry.get("hour", [])
                                    if h["time"].endswith(("06:00", "09:00", "12:00", "15:00", "18:00", "21:00"))
                                }
                            }

                    weather_info[location_name] = city_data
                    break
                
                except requests.exceptions.RequestException as e:
                    if attempt < max_retries:
                        LogSystem().write('w', f"Having issue getting weather info for {destination}: {e}\nRetrying (attempt {attempt+1}/{max_retries}) in {retry_delay}s...")
                        await asyncio.sleep(retry_delay)
                        attempt += 1
                        retry_delay *= 2
                        continue
                    else:
                        LogSystem().write('e', f"Failed to get weather info for {destination} after retries: {e}")
                        raise Exception(f"Failed to get weather info for {destination} after retries: {e}")

        return weather_info