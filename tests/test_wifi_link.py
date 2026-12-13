import asyncio
from types import SimpleNamespace

import pytest
from zeroconf import ServiceStateChange
from zeroconf import asyncio as mdns

from dwinui import config
from dwinui import protocol as p
from dwinui import wifi


def test_wifi_display_config(tmp_path):
    conf = tmp_path / "dwinui.conf"
    conf.write_text("[display]\nbackend: wifi\n")
    with pytest.raises(ValueError, match="id is required"):
        config.load(conf)
    conf.write_text("[display]\nbackend: wifi\nid: living_room_display\n")
    assert config.load(conf).display_id == "living_room_display"


def test_discovery_matches_txt_id_and_uses_advertised_port(monkeypatch):
    async def lookup(service_type, name, timeout):
        assert service_type == "_dwin._tcp.local."
        return SimpleNamespace(
            properties={b"dwin_display_id": name.encode()},
            parsed_addresses=lambda version: ["192.0.2.10"],
            port=49152,
        )

    class Zeroconf:
        def __init__(self, *, ip_version):
            self.zeroconf = object()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            pass

        async_get_service_info = staticmethod(lookup)

    class Browser:
        def __init__(self, zeroconf, service_type, *, handlers):
            for name in ("other_display", "living_room_display"):
                handlers[0](zeroconf, service_type, name, ServiceStateChange.Added)

        async def async_cancel(self):
            pass

    monkeypatch.setattr(mdns, "AsyncZeroconf", Zeroconf)
    monkeypatch.setattr(mdns, "AsyncServiceBrowser", Browser)
    assert asyncio.run(wifi.discover_display("living_room_display")) == (["192.0.2.10"], 49152)


def test_tcp_bridge_frames_initial_button_state_and_reconnect(monkeypatch):
    async def run():
        connections = asyncio.Queue()

        def accept(reader, writer):
            connections.put_nowait((reader, writer))

        server = await asyncio.start_server(accept, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        discovered = []

        async def discover(display_id):
            discovered.append(display_id)
            return ["127.0.0.1"], port

        monkeypatch.setattr(wifi, "discover_display", discover)
        link = wifi.WifiLink("living_room_display")
        try:
            for _ in range(2):
                await link.open()
                reader, writer = await asyncio.wait_for(connections.get(), 1)
                try:
                    await link.write(p.handshake())
                    assert await asyncio.wait_for(reader.readexactly(len(p.handshake())), 1) == p.handshake()

                    writer.write(p.frame(bytes.fromhex("ee0200")) + b"\xaa\x00O")
                    await writer.drain()
                    writer.write(b"K" + p.TAIL + p.frame(bytes.fromhex("ee01ff"))
                                 + p.frame(bytes.fromhex("ee0201")) + p.frame(bytes.fromhex("ee0200")))
                    await writer.drain()
                    assert await asyncio.wait_for(link.frames.get(), 1) == b"\x00OK"
                    assert await asyncio.wait_for(link.inputs.get(), 1) == p.Rotate(-1)
                    assert await asyncio.wait_for(link.inputs.get(), 1) == p.Button(True)
                    assert await asyncio.wait_for(link.inputs.get(), 1) == p.Button(False)

                    await link.buzzer_volume()
                    request = p.bridge_volume()
                    assert await asyncio.wait_for(reader.readexactly(len(request)), 1) == request
                    await link.buzzer_volume(0)
                    request = p.bridge_volume(0)
                    assert await asyncio.wait_for(reader.readexactly(len(request)), 1) == request
                    writer.write(p.frame(bytes.fromhex("ee1100")))
                    await writer.drain()
                    assert p.parse_bridge_volume(await asyncio.wait_for(link.frames.get(), 1)) == 0

                    await link.beep(50)
                    beep = p.bridge_beep(50)
                    assert await asyncio.wait_for(reader.readexactly(len(beep)), 1) == beep
                finally:
                    writer.close()
                    await writer.wait_closed()
                await asyncio.wait_for(link.closed.wait(), 1)
                await link.close()
            assert discovered == ["living_room_display"] * 2
        finally:
            await link.close()
            server.close()
            await server.wait_closed()

    asyncio.run(asyncio.wait_for(run(), 8))
