"""Real-time WebSocket connection manager with atomic replay-to-live handoff.

Guarantees per connected client:
- Zero missed deliveries between historical DB replay and live stream.
- Zero duplicate deliveries (strictly monotonic seq deduplication).
- Per-client outbound queue + dedicated sender task so a slow client never blocks others.
- Optional Redis Pub/Sub adapter for horizontal multi-instance broadcasting.
"""
from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set

from fastapi import WebSocket

from app.config import settings

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ClientConnection:
    websocket: WebSocket
    match_id: str
    last_sent_seq: int
    replaying: bool = True
    pending_balls: List[dict] = field(default_factory=list)
    pending_events: List[dict] = field(default_factory=list)
    outbound: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=2000))
    sender_task: Optional[asyncio.Task] = None
    closed: bool = False

    def enqueue_json(self, payload: dict) -> None:
        if self.closed:
            return
        try:
            self.outbound.put_nowait(payload)
        except asyncio.QueueFull:
            # Backpressure protection for live-only stalled clients
            logger.warning("WebSocket outbound queue full for match=%s; closing slow client", self.match_id)
            self.closed = True

    async def enqueue_json_async(self, payload: dict) -> None:
        """Backpressure-aware enqueue for historical replay so large match histories never drop the socket."""
        if self.closed:
            return
        await self.outbound.put(payload)


class WebSocketManager:
    def __init__(self) -> None:
        self._rooms: Dict[str, Set[ClientConnection]] = {}
        self._room_locks: Dict[str, asyncio.Lock] = {}
        self._redis_client: Any = None
        self._redis_pubsub_task: Optional[asyncio.Task] = None

    def _get_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._room_locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._room_locks[match_id] = lock
        return lock

    async def start_redis_listener(self) -> None:
        """Optionally connect to Redis Pub/Sub for multi-instance fan-out."""
        if not settings.redis_url:
            return
        try:
            import redis.asyncio as aioredis  # type: ignore

            self._redis_client = aioredis.from_url(settings.redis_url, decode_responses=True)
            await self._redis_client.ping()
            self._redis_pubsub_task = asyncio.create_task(self._redis_listen_loop())
            logger.info("Connected to Redis Pub/Sub at %s", settings.redis_url)
        except Exception as exc:
            logger.warning("Redis unavailable (%s); continuing with in-memory WebSocket fan-out.", exc)
            self._redis_client = None

    async def stop_redis_listener(self) -> None:
        if self._redis_pubsub_task:
            self._redis_pubsub_task.cancel()
            try:
                await self._redis_pubsub_task
            except asyncio.CancelledError:
                pass
            self._redis_pubsub_task = None
        if self._redis_client:
            await self._redis_client.aclose()
            self._redis_client = None

    async def _redis_listen_loop(self) -> None:
        while self._redis_client is not None:
            pubsub = None
            try:
                pubsub = self._redis_client.pubsub()
                await pubsub.psubscribe("krikbuzz:match:*")
                async for message in pubsub.listen():
                    if message.get("type") != "pmessage":
                        continue
                    channel = message.get("channel", "")
                    if isinstance(channel, bytes):
                        channel = channel.decode("utf-8")
                    match_id = channel.split("krikbuzz:match:", 1)[-1]
                    data = message.get("data")
                    if isinstance(data, bytes):
                        data = data.decode("utf-8")
                    if not match_id or not data:
                        continue
                    try:
                        payload = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if payload.get("type") == "ball":
                        await self._fanout_ball_local(match_id, payload)
                    else:
                        await self._fanout_event_local(match_id, payload)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.warning("Redis Pub/Sub listener error (%s); retrying in 1s.", exc)
                await asyncio.sleep(1.0)
            finally:
                if pubsub is not None:
                    try:
                        await pubsub.punsubscribe("krikbuzz:match:*")
                        await pubsub.aclose()
                    except Exception:
                        pass

    async def _sender_loop(self, client: ClientConnection) -> None:
        try:
            while not client.closed:
                payload = await client.outbound.get()
                if payload is None:  # sentinel to stop
                    break
                try:
                    await client.websocket.send_json(payload)
                except Exception:
                    client.closed = True
                    break
        except asyncio.CancelledError:
            pass

    async def connect_and_replay(
        self,
        websocket: WebSocket,
        match_id: str,
        since: int,
        fetch_missed_balls: Callable[[str, int], List[dict]],
    ) -> ClientConnection:
        """Accept WS, register safely, replay missed balls (> since), and switch to live.

        Any ball broadcast while replay is querying the DB is buffered in `pending_balls`
        and strictly deduplicated via `seq > last_sent_seq` during the handoff under lock.
        """
        await websocket.accept()
        client = ClientConnection(websocket=websocket, match_id=match_id, last_sent_seq=max(0, since), replaying=True)
        client.sender_task = asyncio.create_task(self._sender_loop(client))

        lock = self._get_lock(match_id)
        async with lock:
            self._rooms.setdefault(match_id, set()).add(client)

        try:
            # Query DB after client is registered so no subsequent broadcast can be missed
            missed = await asyncio.to_thread(fetch_missed_balls, match_id, max(0, since))
            missed.sort(key=lambda b: int(b.get("seq", 0)))

            for ball in missed:
                if client.closed:
                    break
                seq = int(ball.get("seq", 0))
                if seq > client.last_sent_seq:
                    client.last_sent_seq = seq
                    await client.enqueue_json_async(ball)

            # Atomically drain buffered live balls & events and transition to live mode
            async with lock:
                if client.pending_balls:
                    buffered = sorted(client.pending_balls, key=lambda b: int(b.get("seq", 0)))
                    client.pending_balls.clear()
                    for ball in buffered:
                        seq = int(ball.get("seq", 0))
                        if seq > client.last_sent_seq:
                            client.last_sent_seq = seq
                            client.enqueue_json(ball)
                if client.pending_events:
                    events = list(client.pending_events)
                    client.pending_events.clear()
                    for evt in events:
                        client.enqueue_json(evt)
                client.replaying = False
        except Exception:
            await self.disconnect(client)
            raise

        return client

    async def disconnect(self, client: ClientConnection) -> None:
        client.closed = True
        lock = self._get_lock(client.match_id)
        async with lock:
            room = self._rooms.get(client.match_id)
            if room and client in room:
                room.remove(client)
                if not room:
                    self._rooms.pop(client.match_id, None)
        try:
            client.outbound.put_nowait(None)
        except asyncio.QueueFull:
            pass
        if client.sender_task and not client.sender_task.done():
            client.sender_task.cancel()
            try:
                await client.sender_task
            except asyncio.CancelledError:
                pass

    async def broadcast_ball(self, match_id: str, payload: dict) -> None:
        """Broadcast a newly committed ball delivery in real time."""
        if self._redis_client is not None:
            try:
                receivers = await self._redis_client.publish(f"krikbuzz:match:{match_id}", json.dumps(payload))
                if receivers == 0:
                    # Fallback if listener is momentarily reconnecting; client seq dedup prevents duplicates
                    await self._fanout_ball_local(match_id, payload)
                return
            except Exception as exc:
                logger.warning("Redis publish failed (%s); falling back to local fan-out.", exc)
        await self._fanout_ball_local(match_id, payload)

    async def _fanout_ball_local(self, match_id: str, payload: dict) -> None:
        seq = int(payload.get("seq", 0))
        lock = self._get_lock(match_id)
        stale: List[ClientConnection] = []
        async with lock:
            clients = list(self._rooms.get(match_id, ()))
            for client in clients:
                if client.closed:
                    stale.append(client)
                    continue
                if client.replaying:
                    client.pending_balls.append(payload)
                elif seq > client.last_sent_seq:
                    client.last_sent_seq = seq
                    client.enqueue_json(payload)
        for client in stale:
            await self.disconnect(client)

    async def broadcast_event(self, match_id: str, payload: dict) -> None:
        """Broadcast non-ball events (chat, commentary_update, leaderboard, match_reset)."""
        if self._redis_client is not None:
            try:
                receivers = await self._redis_client.publish(f"krikbuzz:match:{match_id}", json.dumps(payload))
                if receivers == 0:
                    await self._fanout_event_local(match_id, payload)
                return
            except Exception as exc:
                logger.warning("Redis publish failed (%s); falling back to local fan-out.", exc)
        await self._fanout_event_local(match_id, payload)

    async def _fanout_event_local(self, match_id: str, payload: dict) -> None:
        lock = self._get_lock(match_id)
        stale: List[ClientConnection] = []
        async with lock:
            clients = list(self._rooms.get(match_id, ()))
            for client in clients:
                if client.closed:
                    stale.append(client)
                    continue
                if client.replaying:
                    if len(client.pending_events) < 500:
                        client.pending_events.append(payload)
                else:
                    client.enqueue_json(payload)
        for client in stale:
            await self.disconnect(client)

    def connection_count(self, match_id: str | None = None) -> int:
        if match_id is not None:
            return len(self._rooms.get(match_id, ()))
        return sum(len(room) for room in self._rooms.values())


ws_manager = WebSocketManager()
