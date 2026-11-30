"""Register an existing browser-created GPU runtime for the Windows WSL CLI."""

import argparse
from pathlib import Path
from urllib.parse import urlsplit

from google.auth.exceptions import GoogleAuthError
from requests import RequestException

from colab_cli.auth import AuthProvider, get_credentials
from colab_cli.client import Client, ColabRequestError, Prod
from colab_cli.state import SessionState, StateStore
from colab_cli.utils import get_status_code


def register(store: StateStore, session: SessionState) -> None:
    # Use Colab CLI's file lock for both the name check and the write.
    with store._lock_exclusive() as file:
        sessions = store._load_raw(file)
        existing = sessions.get(session.name)
        if existing is not None:
            if existing.endpoint != session.endpoint:
                raise ValueError(f"Session name {session.name!r} is already registered. Choose a new name.")
            return

        for existing in sessions.values():
            if existing.endpoint == session.endpoint:
                raise ValueError(f"This runtime is already registered as {existing.name!r}. Use that name.")

        sessions[session.name] = session
        store._save_raw(file, sessions)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="colab-wsl attach",
        description="Register a dedicated GPU runtime you connected to in the Colab browser.",
    )
    parser.add_argument("-s", "--session", required=True, help="local name for this runtime")
    parser.add_argument("--gpu", required=True, choices=("L4", "A100", "G4"))
    parser.add_argument("--endpoint", help="exact endpoint shown by colab-wsl sessions")
    parser.add_argument("--config", type=Path, help="WSL path for a separate CLI session file")
    args = parser.parse_args()

    try:
        client = Client(Prod(), get_credentials(provider=AuthProvider.ADC))
        assignments = client.list_assignments()
    except ColabRequestError as error:
        parser.exit(1, f"Could not list Colab runtimes (HTTP {get_status_code(error)}).\n")
    except (GoogleAuthError, RequestException):
        parser.exit(1, "Could not list Colab runtimes. Check colab-wsl usage and the ADC login.\n")

    if args.endpoint:
        assignments = [item for item in assignments if item.endpoint == args.endpoint]
    if not assignments:
        parser.error("No matching active runtime. Check the browser connection and Google account.")
    if len(assignments) != 1:
        parser.error("Multiple runtimes are active. Use colab-wsl sessions and specify --endpoint.")

    assignment = assignments[0]
    if assignment.variant.name != "GPU" or assignment.accelerator.value != args.gpu:
        parser.error(f"Requested {args.gpu}, but Colab assigned {assignment.accelerator.value}.")

    proxy = assignment.runtime_proxy_info
    if urlsplit(proxy.url).scheme != "https" or not proxy.token:
        parser.error("Colab did not return a usable runtime connection.")

    state = SessionState(
        name=args.session,
        token=proxy.token,
        url=proxy.url,
        endpoint=assignment.endpoint,
        token_expires_at=proxy.expires_at(),
        variant=assignment.variant.name,
        accelerator=assignment.accelerator.value,
        machine_shape=assignment.machine_shape.name,
    )
    config = str(args.config.expanduser().resolve()) if args.config else None
    try:
        register(StateStore(config), state)
    except ValueError as error:
        parser.error(str(error))
    except OSError:
        parser.exit(1, "Could not write the CLI session file. Check the WSL path and permissions.\n")
    print(f"[colab-wsl] Attached {args.gpu} as {args.session!r}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
