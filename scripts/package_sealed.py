#!/usr/bin/env python3
"""Build and verify a Linux Agents archive with the release neoc CLI."""

import argparse
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

from package_release import package

SOURCE = Path(__file__).resolve().parents[1] / "app"
TARGET = "linux_x64"


def seal(tag: str, output: Path, neoc: str) -> Path:
    with tempfile.TemporaryDirectory(prefix="agents-release-") as scratch:
        root = Path(scratch)
        project = root / "project"
        project.mkdir()
        source = package(SOURCE, tag, root)
        with tarfile.open(source) as archive:
            members = [entry.name for entry in archive if entry.isfile()]
            for name in members:
                target = project / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(name).read())
        config = (SOURCE / "loom.config.luau").read_text(encoding="utf-8")
        package_line, separator, rest = config.partition("    neoc = {")
        if not separator or "package =" not in package_line:
            raise ValueError("The Agents loom config is missing its package or runtime settings.")
        version = tag[1:]
        (project / "loom.config.luau").write_text(
            'return {\n    package = { name = "agents", version = "' + version + '" },\n'
            + separator + rest, encoding="utf-8",
        )
        subprocess.run(
            [neoc, "build", "--project", str(project), "--target", TARGET, "--out", str(root)],
            check=True,
        )
        artifact = root / f"agents-{version}-{TARGET}.app.ntar"
        with tarfile.open(artifact) as archive:
            for name in members:
                entry = archive.extractfile(name)
                if entry is None or entry.read() != (project / name).read_bytes():
                    raise ValueError(f"The sealed Agents archive changed {name}.")
        output.mkdir(parents=True, exist_ok=True)
        return Path(shutil.copyfile(artifact, output / artifact.name)).resolve()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("output", type=Path)
    parser.add_argument("--neoc", default="neoc")
    args = parser.parse_args()
    try:
        print(seal(args.tag, args.output, args.neoc))
    except (KeyError, OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
