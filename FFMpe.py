import asyncio


VOICE_EXTENSION = ".ogg"
VIDEO_EXTENSION = ".mp4"


async def _run_ffmpeg(args: list[str]) -> None:
    process = await asyncio.create_subprocess_exec(
        *args,
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.DEVNULL,
    )
    await process.communicate()


async def to_voice(input_path: str, output_path: str) -> None:
    await _run_ffmpeg(
        [
            "ffmpeg",
            "-i", input_path,
            "-vn",
            "-c:a", "libopus",
            "-f", "ogg",
            output_path,
        ]
    )


async def to_video_note(input_path: str, output_path: str) -> None:
    await _run_ffmpeg(
        [
            "ffmpeg",
            "-i", input_path,
            "-vf", "crop=min(iw\\,ih):min(iw\\,ih),scale=640:640",
            "-c:v", "libx264",
            "-t", "60",
            "-f", "mp4",
            output_path,
        ]
    )


async def to_animation(input_path: str, output_path: str) -> None:
    await _run_ffmpeg(
        [
            "ffmpeg",
            "-i", input_path,
            "-c:v", "libx264",
            "-an",
            "-f", "mp4",
            output_path,
        ]
    )
