import discord
import random
from discord import app_commands

from src.system_log import LogSystem
from src.bot_base import GoogleBot

class Grok(GoogleBot):
    def __init__(self):
        super().__init__(
            token_env_var="GROK",
            bot_name="Mộc",
            model_name="gemini-3.5-flash-lite",
            history_filepath="histories/chat_history_grok.json",
            prompt_filepath="prompts/bot_grok_sysprompt.txt",
            permission_filepath="permission/bot_grok_permission_cmd.txt",
            forbidden_channels_filepath="permission/bot_grok_forbidden_channel.txt",
            forbidden_users_filepath="permission/bot_grok_forbidden_user.txt",
            message_limit=60
        )

        ERROR_MSG = "Tôi đang bị lắc"
        INVALID_PERMISSION_MSG = "Bạn không có quyền hạn truy cập lệnh này"
        SLEEP_MSG = "Tôi đang trong chế độ ngủ"

        # Register events for bot
        @self.discord_bot.event
        async def on_ready():
            LogSystem().write('n',f'Successfully logged in as: {self.discord_bot.user} (ID: {self.discord_bot.user.id})')
            # Sync slash commands with Discord
            try:
                synced = await self.discord_bot.tree.sync()
                print(f"Synced {len(synced)} slash command(s)")
            except Exception as e:
                print(f"Failed to sync commands: {e}")

        @self.discord_bot.event
        async def on_message(message: discord.Message):
            if message.author == self.discord_bot.user or message.author.bot:
                return

            elif self.discord_bot.user.mentioned_in(message):
                if message.content.startswith(f'<@{self.discord_bot.user.id}>, dọn kênh ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, dọn kênh '):
                    # Clear chat history at specific channel id
                    if not await self.can_execute_action(message, "mod", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        # Split the chat into 2 parts, the channel id would be in the second part
                        parts = message.content.split('dọn kênh ')
                        arg = parts[1].strip() if len(parts) > 1 else ""
                        target_channel_id = None
                        if arg.isdigit():
                            target_channel_id = int(parts[1].strip())
                        else:
                            raise Exception("Không kiếm được ID kênh")
                        # Clear chat history
                        self.clear_history_id(target_channel_id=target_channel_id)
            
                        # Notify
                        await message.reply(f"Dọn xong rồi bri.")
                        LogSystem().write('n', f"User {message.author.name} cleared history for channel {target_channel_id}")
            
                    except Exception as e:
                        await message.reply(ERROR_MSG)
                        LogSystem().write('e', f"User {message.author.name} got an error while clearing history for channel {target_channel_id}: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, dọn kênh này') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, dọn kênh này'):
                    # Clear chat history at specific channel where the command is in
                    if not await self.can_execute_action(message, "mod", False, INVALID_PERMISSION_MSG):
                        return
                    try:
                        # Get channel id
                        target_channel_id = message.channel.id
            
                        # Clear chat history
                        self.clear_history_id(target_channel_id=target_channel_id)
            
                        # Notify
                        await message.reply(f"Dọn xong rồi bri.")
                        LogSystem().write('n', f"User {message.author.name} cleared history for channel {target_channel_id}")
            
                    except Exception as e:
                        await message.reply(ERROR_MSG)
                        LogSystem().write('e', f"User {message.author.name} got an error while clearing history for channel {target_channel_id}: {e}")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, dọn tất cả') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, dọn tất cả'):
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

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, dọn file log') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, dọn file log'):
                    # Clear bot log file
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    LogSystem().clear()
                    await message.reply("I have bought a new diary.")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, ngủ') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, ngủ'):
                    # Put the bot into sleep mode
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    self.is_sleeping = True
                    LogSystem().write('n',f"User {message.author.name} put {self.bot_name} into sleep")
                    await message.reply("Khò khò")

                elif message.content.startswith(f'<@{self.discord_bot.user.id}>, dậy') or message.content.startswith(f'<@!{self.discord_bot.user.id}>, dậy'):
                    # Put the bot out of sleep mode
                    if not await self.can_execute_action(message, "admin", False, INVALID_PERMISSION_MSG):
                        return
                    self.is_sleeping = False
                    LogSystem().write('n',f"User {message.author.name} woke {self.bot_name} up")
                    await message.reply("Dậy rồi")

                else:
                    # Botchat features
                    if not await self.can_execute_action(message, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                        return
                    if " thời tiết " in message.content.lower():
                        # Weather forecasting
                        try:
                            await self.weather_forecast(message=message)
                        except Exception as e:
                            LogSystem().write('e',f"Weather forecast: {e}")
                            await message.reply(f"{ERROR_MSG}: {e}")
                    else:
                        # Communicate with chatbot
                        try:
                            await self.chat(message=message)

                        except Exception as e:
                            LogSystem().write('e',f"Normal chat: {e}")
                            await message.reply(f"{ERROR_MSG}: {e}")

        # # Usage: /ping
        @self.discord_bot.tree.command(name="ping", description="Xem độ trễ của bot")
        async def ping(interaction: discord.Interaction):
            """Show bot's ping"""
            await interaction.response.send_message(f"Độ trễ của bot: {round(self.discord_bot.latency * 1000)}ms")

        # Usage: /say Hello everyone!
        @self.discord_bot.tree.command(name="say", description="Để bot nói gì đó thay bạn")
        @app_commands.describe(message="Nội dung bạn muốn bot gửi")
        async def say(interaction: discord.Interaction, *, message: str):
            if interaction.channel is None:
                await interaction.response.send_message(
                    "Không thể gửi tin nhắn trong kênh hiện tại.",
                    ephemeral=True
                )
                return
            # Send the content into the channel
            await interaction.channel.send(message)
            # Response notification (only the command user can see) to complete interaction
            await interaction.response.send_message("Đã gửi tin nhắn!", ephemeral=True)

        # # Usage: /avatar @User
        @self.discord_bot.tree.command(name="avatar", description="Xem ảnh hồ sơ của một người nào đó")
        @app_commands.describe(member="Người bạn muốn xem avatar, nếu bỏ qua thì sẽ xem avatar của bạn")
        async def avatar(interaction: discord.Interaction, member: discord.Member = None):
            # If no user is mentioned, default to the person who ran the command
            member = member or interaction.user
            
            embed = discord.Embed(title=f"{member.display_name}'s Avatar", color=discord.Color.blue())
            embed.set_image(url=member.display_avatar.url)
            await interaction.response.send_message(embed=embed)

        # Usage: /roll 20
        @self.discord_bot.tree.command(name="roll", description="Tung một cục xúc xắc")
        @app_commands.describe(sides="Số mặt của xúc xắc, nếu bỏ qua thì mặc định là 6")
        async def roll(interaction: discord.Interaction, sides: int = 6):
            try:
                result = random.randint(1, sides)
            except:
                await interaction.response.send_message(f"Nhập số mặt của xúc xắc sai rồi")
                return
            await interaction.response.send_message(f"🎲 Bạn ra số **{result}** (1-{sides}).")

        # Usage: /userinfo [user]
        @self.discord_bot.tree.command(name="userinfo", description="Lấy thông tin về người dùng nào đó")
        @app_commands.describe(member="Người mà bạn muốn xem thông tin (bỏ trống thì mặc định là bạn)")
        async def userinfo(interaction: discord.Interaction, member: discord.Member = None):
            member = member or interaction.user
            
            embed = discord.Embed(title=f"Thông tin người dùng: {member.name}", color=discord.Color.green())
            embed.add_field(name="ID", value=member.id, inline=True)
            embed.add_field(name="Ngày tham gia máy chủ", value=member.joined_at.strftime("%Y-%m-%d"), inline=True)
            embed.set_thumbnail(url=member.display_avatar.url)
            
            await interaction.response.send_message(embed=embed)

        # Usage: /searchx
        @self.discord_bot.tree.command(name="searchx", description="Tìm các bài đăng X dựa trên tìm kiếm của bạn")
        @app_commands.describe(search_prompt="Nhập từ khóa tìm kiếm")
        async def searchXpost(interaction: discord.Interaction, *, search_prompt: str):
            """Search for X post"""
            if not await self.can_execute_action(interaction, "normal", True, INVALID_PERMISSION_MSG, SLEEP_MSG):
                return
            prompts = [line.strip() for line in search_prompt.splitlines() if line.strip()][:3]
            if not prompts:
                await interaction.response.send_message("Hãy nhập từ khóa tìm kiếm.", ephemeral=True)
                return

            await interaction.response.defer(thinking=True)
            status_msg = await interaction.channel.send(
                f"Searching X for {len(prompts)} prompt(s)... starting Apify Actor."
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
                        await status_msg.edit(content=f"Searching X ({state})... elapsed: {elapsed}s (Run `{run_id}`)")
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
                    await interaction.followup.send(f"Từ khóa tìm kiếm: {search}")
                    for embed in embeds:
                        await interaction.followup.send(embed=embed)

                LogSystem().write("n", f"User {interaction.user.id} used /searchx in channel {interaction.channel_id}")
            except Exception as e:
                LogSystem().write("e", f"Error in /searchx for user {interaction.user.name}: {e}")
                await interaction.followup.send(f"{ERROR_MSG}: {e}")

    def format_x_search_results(self, grouped_posts) -> dict[str:list[discord.Embed]]:
        """Format the result {prompt: [posts]} into Discord embeds"""
        formatted_result: dict[str:list[discord.Embed]] = {}
        search_count = 1
        for search_prompt, posts in grouped_posts.items():
            post_count = 1
            embeds:list[discord.Embed] = []
            for post in posts:
                embed = discord.Embed(color=discord.Color.dark_red(), title=f"Bài đăng thứ {post_count}:")
                embed.add_field(name="Thời gian đăng: ", value=f"{post["post_time"]} (đăng lúc {post["time_of_posting"]})", inline=False)
                embed.add_field(name="Nội dung", value=f"{post["text"]}", inline=False)
                embed.add_field(name="Tác giả", value=f"[**{post["author_name"]}**]({post["author_link"]})")
                embed.add_field(name="Đường dẫn", value=f"[**Nhấp vào đây**]({post["link"]})")
                embeds.append(embed)
                post_count += 1
            formatted_result[search_prompt] = embeds
            search_count += 1
        return formatted_result