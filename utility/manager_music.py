import asyncio
from collections import deque
from typing import Dict, Deque, Optional
import discord
import wavelink

from src.system_log import LogSystem


class GuildMusicQueue:
    def __init__(self) -> None:
        self.items: Deque[wavelink.Playable] = deque()
        self.lock = asyncio.Lock()

class MusicManager:
    def __init__(self) -> None:
        self.queues: Dict[int, GuildMusicQueue] = {}
        self._node_connected = False

    def get_queue(self, guild_id: int) -> GuildMusicQueue:
        if guild_id not in self.queues:
            self.queues[guild_id] = GuildMusicQueue()
        return self.queues[guild_id]

    async def ensure_node(self, bot: discord.Client) -> None:
        if self._node_connected:
            return
        uri = None
        password = None
        import os
        uri = os.getenv("LAVALINK_URI")
        password = os.getenv("LAVALINK_PASSWORD")

        node = wavelink.Node(uri=uri, password=password)
        await wavelink.Pool.connect(nodes=[node], client=bot, cache_capacity=100)
        self._node_connected = True

    async def search_track(self, query: str, source: str = "soundcloud") -> Optional[wavelink.Playable]:
        q = query.strip()
        if q.startswith(("http://", "https://")):
            tracks = await wavelink.Playable.search(q)
        else:
            tracks = await wavelink.Playable.search(f"{q}", source=wavelink.TrackSource.SoundCloud if source=="soundcloud" else None)

        if not tracks:
            return None
        if isinstance(tracks, wavelink.Playlist):
            return tracks.tracks[0] if tracks.tracks else None
        return tracks[0]

    async def play_next(self, player: wavelink.Player) -> Optional[wavelink.Playable]:
        if not player.guild:
            return None
        queue = self.get_queue(player.guild.id)
        async with queue.lock:
            if not queue.items:
                return None
            nxt = queue.items.popleft()
        await player.play(nxt)
        return nxt

    async def handle_track_end(self, payload: wavelink.TrackEndEventPayload) -> None:
        player = payload.player
        if not player or not player.guild:
            return
        # Tránh tự nhảy bài nếu bị thay thế thủ công
        if payload.reason == "replaced":
            return
        try:
            nxt = await self.play_next(player)
            if nxt is None:
                await player.disconnect()
        except Exception as e:
            LogSystem().write("e", f"Music play_next error (guild {player.guild.id}): {e}")

    async def handle_track_exception(
        self,
        payload: wavelink.TrackExceptionEventPayload,
        notify_channel: Optional[discord.abc.Messageable] = None,
    ) -> None:
        player = payload.player
        guild_id = player.guild.id if player and player.guild else -1
        err_msg = getattr(payload.exception, "message", None) or str(payload.exception)
        LogSystem().write("e", f"Music TrackException (guild {guild_id}): {err_msg}")

        if notify_channel:
            try:
                await notify_channel.send(f"Không phát được bài này: `{err_msg}`")
            except Exception:
                pass

        if player and player.connected:
            try:
                nxt = await self.play_next(player)
                if nxt is None:
                    await player.disconnect()
            except Exception as e:
                LogSystem().write("e", f"Music fallback after exception failed: {e}")