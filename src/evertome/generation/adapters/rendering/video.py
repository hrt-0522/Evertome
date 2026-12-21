"""動画を選んだ本だけが生成時に FFmpeg を使う。入力はローカルのバイト列に限定。"""

import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from evertome.generation.domain.design import Video

LIMIT = 8 * 1024**2


def frame(position: float) -> bytes:
    """損失曲線と更新点。画面下部は字幕のために空ける。"""
    pixels = bytearray(b"\xf0\xf9\xf7" * 320 * 240)
    for x in range(20, 301):
        y = round(164 - 144 * ((x - 160) / 140) ** 2)
        for row in [164, y - 1, y, y + 1]:
            offset = (row * 320 + x) * 3
            pixels[offset : offset + 3] = b"\x18\x59\x53"
    for dx in range(-7, 8):
        for dy in range(-7, 8):
            if dx * dx + dy * dy <= 49:
                x = round(160 + 140 * position) + dx
                y = round(164 - 144 * position**2) + dy
                offset = (y * 320 + x) * 3
                pixels[offset : offset + 3] = b"\xc2\x41\x0c"
    return bytes(pixels)


def run(args: list[str], data: bytes) -> bytes:
    return subprocess.run(args, input=data, capture_output=True, check=True, timeout=20).stdout


def build_video(assets: Path, spec: Video) -> bytes:
    try:
        if spec.gradient:
            positions = spec.gradient.positions()
            scale = max(map(abs, positions)) or 1
            # シーク可能な出力にして最終フレームの表示時間もヘッダーに含める。
            with TemporaryDirectory() as tmp:
                target = Path(tmp) / "lesson.webm"
                run(
                    [
                        "ffmpeg",
                        "-v",
                        "error",
                        "-f",
                        "rawvideo",
                        "-pix_fmt",
                        "rgb24",
                        "-s",
                        "320x240",
                        "-framerate",
                        "1",
                        "-i",
                        "pipe:0",
                        "-an",
                        "-c:v",
                        "libvpx-vp9",
                        "-threads",
                        "1",
                        "-pix_fmt",
                        "yuv420p",
                        "-fflags",
                        "+bitexact",
                        "-f",
                        "webm",
                        str(target),
                    ],
                    b"".join(frame(x / scale) for x in positions),
                )
                content = target.read_bytes()
        else:
            path = assets / (spec.file or "")
            if assets.is_symlink() or not path.resolve().is_relative_to(assets.resolve()):
                raise ValueError("動画が素材の外を参照")
            if not path.is_file() or path.stat().st_size > LIMIT:
                raise ValueError("動画がない、または8 MiBを超過")
            content = path.read_bytes()
        if (
            len(content) > LIMIT
            or not content.startswith(b"\x1a\x45\xdf\xa3")
            or b"webm" not in content[:128]
        ):
            raise ValueError("8 MiB以内の WebM が必要")
        streams = json.loads(
            run(
                [
                    "ffprobe",
                    "-v",
                    "error",
                    "-protocol_whitelist",
                    "pipe",
                    "-f",
                    "matroska",
                    "-count_packets",
                    "-show_entries",
                    "stream=codec_name,nb_read_packets,width,height",
                    "-of",
                    "json",
                    "pipe:0",
                ],
                content,
            )
        )["streams"]
        videos = [s for s in streams if s["codec_name"] in ("vp8", "vp9")]
        if len(videos) != 1 or any(
            s["codec_name"] not in ("vp8", "vp9", "opus", "vorbis") for s in streams
        ):
            raise ValueError("WebM は VP8/VP9 の映像1本と Opus/Vorbis 音声に対応")
        video = videos[0]
        if not (
            0 < video["width"] <= 1920
            and 0 < video["height"] <= 1080
            and int(video["nb_read_packets"]) > 0
        ):
            raise ValueError("映像が空または解像度が上限を超過")
        return content
    except (OSError, subprocess.SubprocessError, KeyError, TypeError) as exc:
        raise ValueError("動画を作成・検査できません。素材と ffmpeg / ffprobe を確認") from exc
