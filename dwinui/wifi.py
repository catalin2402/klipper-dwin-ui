"""Discover and connect to an ESPHome DWIN bridge over TCP."""

from __future__ import annotations

import asyncio
import logging
from contextlib import suppress

from . import protocol as p
from .link import Link, LinkClosed

log = logging.getLogger(__name__)
SERVICE_TYPE = "_dwin._tcp.local."
DISPLAY_ID_KEY = b"dwin_display_id"


async def discover_display(display_id: str) -> tuple[list[str], int]:
    from zeroconf import IPVersion, ServiceStateChange
    from zeroconf.asyncio import AsyncServiceBrowser, AsyncZeroconf

    names: asyncio.Queue[str] = asyncio.Queue()
    pending: set[str] = set()

    def on_service(zeroconf, service_type, name, state_change) -> None:
        if state_change is not ServiceStateChange.Removed and name not in pending:
            pending.add(name)
            names.put_nowait(name)

    async with AsyncZeroconf(ip_version=IPVersion.V4Only) as mdns:
        browser = AsyncServiceBrowser(mdns.zeroconf, SERVICE_TYPE, handlers=[on_service])
        try:
            async with asyncio.timeout(5):
                while True:
                    name = await names.get()
                    pending.remove(name)
                    info = await mdns.async_get_service_info(SERVICE_TYPE, name, timeout=1000)
                    if info is None or info.properties.get(DISPLAY_ID_KEY) != display_id.encode():
                        continue
                    addresses = info.parsed_addresses(IPVersion.V4Only)
                    if addresses and info.port:
                        return addresses, info.port
        finally:
            await browser.async_cancel()


class WifiLink(Link):
    """The USB bridge framing protocol carried by an asyncio TCP stream."""

    supports_buzzer_volume = True

    def __init__(self, display_id: str) -> None:
        super().__init__()
        self.display_id = display_id
        self._writer: asyncio.StreamWriter | None = None
        self._reader_task: asyncio.Task[None] | None = None

    async def open(self) -> None:
        try:
            addresses, port = await discover_display(self.display_id)
        except TimeoutError as e:
            raise LinkClosed(f"no mDNS display with ID {self.display_id!r} ({SERVICE_TYPE})") from e
        except OSError as e:
            raise LinkClosed(f"mDNS discovery failed: {e}") from e

        for address in addresses:
            try:
                reader, writer = await asyncio.wait_for(asyncio.open_connection(address, port), 3)
            except (OSError, TimeoutError) as e:
                log.debug("cannot connect to %s:%d: %s", address, port, e)
                continue
            log.info("connected to Wi-Fi display %r at %s:%d", self.display_id, address, port)
            self.closed.clear()
            self._writer = writer
            self._reader_task = asyncio.create_task(self._read(reader))
            return
        raise LinkClosed(f"cannot connect to Wi-Fi display {self.display_id!r} at {addresses}:{port}")

    async def _read(self, reader: asyncio.StreamReader) -> None:
        parser = p.FrameParser()
        button_down = False
        try:
            while data := await reader.read(4096):
                for payload in parser.feed(data):
                    event = p.parse_input(payload)
                    if isinstance(event, p.Button):
                        # The ESPHome bridge sends the current state on connect.
                        # A released button at that point is not a menu click.
                        if event.pressed == button_down:
                            continue
                        button_down = event.pressed
                    self._dispatch(payload)
        except OSError as e:
            log.warning("Wi-Fi display read failed: %s", e)
        finally:
            self.closed.set()

    async def write(self, data: bytes) -> None:
        writer = self._writer
        if self.closed.is_set() or writer is None or writer.is_closing():
            raise LinkClosed("Wi-Fi display link closed")
        try:
            writer.write(data)
            await asyncio.wait_for(writer.drain(), 5)
        except (OSError, TimeoutError) as e:
            self.closed.set()
            raise LinkClosed(f"Wi-Fi display write failed: {e}") from e
        self.bytes_written += len(data)

    async def beep(self, ms: int) -> None:
        await self.write(p.bridge_beep(ms))

    async def buzzer_volume(self, percent: int | None = None) -> None:
        await self.write(p.bridge_volume(percent))

    async def close(self) -> None:
        self.closed.set()
        if self._reader_task is not None:
            self._reader_task.cancel()
            await asyncio.gather(self._reader_task, return_exceptions=True)
            self._reader_task = None
        writer, self._writer = self._writer, None
        if writer is not None:
            writer.close()
            with suppress(OSError, TimeoutError):
                await asyncio.wait_for(writer.wait_closed(), 1)
        for queue in (self.frames, self.inputs):
            while not queue.empty():
                queue.get_nowait()
