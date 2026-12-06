from asyncio import (
    Lock,
    Queue,
    Semaphore,
    TimeoutError,
    create_subprocess_exec,
    create_task,
    get_running_loop,
    wait_for,
)
from contextlib import suppress
from subprocess import PIPE, CalledProcessError

from Reply import DOWN, FLIP, LEFT, RIGHT, SIDE, UP

POS = {
    (UP, False): "y=0",
    (DOWN, False): "y=ih-oh",
    (UP, True): "x=iw-ow",
    (DOWN, True): "x=0",
}
TURN = {
    (RIGHT, False): "transpose=1",
    (LEFT, False): "transpose=2",
    (RIGHT, True): "transpose=2",
    (LEFT, True): "transpose=1",
}

IDLE_TIMEOUT = 300

_queues: dict[int, Queue] = {}
_workers: dict[int, object] = {}
_locks: dict[int, Lock] = {}
_global_limit = Semaphore(3)


def _get_lock(chat_id: int) -> Lock:
    if chat_id not in _locks:
        _locks[chat_id] = Lock()
    return _locks[chat_id]


def _get_queue(chat_id: int) -> Queue:
    if chat_id not in _queues:
        _queues[chat_id] = Queue()
    return _queues[chat_id]


async def _run_ffmpeg(path, ext, *args):
    src = path.with_suffix("")
    path.replace(src)
    out = path.with_suffix(ext)
    proc = None
    try:
        proc = await create_subprocess_exec(
            "ffmpeg", "-y", "-i", str(src), *args, str(out), stderr=PIPE
        )
        _, err = await proc.communicate()
        if proc.returncode:
            raise CalledProcessError(
                proc.returncode, "ffmpeg", stderr=err.decode(errors="replace")
            )
        return out
    finally:
        if proc is not None and proc.returncode is None:
            with suppress(ProcessLookupError):
                proc.kill()
            await proc.wait()
        src.unlink(missing_ok=True)
        if proc is None or proc.returncode:
            out.unlink(missing_ok=True)


async def run_ffmpeg(chat_id, path, ext, *args):
    loop = get_running_loop()
    future = loop.create_future()
    lock = _get_lock(chat_id)
    async with lock:
        worker = _workers.get(chat_id)
        if worker is None or worker.done():
            _workers[chat_id] = create_task(_worker(chat_id))
        await _get_queue(chat_id).put((future, path, ext, args))
    return await future


async def _worker(chat_id: int):
    queue = _get_queue(chat_id)
    while True:
        try:
            future, path, ext, args = await wait_for(queue.get(), IDLE_TIMEOUT)
        except TimeoutError:
            lock = _get_lock(chat_id)
            async with lock:
                if queue.empty():
                    _workers.pop(chat_id, None)
                    _queues.pop(chat_id, None)
                    return
            continue
        try:
            async with _global_limit:
                result = await _run_ffmpeg(path, ext, *args)
        except Exception as exc:
            if not future.done():
                future.set_exception(exc)
        else:
            if not future.done():
                future.set_result(result)
        finally:
            queue.task_done()


def stop_worker(chat_id: int):
    worker = _workers.pop(chat_id, None)
    if worker is not None:
        worker.cancel()
    _queues.pop(chat_id, None)
    _locks.pop(chat_id, None)


def build_transforms(on, side=False):
    flip = FLIP in on
    turns = [
        TURN[t, flip]
        for t in (RIGHT, LEFT)
        if t in on
        for _ in range(3 if side else 1)
    ]
    if side and not turns:
        turns = [TURN[RIGHT, flip]] * 3
    return (["hflip"] if flip else []) + turns


async def convert_to_voice(chat_id, path):
    return await run_ffmpeg(
        chat_id, path, ".ogg", "-vn", "-c:a", "libopus", "-f", "ogg"
    )


async def convert_to_note(chat_id, path, on=(), mute=False):
    s = r"min(iw\,ih)"
    pos = "".join(f":{POS[t, SIDE in on]}" for t in (UP, DOWN) if t in on)
    parts = [f"crop={s}:{s}{pos}", "scale=640:640", "setsar=1"] + build_transforms(on)
    opts = ("-an",) if mute else ()
    return await run_ffmpeg(
        chat_id,
        path,
        ".mp4",
        "-t",
        "60",
        "-vf",
        ",".join(parts),
        *opts,
        "-c:v",
        "libx264",
        "-f",
        "mp4",
    )


async def convert_to_anim(chat_id, path, on=(), ratio=""):
    vf = build_transforms(on, SIDE in on)
    if ratio == "16:9":
        pos = "".join(f":{POS[t, False]}" for t in (UP, DOWN) if t in on)
        vf = [f"crop=iw:iw*9/16{pos}"] + vf
    elif ratio == "9:16":
        vf = ["crop=ih*9/16:ih"] + vf
    vf_str = ",".join(vf)
    opts = ("-vf", vf_str) if vf_str else ()
    return await run_ffmpeg(
        chat_id, path, ".mp4", "-an", *opts, "-c:v", "libx264", "-f", "mp4"
    )
