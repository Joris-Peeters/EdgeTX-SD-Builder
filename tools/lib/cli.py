"""Command-line plumbing shared by the tools: argument parsing, errors, and asking the user."""
import argparse
import sys

from .config import BuildError, choices


def parser(doc):
    return argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)


def run(command, parser):
    """Run command(args): errors are printed as one line instead of a traceback. Returns the exit code."""
    try:
        command(parser.parse_args())
    except BuildError as e:
        print(f"error: {e}", file=sys.stderr)
        return 1
    except (KeyboardInterrupt, EOFError):
        print()
        return 1
    return 0


def get(given, question, default=None, valid=None):
    """The argument if it was given (checked against valid), otherwise ask until the answer is valid.

    Valid values are shown as a numbered list; the answer can be the number or the value itself.
    """
    if given is not None:
        if valid is not None and given not in valid:
            raise BuildError(f"unknown {question} '{given}'. Available: {choices(valid)}")
        return given
    options = sorted(valid) if valid is not None else []
    for number, option in enumerate(options, 1):
        print(f"  {number:2}. {option}")
    while True:
        answer = input(f"{question} [{default}]: " if default else f"{question}: ").strip() or default
        if answer and answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]
        if answer and (valid is None or answer in valid):
            return answer
        if answer:
            print(f"  '{answer}' is not one of the options")


def confirm(question):
    return input(f"{question} [y/N]: ").strip().lower() in ("y", "yes")
