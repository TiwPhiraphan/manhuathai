import shutil


RED = "\033[31m"
GRAY = "\033[90m"
RESET = "\033[0m"


def log_error(message: str) -> None:
    terminal = shutil.get_terminal_size(fallback=(80, 24))
    max_message_length = terminal.columns - 3
    display_message = (
        message
        if len(message) <= max_message_length
        else message[:max_message_length - 3] + '...'
    )
    print(f"{GRAY}│{RESET}")
    print(f"{RED}■{RESET}  {RED}{display_message}{RESET}")


def log_status(message: str) -> None:
    print(f"{GRAY}│{RESET}  {message}", flush=True)
