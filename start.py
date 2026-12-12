"""Friendly first run. There are no network calls unless explicitly requested."""
import os
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parent


def launch(*args, python=sys.executable, env=None):
    return subprocess.call([str(python), "-m", *args], cwd=BASE, env=env)


def main():
    if os.name != "posix" or sys.version_info < (3, 10):
        print("Use Python 3.10+ on macOS, Linux or Windows through WSL.")
        return 1
    print("Icarus · research assistant\n")
    print("1   Read the saved example (offline)")
    print("2   Run the engineering tests (offline)")
    print("3   Research one new opportunity with your OpenAI API account (metered)")
    pick = input("\nSelect 1, 2 or 3 [1] ").strip()
    if pick in ("", "1"):
        return launch("icarus", "demo")
    if pick == "2":
        return launch("unittest", "discover", "-s", "tests", "-v")
    if pick != "3" or not sys.stdin.isatty():
        print("No action taken. Live mode requires an interactive terminal.")
        return 1
    print("\nUse your own OpenAI project. Review billing and its hard limit before proceeding.")
    print("This will install the official SDK in a private .venv folder if missing,")
    profile = BASE / "private" / "profile.json"
    options = []
    if profile.is_file():
        print("Using private/profile.json. The public question goes to web research.")
        print("Decision context also goes to OpenAI in a separate request without web search.")
        options = ["--profile", str(profile)]
    else:
        print("Using the default community library research question.")
    print("At most two model requests, five web tool calls and 3,000 output tokens per request.")
    print("These are usage limits. Input and search tokens also cost money.")
    print("You are approving only this API run. No messages, ads or purchases.")
    if input("Type RUN to continue, or press Enter to cancel: ").strip() != "RUN":
        return 0
    from getpass import getpass, GetPassWarning
    import warnings
    warnings.simplefilter("error", GetPassWarning)
    env = os.environ.copy()
    # Never silently inherit another person's API, project or organization.
    for name in tuple(env):
        if name.startswith("OPENAI_"):
            del env[name]
    python = BASE / ".venv" / "bin" / "python"
    if not python.exists() and launch("venv", ".venv", env=env):
        return 1
    if not (BASE / ".venv" / ".sdk-installed").is_file():
        if launch("pip", "install", "-r", "requirements.txt", python=python, env=env):
            return 1
        (BASE / ".venv" / ".sdk-installed").touch()
    print("Use a key for your own project. It stays out of your files and shell history.")
    try:
        key = getpass("OpenAI API key (hidden, Enter cancels): ").strip()
    except GetPassWarning:
        print("Hidden input unavailable. Cancelled.")
        return 1
    if not key:
        return 0
    env["OPENAI_API_KEY"] = key
    return launch("icarus", "discover", "--live", "--allow-calls", "2", *options, python=python, env=env)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        sys.exit(1)
