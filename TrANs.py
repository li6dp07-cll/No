import os

BASE_DIR = "downloads"


def user_dir(user_id: int, temp_id: int) -> str:
    path = os.path.join(BASE_DIR, str(user_id), str(temp_id))
    os.makedirs(path, exist_ok=True)
    return path


def _try_rmdir(path: str) -> None:
    try:
        os.rmdir(path)
    except OSError:
        pass


def cleanup(user_id: int, temp_id: int) -> None:
    process_path = os.path.join(BASE_DIR, str(user_id), str(temp_id))
    user_path = os.path.join(BASE_DIR, str(user_id))
    if os.path.isdir(process_path):
        for filename in os.listdir(process_path):
            try:
                os.remove(os.path.join(process_path, filename))
            except OSError:
                pass
    _try_rmdir(process_path)
    _try_rmdir(user_path)
    _try_rmdir(BASE_DIR)
