import discord
from discord import app_commands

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

        @self.discord_bot.tree.command(name="cleanchathistory", description="Clean chat history with the chatbot at a specific channel")
        @app_commands.describe(channel_id="The channel ID that you want to clean chat history in (type 'here' for the current channel)")
        async def cleanchathistory(interaction: discord.Interaction, channel_id: str):
            if not await self.can_execute_action(interaction, "mod", False, INVALID_PERMISSION_MSG):
                return
            try:
                if channel_id == "here":
                    target_channel_id = str(interaction.channel.id)
                else:
                    target_channel_id = channel_id
                self.clear_history_id(target_channel_id)
                await interaction.response.send_message(f"Finished cleaning chat history in channel {target_channel_id}")
                LogSystem().write('n', f"User {interaction.user.name} cleared {self.bot_name}'s chat history in channel {target_channel_id}")

            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while clearing {self.bot_name}'s chat history in channel {target_channel_id}: {e}")

        @self.discord_bot.tree.command(name="cleanallchathistory", description="Clean chat history in all channels")
        async def cleanallchathistory(interaction: discord.Interaction):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            try:
                self.clear_history_all()
                await interaction.response.send_message("Finished cleaning chat history in all channels")
                LogSystem().write('n', f"User {interaction.user.name} cleared {self.bot_name}'s chat history in all channels")

            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while clearing {self.bot_name}'s chat history in all channels: {e}")

        @self.discord_bot.tree.command(name="cleanlog", description="Clean the bot log file")
        async def cleanlog(interaction: discord.Interaction):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            LogSystem().clear()
            await interaction.response.send_message("Finished cleaning log file")

        @self.discord_bot.tree.command(name="sleep", description="Put the bot into sleep mode")
        async def sleep(interaction: discord.Interaction):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            self.is_sleeping = True
            await interaction.response.send_message("Sleep mode is activated")
            LogSystem().write('n',f"User {interaction.user.name} put {self.bot_name} into sleep mode")

        @self.discord_bot.tree.command(name="wake", description="Put the bot out of sleep mode")
        async def wake(interaction: discord.Interaction):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            self.is_sleeping = False
            await interaction.response.send_message("Sleep mode is turned off")
            LogSystem().write('n',f"User {interaction.user.name} put {self.bot_name} out of sleep mode")

        @self.discord_bot.tree.command(name="blockchannel", description="Block the bot from operating in a specific channel")
        @app_commands.describe(channel_id="The channel ID that you want to block the bot from operating in (type 'here' for this channel)")
        async def blockchannel(interaction: discord.Interaction, channel_id: str):
            if not await self.can_execute_action(interaction, "mod", False, INVALID_PERMISSION_MSG):
                return
            try:
                if channel_id == "here":
                    target_channel_id = str(interaction.channel.id)
                else:
                    target_channel_id = channel_id
                await interaction.response.send_message(f"Bot is blocked from channel {target_channel_id}")
                LogSystem().write('n', f"User {interaction.user.name} blocked {self.bot_name} from channel {target_channel_id}")

            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while adding a new forbidden channel ({target_channel_id}) for {self.bot_name}: {e}")

        @self.discord_bot.tree.command(name="unblockchannel", description="Unblock the bot from operating in a specific channel")
        @app_commands.describe(channel_id="The channel ID that you want to unblock the bot from operating in (type 'here' for this channel)")
        async def unblockchannel(interaction: discord.Interaction, channel_id: str):
            if not await self.can_execute_action(interaction, "mod", False, INVALID_PERMISSION_MSG):
                return
            try:
                if target_channel_id == "here":
                    target_channel_id = str(interaction.channel.id)
                else:
                    target_channel_id = channel_id
                self.unabandon_channel(target_channel_id)
                await interaction.response.send_message(f"Bot is unblocked from channel {target_channel_id}")
                LogSystem().write('n', f"User {interaction.user.name} unblocked {self.bot_name} from channel {target_channel_id}")

            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while deleting a forbidden channel ({target_channel_id}) for {self.bot_name}: {e}")

        @self.discord_bot.tree.command(name="blockuser", description="Block a user from using this bot")
        @app_commands.describe(target_user_id="The user ID that you want to block from using this bot")
        async def blockuser(interaction: discord.Interaction, target_user_id: str):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            try:
                self.ban_user(target_user_id)
                await interaction.response.send_message(f"Blocked user {target_user_id} from using bot")
                LogSystem().write('n', f"User {interaction.user.name} blocked user {target_user_id} from using {self.bot_name}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while blocking user {target_user_id} from using {self.bot_name}: {e}")

        @self.discord_bot.tree.command(name="unblockuser", description="Unblock a user from using this bot")
        @app_commands.describe(target_user_id="The user ID that you want to unblock from using this bot")
        async def unblockuser(interaction: discord.Interaction, target_user_id: str):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            try:
                self.unban_user(target_user_id)
                await interaction.response.send_message(f"Unblocked user {target_user_id} from using bot")
                LogSystem().write('n', f"User {interaction.user.name} unblocked user {target_user_id} from using {self.bot_name}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while unblocking user {target_user_id} from using {self.bot_name}: {e}")

        @self.discord_bot.tree.command(name="configchess", description="Configure the bot's chess engine in a specific channel")
        @app_commands.describe(channel_id="The channel ID whose the bot's chess engine is to be configured (type 'here' for this channel)")
        @app_commands.describe(max_depth="The depth limit for the chess engine (accept value from 1 to 20, default 20)")
        @app_commands.describe(time_limit_ns="The computing time limit for the chess engine (accept value from 1,000,000,000 (1s) to 10,000,000,000 (10s), default 10s)")
        @app_commands.describe(max_qs_depth="The quiescence search depth limit for the chess engine (accept value from 3 to 10, default 10)")
        async def configchess(interaction: discord.Interaction, channel_id: str, max_depth: int, time_limit_ns: int, max_qs_depth: int):
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            try:
                if channel_id == "here":
                    target_channel_id = str(interaction.channel.id)
                else:
                    target_channel_id = channel_id
                self.set_chess_manager_config(target_channel_id, max_depth, time_limit_ns, max_qs_depth)
                reply = (
                    f"Chess engine configuration in channel {target_channel_id} is set:\n"
                    f"- max_depth={max_depth}\n"
                    f"- time_limit_ns={time_limit_ns}\n"
                    f"- max_qs_depth={max_qs_depth}"
                )
                await interaction.response.send_message(reply)
                LogSystem().write(f"User {interaction.user.name} configured {self.bot_name}'s chess engine in channel {target_channel_id}:\n- max_depth={max_depth}\n- time_limit_ns={time_limit_ns}\n- max_qs_depth={max_qs_depth}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write(f"User {interaction.user.name} got an error configuring {self.bot_name}'s chess engine in channel {target_channel_id}: {e}")

        @self.discord_bot.tree.command(name="showconfigchess", description="Show the bot's chess engine configuration in a specific channel")
        @app_commands.describe(channel_id="The channel ID that you want to see the the bot's chess engine configuration (type 'here' for this channel)")
        async def showconfigchess(interaction: discord.Interaction, channel_id: str):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            try:
                if channel_id == "here":
                    target_channel_id = str(interaction.channel.id)
                else:
                    target_channel_id = channel_id
                reply = self.show_chess_manager_config(target_channel_id)
                await interaction.response.send_message(reply)
                LogSystem().write('n', f"User {interaction.user.name} revealed {self.bot_name}'s chess engine configuration in channel {target_channel_id}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}")
                LogSystem().write('n', f"User {interaction.user.name} got an error while revealing {self.bot_name}'s chess engine configuration in channel {target_channel_id}: {e}")

        @self.discord_bot.tree.command(name="searchx", description="Find some X posts based on your search prompts")
        @app_commands.describe(search_prompt="Your search prompt")
        async def searchXpost(interaction: discord.Interaction, *, search_prompt: str):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            prompts = [line.strip() for line in search_prompt.splitlines() if line.strip()][:3]
            if not prompts:
                await interaction.response.send_message("Please input your search prompt.", ephemeral=True)
                return

            await interaction.response.defer(thinking=True)
            status_msg = await interaction.channel.send(
                f"Starting Apify Actor..."
            )

            last_edit_elapsed = -30

            async def update_status(state: str, elapsed: int, run_id: str):
                nonlocal last_edit_elapsed
                if state != "SUCCEEDED" and (elapsed - last_edit_elapsed) < 30:
                    return
                last_edit_elapsed = elapsed
                try:
                    if state == "SUCCEEDED":
                        await status_msg.edit(content=f"X search finished in {elapsed}s. Formatting results...")
                    else:
                        await status_msg.edit(content=f"Searching X ({state})...\nElapsed time: {elapsed}s\nRun ID: `{run_id}`")
                except Exception:
                    pass
            
            try:
                raw_items = await self.call_x_crawler_actor(prompts, on_progress=update_status)
                grouped_posts = self._flatten_x_dataset_items(raw_items, prompts)
                formatted_result = self.format_x_search_results(grouped_posts)

                try:
                    await status_msg.delete()
                except Exception:
                    pass

                for search, embeds in formatted_result.items():
                    await interaction.followup.send(f"Search prompt: {search}")
                    for embed in embeds:
                        await interaction.followup.send(embed=embed)

                LogSystem().write("n", f"User {interaction.user.name} used {self.bot_name}'s /searchx command in channel {interaction.channel_id}")
            except Exception as e:
                LogSystem().write("n", f"User {interaction.user.name} got en error using {self.bot_name}'s /searchx command in channel {interaction.channel_id}: {e}")
                await interaction.followup.send(f"{ERROR_MSG}: {e}")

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
                if message.content.startswith(f"<@{self.discord_bot.user.id}>, let's play chess") or message.content.startswith(f"<@!{self.discord_bot.user.id}>, let's play chess"):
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