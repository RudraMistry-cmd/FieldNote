"""Operator commands for creating, exporting and restoring private workspaces."""

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import NamedTemporaryFile

from app.core.shared import WORKSPACE_MARKER, WORKSPACE_NAME


def initialize(name: str, directory: Path) -> None:
    if not WORKSPACE_NAME.fullmatch(name) or not directory.is_absolute():
        raise ValueError("Use a valid workspace name and an absolute directory.")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if directory.is_symlink() or any(directory.iterdir()):
        raise ValueError("Initialize an empty, dedicated directory.")
    (directory / WORKSPACE_MARKER).write_text(name + "\n", encoding="ascii")


def _name(directory: Path) -> str:
    marker = directory / WORKSPACE_MARKER
    if not marker.is_file() or marker.is_symlink():
        raise ValueError("The directory has no valid workspace marker.")
    name = marker.read_text(encoding="ascii").strip()
    if not WORKSPACE_NAME.fullmatch(name):
        raise ValueError("The workspace marker is invalid.")
    return name


def _copy(source: Path, destination: Path) -> None:
    if not source.is_file() or source.is_symlink() or destination.exists() or destination.is_symlink():
        raise ValueError("Use a SQLite input and a new destination outside the source workspace.")
    mode = source.resolve().as_uri() + "?mode=ro"
    with NamedTemporaryFile(dir=destination.parent, suffix=".sqlite3", delete=False) as temp:
        intermediate = Path(temp.name)
    try:
        with closing(sqlite3.connect(mode, uri=True)) as origin, closing(sqlite3.connect(intermediate)) as target:
            origin.backup(target)
            if target.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                raise ValueError("SQLite integrity checks failed.")
            if target.execute("PRAGMA foreign_key_check").fetchone() is not None:
                raise ValueError("SQLite foreign key checks failed.")
            expected = target.execute("SELECT 1 FROM sqlite_master WHERE name='research_jobs' AND type='table'").fetchone()
            if not expected:
                raise ValueError("The file is not a FieldNote workspace.")
        # Create the verified output atomically and never overwrite an existing file.
        os.link(intermediate, destination)
    finally:
        intermediate.unlink(missing_ok=True)


def _checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def export_workspace(directory: Path, destination: Path) -> None:
    name = _name(directory)
    manifest = destination.with_suffix(destination.suffix + ".json")
    if manifest.exists() or manifest.is_symlink():
        raise ValueError("Choose a new export path.")
    _copy(directory / "workspace.sqlite3", destination)
    with manifest.open("x", encoding="utf-8") as stream:
        json.dump({"workspace": name, "sha256": _checksum(destination)}, stream)


def restore_workspace(source: Path, directory: Path, *, import_local: bool = False) -> None:
    name = _name(directory)
    if set(directory.iterdir()) != {directory / WORKSPACE_MARKER}:
        raise ValueError("Restore into an unused and initialized workspace directory.")
    if not import_local:
        manifest = json.loads(source.with_suffix(source.suffix + ".json").read_text(encoding="utf-8"))
        if manifest != {"workspace": name, "sha256": _checksum(source)}:
            raise ValueError("The backup checksum or workspace name does not match.")
    _copy(source, directory / "workspace.sqlite3")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    init = commands.add_parser("init")
    init.add_argument("name")
    init.add_argument("directory", type=Path)
    export = commands.add_parser("export")
    export.add_argument("directory", type=Path)
    export.add_argument("destination", type=Path)
    restore = commands.add_parser("restore")
    restore.add_argument("source", type=Path)
    restore.add_argument("directory", type=Path)
    restore.add_argument("--import-local", action="store_true", help="Explicitly import a private local SQLite file.")
    args = parser.parse_args()
    try:
        if args.operation == "init":
            initialize(args.name, args.directory)
        elif args.operation == "export":
            export_workspace(args.directory, args.destination)
        else:
            restore_workspace(args.source, args.directory, import_local=args.import_local)
    except (OSError, sqlite3.Error, ValueError):
        parser.exit(1, "Workspace operation refused. Verify file permissions, workspace identity, and database integrity.\n")


if __name__ == "__main__":
    main()
