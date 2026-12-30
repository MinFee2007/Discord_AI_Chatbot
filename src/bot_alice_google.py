import discord
import random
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

        # Register events for client
        @self.discord_bot.event
        async def on_ready():
            LogSystem().write('n',f'Successfully logged in as: {self.discord_bot.user} (ID: {self.discord_bot.user.id})')
            # Sync slash commands with Discord
            try:
                synced = await self.discord_bot.tree.sync()
                print(f"Synced {len(synced)} slash command(s) for {self.bot_name}")
            except Exception as e:
                print(f"Failed to sync commands for {self.bot_name}: {e}")

        @self.discord_bot.event
        async def on_message(message:discord.Message):
            if message.author == self.discord_bot.user or message.author.bot:
                return

            if message.content.startswith(f'Where is Alice?'):
                await message.reply(f"I'm here, {message.author.mention}!")

            elif self.discord_bot.user.mentioned_in(message):
                # Botchat features
                if not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                    return
                if ("thời tiết" in message.content.lower()) or ("weather" in message.content.lower()):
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

        # Usage: /ping
        @self.discord_bot.tree.command(name="ping", description="See the bot's ping")
        async def ping(interaction: discord.Interaction):
            """Show bot's ping"""
            await interaction.response.send_message(f"Bot's latency: {round(self.discord_bot.latency * 1000)}ms")

        # Usage: /say Hello everyone!
        @self.discord_bot.tree.command(name="say", description="Let the bot say something for you")
        @app_commands.describe(message="The content that you want the bot to say")
        async def say(interaction: discord.Interaction, *, message: str):
            if interaction.channel is None:
                await interaction.response.send_message(
                    "Unable to send message.",
                    ephemeral=True
                )
                return
            # Send the content into the channel
            await interaction.channel.send(message)
            # Response notification (only the command user can see) to complete interaction
            await interaction.response.send_message("Your message is sent!", ephemeral=True)

        # # Usage: /avatar @User
        @self.discord_bot.tree.command(name="avatar", description="See someone's pfp")
        @app_commands.describe(member="The targetted person, if left blank then the targetted person is yourself")
        async def avatar(interaction: discord.Interaction, member: discord.Member = None):
            # If no user is mentioned, default to the person who ran the command
            member = member or interaction.user
            
            embed = discord.Embed(title=f"{member.display_name}'s avatar", color=discord.Color.blue())
            embed.set_image(url=member.display_avatar.url)
            await interaction.response.send_message(embed=embed)

        # Usage: /roll 20
        @self.discord_bot.tree.command(name="roll", description="Throw a die")
        @app_commands.describe(sides="The number of sides on a die, if left blank, it defaults to 6")
        async def roll(interaction: discord.Interaction, sides: int = 6):
            try:
                result = random.randint(1, sides)
            except:
                await interaction.response.send_message(f"Invalid number of sides")
                return
            await interaction.response.send_message(f"🎲 You got **{result}** (1-{sides}).")

        # Usage: /userinfo [user]
        @self.discord_bot.tree.command(name="userinfo", description="See someone's information")
        @app_commands.describe(member="The targetted person, if left blank then the targetted person is yourself")
        async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
            member = member or interaction.user
            
            embed = discord.Embed(title=f"Information about: {member.name}", color=discord.Color.green())
            embed.add_field(name="ID", value=member.id, inline=True)
            embed.add_field(name="Guild join date", value=member.joined_at.strftime("%Y-%m-%d"), inline=True)
            embed.set_thumbnail(url=member.display_avatar.url)
            
            await interaction.response.send_message(embed=embed)

        @self.discord_bot.tree.command(name="cleanchathistory", description="Clean chat history with the chatbot at a specific channel")
        @app_commands.describe(channel_id="The channel ID that you want to clean chat history in (type 'here' for the current channel)")
        async def cleanchathistory(interaction: discord.Interaction, channel_id: str):
            if not await self.can_execute_action(interaction, "mod", False, INVALID_PERMISSION_MSG):
                return
            try:
                if channel_id == "here":
                    target_channel_id = interaction.channel.id
                else:
                    target_channel_id = int(channel_id)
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
                    target_channel_id = interaction.channel.id
                else:
                    target_channel_id = int(channel_id)
                self.abandon_channel(target_channel_id)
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
                if channel_id == "here":
                    target_channel_id = interaction.channel.id
                else:
                    target_channel_id = int(channel_id)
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
                self.ban_user(int(target_user_id))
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
                self.unban_user(int(target_user_id))
                await interaction.response.send_message(f"Unblocked user {target_user_id} from using bot")
                LogSystem().write('n', f"User {interaction.user.name} unblocked user {target_user_id} from using {self.bot_name}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while unblocking user {target_user_id} from using {self.bot_name}: {e}")

        @self.discord_bot.tree.command(name="addmod", description="Give moderator role to someone")
        @app_commands.describe(user_id="User ID of the person whom you will give the mod role to")
        async def addmod(interaction: discord.Interaction, user_id: str): # For some reason, Discord doesn't allow long int input so I set this parameter data type into str
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            try:
                try:
                    user_id_int = int(user_id)
                except Exception as e:
                    await interaction.response.send_message(f"{ERROR_MSG}: Please input a valid ID", ephemeral=True)
                    return
                self.add_mod(user_id_int)
                await interaction.response.send_message(f"Added moderator role to user {user_id}")
                LogSystem().write('n', f"User {interaction.user.name} added moderation role to user {user_id}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('n', f"User {interaction.user.name} got an error adding moderator role: {e}")

        @self.discord_bot.tree.command(name="removemod", description="Remove moderator role from someone")
        @app_commands.describe(user_id="User ID of the person whom you will remove the mod role from")
        async def removemod(interaction: discord.Interaction, user_id: str): # For some reason, Discord doesn't allow long int input so I set this parameter data type into str
            if not await self.can_execute_action(interaction, "admin", False, INVALID_PERMISSION_MSG):
                return
            try:
                try:
                    user_id_int = int(user_id)
                except Exception as e:
                    await interaction.response.send_message(f"{ERROR_MSG}: Hãy nhập số ID hợp lệ", ephemeral=True)
                    return
                self.remove_mod(user_id_int)
                await interaction.response.send_message(f"Removed moderator role from user {user_id}")
                LogSystem().write('n', f"User {interaction.user.name} removed moderation role to user {user_id}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('n', f"User {interaction.user.name} got an error removing moderator role: {e}")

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
                    target_channel_id = interaction.channel.id
                else:
                    target_channel_id = int(channel_id)
                self.set_chess_manager_config(target_channel_id, max_depth, time_limit_ns, max_qs_depth)
                reply = (
                    f"Chess engine configuration in channel {target_channel_id} is set:\n"
                    f"- max_depth={max_depth}\n"
                    f"- time_limit_ns={time_limit_ns}\n"
                    f"- max_qs_depth={max_qs_depth}"
                )
                await interaction.response.send_message(reply)
                LogSystem().write('n', f"User {interaction.user.name} configured {self.bot_name}'s chess engine in channel {target_channel_id}:\n- max_depth={max_depth}\n- time_limit_ns={time_limit_ns}\n- max_qs_depth={max_qs_depth}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error configuring {self.bot_name}'s chess engine in channel {target_channel_id}: {e}")

        @self.discord_bot.tree.command(name="showconfigchess", description="Show the bot's chess engine configuration in a specific channel")
        @app_commands.describe(channel_id="The channel ID that you want to see the the bot's chess engine configuration (type 'here' for this channel)")
        async def showconfigchess(interaction: discord.Interaction, channel_id: str):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            try:
                if channel_id == "here":
                    target_channel_id = interaction.channel.id
                else:
                    target_channel_id = int(channel_id)
                reply = self.show_chess_manager_config(target_channel_id)
                await interaction.response.send_message(reply)
                LogSystem().write('n', f"User {interaction.user.name} revealed {self.bot_name}'s chess engine configuration in channel {target_channel_id}")
            except Exception as e:
                await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while revealing {self.bot_name}'s chess engine configuration in channel {target_channel_id}: {e}")

        @self.discord_bot.tree.command(name="startchess", description="Start a chess game with the bot")
        @app_commands.describe(context="A few words to invite your opponent to a game of chess, describing the initial board setup or how the pieces are arranged.")
        async def startchess(interaction: discord.Interaction, *, context: str):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            if interaction.channel.id in self.active_chess_game:
                await interaction.response.send_message("There's another chess game currently taking place in this channel.", ephemeral=True)
                return
            await interaction.response.defer(thinking=True)
            try:
                await self.start_chess(interaction, context)
            except Exception as e:
                await interaction.followup.send(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while starting a chess game with {self.bot_name} in channel {interaction.channel.id}: {e}")

        @self.discord_bot.tree.command(name="chessshowboard", description="Show the board state without making a move in your chess game")
        async def chessshowboard(interaction: discord.Interaction):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            if (interaction.channel.id not in self.active_chess_game):
                await interaction.response.send_message("There is no chess game currently taking place in this channel.", ephemeral=True)
                return
            elif (self.active_chess_game[interaction.channel.id]["player_id"] != interaction.user.id):
                await interaction.response.send_message("There is a chess game currently taking place in this channel but you are not the player.", ephemeral=True)
                return
            try:
                await self.show_board(interaction)
            except Exception as e:
                if interaction.response.is_done():
                    await interaction.followup.send(f"{ERROR_MSG}: {e}", ephemeral=True)
                else:
                    await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while revealing the board in a chess game with {self.bot_name} in channel {interaction.channel.id}: {e}")

        @self.discord_bot.tree.command(name="chessmove", description="Make your turn in your chess game")
        @app_commands.describe(move="Your chess move (can be either in UCI or SAN format)")
        @app_commands.describe(comment="Some words to say to the bot while making your move (can leave empty)")
        async def chessmove(interaction: discord.Interaction, move: str, *, comment: str = ""):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            if (interaction.channel.id not in self.active_chess_game):
                await interaction.response.send_message("There is no chess game currently taking place in this channel.", ephemeral=True)
                return
            elif (self.active_chess_game[interaction.channel.id]["player_id"] != interaction.user.id):
                await interaction.response.send_message("There is a chess game currently taking place in this channel but you are not the player.", ephemeral=True)
                return
            await interaction.response.defer(thinking=True)
            try:
                await self.play_chess_turn(interaction, move, comment)
            except Exception as e:
                await interaction.followup.send(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e', f"User {interaction.user.name} got an error while making a move in a chess game with {self.bot_name} in channel {interaction.channel.id}: {e}")

        @self.discord_bot.tree.command(name="chessresign", description="Resign your current chess game")
        @app_commands.describe(comment="Say something to your bot such as your reason for resigning the chess game")
        async def chessresign(interaction: discord.Interaction, comment: str|None = None):
            # Surrender in chess game
            if (not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG)):
                return
            if (interaction.channel.id not in self.active_chess_game):
                await interaction.response.send_message("There is no chess game currently taking place in this channel.", ephemeral=True)
                return
            elif (self.active_chess_game[interaction.channel.id]["player_id"] != interaction.user.id):
                await interaction.response.send_message("There is a chess game currently taking place in this channel but you are not the player.", ephemeral=True)
                return
            await interaction.response.defer(thinking=True)
            try:
                await self.chess_surrender(interaction, comment)
            except Exception as e:
                if interaction.response.is_done():
                    await interaction.followup.send(f"{ERROR_MSG}: {e}", ephemeral=True)
                else:
                    await interaction.response.send_message(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e',f"User {interaction.user.name} got an error surrendering the chess game with {self.bot_name} in channel {interaction.channel.id}: {e}")

        @self.discord_bot.tree.command(name="chessendgame", description="Stop the chess game with the bot")
        @app_commands.describe(channel_id="The channel ID that you want to end the chess game in (type 'here' for this channel)")
        async def chessendgame(interaction: discord.Interaction, channel_id:str):
            if channel_id == "here":
                target_channel_id = interaction.channel.id
            else:
                try:
                    target_channel_id = int(channel_id)
                except ValueError:
                    await interaction.response.send_message("Invalid channel ID.", ephemeral=True)
                    return

            if target_channel_id not in self.active_chess_game:
                await interaction.response.send_message("There is no chess game currently taking place in the channel.", ephemeral=True)
                return
            elif interaction.user.id != self.active_chess_game[target_channel_id]["player_id"]:
                if not await self.can_execute_action(interaction, "mod", False, INVALID_PERMISSION_MSG):
                    return

            await interaction.response.defer(thinking=True)
            try:
                await self.end_chess_game(interaction, target_channel_id)
            except Exception as e:
                await interaction.followup.send(f"{ERROR_MSG}: {e}", ephemeral=True)
                LogSystem().write('e',f"User {interaction.user.name} got an error stopping {self.bot_name}'s chess game in channel {target_channel_id}: {e}")

        @self.discord_bot.tree.command(name="searchx", description="Find some X posts based on your search prompts")
        @app_commands.describe(search_query="Your search query")
        @app_commands.describe(username="A specific X profile that you want to search for their posts (leave blank for general search by default)")
        @app_commands.describe(max_results="Number of posts to be found, up to 10 posts (leave blank to search for 5 posts by default)")
        @app_commands.describe(min_likes="(NOT WORKING) Filter out posts with a number of likes lower than this parameter (leave blank to set a default value of 100)")
        async def searchXpost(interaction: discord.Interaction, username: str|None = None, max_results: int = 5, min_likes: int = 100, *, search_query: str):
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return

            if not search_query:
                await interaction.response.send_message("Please input your search prompt.", ephemeral=True)
                return

            if max_results < 1 or max_results > 10:
                await interaction.response.send_message("Please input max results from 1 to 10.", ephemeral=True)
                return

            await interaction.response.defer(thinking=True)
            status_msg = await interaction.channel.send(
                f"Starting Apify Actor..."
            )

            last_edit_elapsed = -5
            async def update_status(state: str, elapsed: int, run_id: str):
                nonlocal last_edit_elapsed
                if state != "SUCCEEDED" and (elapsed - last_edit_elapsed) < 5:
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
                raw_items = await self.call_x_crawler_actor(search_query, username, max_results, min_likes, on_progress=update_status)
                grouped_posts = self._flatten_x_dataset_items(raw_items, search_query)
                formatted_result = self.format_x_search_results(grouped_posts)

                try:
                    await status_msg.delete()
                except Exception:
                    pass

                for search, embeds in formatted_result.items():
                    if len(embeds) == 0:
                        await interaction.followup.send(f"Search prompt: {search}\nNo posts found.")
                        continue
                    await interaction.followup.send(f"Search prompt: {search}")
                    for embed in embeds:
                        await interaction.followup.send(embed=embed)

                LogSystem().write("n", f"User {interaction.user.name} used {self.bot_name}'s /searchx command in channel {interaction.channel_id}")
            except Exception as e:
                LogSystem().write("e", f"User {interaction.user.name} got an error using {self.bot_name}'s /searchx command in channel {interaction.channel_id}: {e}")
                await interaction.followup.send(f"{ERROR_MSG}: {e}")