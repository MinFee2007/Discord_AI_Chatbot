import discord

from src.system_log import LogSystem
from src.bot_base import GoogleBot

class Alice(GoogleBot):
    def __init__(self):
        super().__init__(
            token_env_var="ALICE",
            bot_name="Alice",
            model_name="gemini-3.5-flash-lite",
            history_filepath="histories/chat_history_alice.json",
            prompt_filepath="prompts/bot_alice_sysprompt.txt",
            permission_filepath="permission/bot_alice_permission_cmd.txt",
            forbidden_channels_filepath="permission/bot_alice_forbidden_channel.txt",
            forbidden_users_filepath="permission/bot_alice_forbidden_user.txt",
            message_limit=60
        )

        ERROR_MSG = "Sorry, I'm having a bit of an issue."
        INVALID_PERMISSION_MSG = "Sorry, I can't do that for you."
        SLEEP_MSG = f"zzz *{self.bot_name} is sleeping peacefully* zzz"

        # Register events for client
        @self.discord_bot.event
        async def on_ready():
            LogSystem().write('n',f'Successfully logged in as: {self.discord_bot.user} (ID: {self.discord_bot.user.id})')

        @self.discord_bot.event
        async def on_message(message:discord.Message):
            if message.author == self.discord_bot.user or message.author.bot:
                return

            if message.content.startswith(f'Where is Alice?'):
                await message.reply(f"I'm here, {message.author.mention}!")

            elif self.discord_bot.user.mentioned_in(message):
                if message.content.startswith(f'<@{self.discord_bot.user.id}>, clean room ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, clean room '):
                    # Clear chat history at specific channel id
                    if not await self.can_execute_action(message, "mod", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        # Split the chat into 2 parts, the channel id would be in the second part
                        parts = message.content.split('clean room ')
                        arg = parts[1].strip() if len(parts) > 1 else ""
                        target_channel_id = None
                        if arg.isdigit():
                            target_channel_id = int(parts[1].strip())
                        else:
                            raise Exception("Unable to find channel ID")
                        # Clear chat history
                        self.clear_history_id(target_channel_id=target_channel_id)
            
                        # Notify
                        await message.reply(f"I have finished cleaning the room.")
                        LogSystem().write('n', f"User {message.author.name} cleared history for channel {target_channel_id}")
            
                    except Exception as e:
                        await message.reply(ERROR_MSG)
                        LogSystem().write('e', f"User {message.author.name} got an error while clearing history for channel {target_channel_id}: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, clean this room') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, clean this room'):
                    # Clear chat history at specific channel where the command is in
                    if not await self.can_execute_action(message, "mod", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        # Get channel id
                        target_channel_id = message.channel.id
            
                        # Clear chat history
                        self.clear_history_id(target_channel_id=target_channel_id)
            
                        # Notify
                        await message.reply(f"I have finished cleaning the room.")
                        LogSystem().write('n', f"User {message.author.name} cleared history for channel {target_channel_id}")
            
                    except Exception as e:
                        await message.reply(ERROR_MSG)
                        LogSystem().write('e', f"User {message.author.name} got an error while clearing history for channel {target_channel_id}: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, clean the house') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, clean the house'):
                    # Clear entire chat history
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        self.clear_history_all()
                        await message.reply("I have finished cleaning the house.")
                        LogSystem().write('n', f"User {message.author.name} cleared entire chat history.")
                    except Exception as e:
                        await message.reply("Sorry, I couldn't clean the house.")
                        LogSystem().write('e', f"Error cleaning house: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, write a new diary') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, write a new diary'):
                    # Clear bot log file
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    LogSystem().clear()
                    await message.reply("I have bought a new diary.")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, take a nap') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, take a nap'):
                    # Put the bot into sleep mode
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    self.is_sleeping = True
                    LogSystem().write('n',f"User {message.author.name} put {self.bot_name} into sleep")
                    await message.reply("Goodnight!")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, wake up') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, wake up'):
                    # Put the bot out of sleep mode
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    self.is_sleeping = False
                    LogSystem().write('n',f"User {message.author.name} woke {self.bot_name} up")
                    await message.reply("Good morning")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, do not come in ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, do not come in '):
                    # Add a channel into forbidden channels (the command syntax can be either "do not come in here" or "do not come in <channel_id>")
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        self.abandon_channel(message)
                        await message.reply("Understood.")

                    except Exception as e:
                        await message.reply("Sorry, can you repeat that?")
                        LogSystem().write('e', f"Error adding forbidden channel: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, you can come in ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, you can come in '):
                    # Remove a channel from forbidden channels (the command can be either "you can come in here" or "you can come in <channel_id>")
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        self.unabandon_channel(message)
                        await message.reply("Understood.")

                    except Exception as e:
                        await message.reply("Sorry, can you repeat that?")
                        LogSystem().write('e', f"Error removing forbidden channel: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, stay away from ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, stay away from '):
                    # Add a user into forbidden users ("stay away from <user_id>")
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        # Get target user id
                        target_user_id = None
                        parts = message.content.split("from ")
                        if len(parts) > 1 and parts[1].strip().isdigit():
                            target_user_id = int(parts[1].strip())
                        else:
                            raise Exception(f"Unable to find user ID from message: {message.content}")
                        # Ban user
                        self.ban_user(target_user_id)
                        await message.reply("Understood.")

                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e', f"Error banning user: {e}")

                elif (" is a friend" in message.content) and (message.content.startswith(f'<@{self.discord_bot.user.id}>, ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, ')):
                    # Remove a user from forbidden users ("user_id is a friend")
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                            return
                    try:
                        parts = message.content.split(f"{self.discord_bot.user.id}>, ")
                        if len(parts) > 1: parts = parts[1].split(" is a friend")
                        else: raise Exception(f"Unable to find user id from message: {message.content}")
                        if parts[0].strip().isdigit():
                            self.unban_user(user_id=int(parts[0].strip()))
                            await message.reply("Understood.")
                        else: raise Exception(f"Unable to find user id from message: {message.content}")

                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e', f"Error unbanning user: {e}")
                elif message.content.startswith(f"<@{self.discord_bot.user.id}>, config chess") or message.content.startswith(f"<@!{self.discord_bot.user.id}>, config chess"):
                    # Configure chess engine
                    if not await self.can_execute_action(message, "mod", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        await self.set_chess_manager_config(message)
            
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e', f"User {message.author.name} got an error while configuring chess engine for channel {target_channel_id}: {e}")
                elif message.content.startswith(f"<@{self.discord_bot.user.id}>, show config chess") or message.content.startswith(f"<@!{self.discord_bot.user.id}>, show config chess"):
                    # Show chess engine configuration
                    if not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                        return
                    await self.show_chess_manager_config(message)
                elif message.content.startswith(f"<@{self.discord_bot.user.id}>, let's play chess") or message.content.startswith(f"<@!{self.discord_bot.user.id}>, let's play chess"):
                    # Start a chess game
                    if (message.channel.id in self.active_chess_game) or (not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG)):
                        return
                    try:
                        await self.start_chess(message)
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e',f"Unable to start a chess game: {e}")
                elif message.content.startswith("Show the board"):
                    # Reveal the board without making a move
                    if (message.channel.id not in self.active_chess_game) or (self.active_chess_game[message.channel.id]["player_id"] != message.author.id) or (not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG)):
                        return
                    try:
                        await self.show_board(message)
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e',f"Unable to reveal the chess board: {e}")
                elif message.content.startswith("move: "):
                    # Make a move in the chess game
                    if (message.channel.id not in self.active_chess_game) or (self.active_chess_game[message.channel.id]["player_id"] != message.author.id) or (not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG)):
                        return
                    try:
                        await self.play_chess_turn(message)
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e',f"Unable to make a move in chess game: {e}")
                elif message.content.startswith("I surrender"):
                    # Surrender in chess game
                    if (message.channel.id not in self.active_chess_game) or (self.active_chess_game[message.channel.id]["player_id"] != message.author.id) or (not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG)):
                        return
                    try:
                        await self.chess_surrender(message)
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e',f"Unable to surrender in chess game: {e}")
                elif message.content.startswith(f"<@{self.discord_bot.user.id}>, end chess game in ") or message.content.startswith(f"<@!{self.discord_bot.user.id}>, end chess game in "):
                    # Force the chess game to end in a channel
                    if (not (message.channel.id in self.active_chess_game and message.author.id == self.active_chess_game[message.channel.id]["player_id"])) or (not await self.can_execute_action(message, "mod", False, INVALID_PERMISSION_MSG)):
                        return
                    try:
                        await self.end_chess_game(message)
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e', f"User {message.author.name} got an error while ending chess game: {e}")
                elif message.content.startswith(f"<@{self.discord_bot.user.id}>, search X:") or message.content.startswith(f"<@!{self.discord_bot.user.id}>, search X:"):
                    # Search for posts on X
                    if not await self.can_execute_action(message, "mod", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                        return
                    try:
                        channel_id = message.channel.id
                        user_id = message.author.id
                        user_nickname = message.author.display_name
                        LogSystem().write("n",f"User {user_id} with nickname {user_nickname} used X search in channel {channel_id}")
                        await self.search_x(message)
                    except Exception as e:
                        await message.reply(f"{ERROR_MSG}: {e}")
                        LogSystem().write('e', f"User {message.author.name} got an error while searching posts on X: {e}")
                else:
                    # Botchat features
                    if not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                        return
                    if " weather " in message.content.lower():
                        # Weather forecasting
                        try:
                            await self.weather_forecast(message=message)
                        except Exception as e:
                            LogSystem().write('e',f"Weather forecast: {e}")
                            await message.reply(f"{ERROR_MSG}: {e}")
                    else:
                        # Communicate with chatbot (can be used by everyone)
                        try:
                            await self.chat(message=message)

                        except Exception as e:
                            LogSystem().write('e',f"Normal chat: {e}")
                            await message.reply(f"{ERROR_MSG}: {e}")
            await self.discord_bot.process_commands(message)