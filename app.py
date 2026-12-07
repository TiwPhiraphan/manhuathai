import sys

if __name__ == '__main__':
    print("\033]0;Manhuathai Offline Reader\007", end="")
    from modules.bootstrap import ClientSetupError, ensure_client_application

    try:
        ensure_client_application()
    except ClientSetupError as error:
        print(f"Could not prepare the client application: {error}", file=sys.stderr)
        raise SystemExit(1) from error

    from modules.ui import menu

    menu()
