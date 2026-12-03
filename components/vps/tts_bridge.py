"""Loopback HTTP bridge for GPT-SoVITS synthesis and optional Edge TTS fallback."""

import asyncio
from contextlib import suppress
import json
import logging
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

import aiohttp
from aiohttp import web
import edge_tts


LOG = logging.getLogger("tts-bridge")
MAX_AUDIO_BYTES = 32 * 1024 * 1024
URL = re.compile(r"https?://\S+")
MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
CODE_BLOCK = re.compile(r"\x60\x60\x60.*?\x60\x60\x60", re.S)
INLINE_MD = re.compile(r"[*_~\x60#>]+")
KANA = re.compile(r"[\u3040-\u30ff]")
CJK = re.compile(r"[\u4e00-\u9fff]")


def prepare_text(text: str) -> str:
    text = CODE_BLOCK.sub(" ", text)
    text = MD_LINK.sub(r"\1", text)
    text = INLINE_MD.sub("", URL.sub("", text))
    return " ".join(text.replace("\n", "，").split())[:400]


def detect_language(text: str) -> str:
    kana = len(KANA.findall(text))
    cjk = len(CJK.findall(text))
    return "ja" if kana >= 3 and kana >= (kana + cjk) * 0.15 else "zh"


async def encode_opus(audio: bytes) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
        "-i", "pipe:0", "-c:a", "libopus", "-b:a", "48k", "-vbr", "on",
        "-ar", "48000", "-ac", "1", "-af", "apad=pad_dur=0.25",
        "-f", "ogg", "pipe:1",
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        async with asyncio.timeout(10):
            output, _ = await proc.communicate(audio)
    finally:
        if proc.returncode is None:
            with suppress(ProcessLookupError):
                proc.kill()
            await proc.communicate()
    if proc.returncode != 0 or not output.startswith(b"OggS"):
        raise RuntimeError("Could not encode Ogg Opus")
    return output


class Bridge:
    def __init__(self) -> None:
        self.base_url = os.environ.get("TTS_BACKEND_URL", "").rstrip("/")
        profile_file = os.environ.get("TTS_PROFILE_FILE")
        self.profiles = json.loads(Path(profile_file).read_text(encoding="utf-8")) if profile_file else {}
        if bool(self.base_url) != bool(self.profiles):
            raise ValueError("Set TTS_BACKEND_URL and TTS_PROFILE_FILE together.")
        if self.base_url:
            endpoint = urlsplit(self.base_url)
            if endpoint.scheme not in {"http", "https"} or not endpoint.hostname or endpoint.username:
                raise ValueError("TTS_BACKEND_URL must be an HTTP(S) URL without embedded credentials.")
            if not isinstance(self.profiles, dict) or any(
                lang not in {"zh", "ja"} or not isinstance(profile, dict)
                or not isinstance(profile.get("request"), dict)
                for lang, profile in self.profiles.items()
            ):
                raise ValueError("Profiles must contain zh/ja entries with request objects.")

        self.edge_enabled = os.environ.get("TTS_ENABLE_EDGE_FALLBACK") == "1"
        self.edge_voices = {
            "zh": os.environ.get("TTS_EDGE_VOICE_ZH", "zh-CN-XiaoxiaoNeural"),
            "ja": os.environ.get("TTS_EDGE_VOICE_JA", "ja-JP-NanamiNeural"),
        }
        self.gpu_lock = asyncio.Lock()
        self.active_weights: str | None = None
        self.offline_until = 0.0
        self.last_backend = "none"
        self.last_latency_ms = 0
        self.session: aiohttp.ClientSession | None = None

    async def resources(self, _app: web.Application):
        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(force_close=True)) as session:
            self.session = session
            yield
            self.session = None

    async def synth_local(self, text: str, language: str) -> bytes:
        profile = self.profiles[language]
        weights = profile.get("weights_path")
        params = {
            **profile["request"],
            "text": text, "text_lang": f"all_{language}",
            "media_type": "wav", "streaming_mode": False,
        }
        timeout = aiohttp.ClientTimeout(total=33, connect=6.5)
        assert self.session is not None
        async with asyncio.timeout(33), self.gpu_lock:
            if weights and weights != self.active_weights:
                async with self.session.get(
                    f"{self.base_url}/set_sovits_weights", params={"weights_path": weights},
                    timeout=timeout, allow_redirects=False,
                ) as response:
                    response.raise_for_status()
                    if response.status != 200:
                        raise RuntimeError("Local weights could not be selected")
                self.active_weights = weights
            async with self.session.post(
                f"{self.base_url}/tts", json=params, timeout=timeout, allow_redirects=False,
            ) as response:
                response.raise_for_status()
                if response.status != 200:
                    raise RuntimeError("Local synthesizer returned an unexpected status")
                audio = bytearray()
                async for chunk in response.content.iter_chunked(65536):
                    audio.extend(chunk)
                    if len(audio) > MAX_AUDIO_BYTES:
                        raise RuntimeError("Local synthesizer returned too much audio")
                if not audio:
                    raise RuntimeError("Local synthesizer returned no audio")
                return bytes(audio)

    async def synth_edge(self, text: str, language: str) -> bytes:
        audio = bytearray()
        async with asyncio.timeout(20):
            communicate = edge_tts.Communicate(text=text, voice=self.edge_voices[language])
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio.extend(chunk["data"])
                    if len(audio) > MAX_AUDIO_BYTES:
                        raise RuntimeError("Edge TTS returned too much audio")
        return bytes(audio)

    async def health(self, _request: web.Request) -> web.Response:
        return web.json_response({
            "status": "ok", "local_configured": bool(self.profiles),
            "edge_fallback_enabled": self.edge_enabled, "last_backend": self.last_backend,
            "last_latency_ms": self.last_latency_ms,
        })

    async def speech(self, request: web.Request) -> web.Response:
        started = time.monotonic()
        try:
            body = await request.json()
        except (ValueError, UnicodeError):
            return web.json_response({"error": {"message": "Invalid JSON"}}, status=400)
        if not isinstance(body, dict) or not isinstance(body.get("input"), str):
            return web.json_response({"error": {"message": "Expected string input"}}, status=400)
        text = prepare_text(body["input"])
        if not text:
            return web.json_response({"error": {"message": "Empty input"}}, status=400)

        language = detect_language(text)
        audio = None
        backend = "local"
        force_fallback = body.get("force_fallback") is True or request.query.get("fallback") == "1"
        if language in self.profiles and time.monotonic() >= self.offline_until and not force_fallback:
            try:
                audio = await self.synth_local(text, language)
            except Exception as exc:
                self.active_weights = None
                if isinstance(exc, (aiohttp.ClientConnectionError, TimeoutError, OSError)):
                    self.offline_until = time.monotonic() + 20
                LOG.warning("Local synthesis failed, error_type=%s", type(exc).__name__)
        if audio is None and self.edge_enabled:
            backend = "edge"
            try:
                audio = await self.synth_edge(text, language)
            except Exception as exc:
                LOG.warning("Edge synthesis failed, error_type=%s", type(exc).__name__)
        if not audio:
            return web.json_response({"error": {"message": "No TTS backend available"}}, status=503)

        try:
            payload = await encode_opus(audio)
        except (RuntimeError, OSError, TimeoutError) as exc:
            LOG.warning("Audio encoding failed, error_type=%s", type(exc).__name__)
            return web.json_response({"error": {"message": "Audio encoding failed"}}, status=502)
        self.last_backend = backend
        self.last_latency_ms = round((time.monotonic() - started) * 1000)
        return web.Response(body=payload, content_type="audio/ogg", headers={"X-TTS-Backend": backend})


def create_app() -> web.Application:
    app = web.Application(client_max_size=65536)
    bridge = Bridge()
    app.router.add_get("/health", bridge.health)
    app.router.add_post("/v1/audio/speech", bridge.speech)
    app.router.add_post("/audio/speech", bridge.speech)
    app.cleanup_ctx.append(bridge.resources)
    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    web.run_app(create_app(), host=os.environ.get("TTS_BRIDGE_HOST", "127.0.0.1"),
                port=int(os.environ.get("TTS_BRIDGE_PORT", "8087")), access_log=None)
