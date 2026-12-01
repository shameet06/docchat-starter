"""Write several files and commit them together."""
import git
from tools.doctests import doctests
from tools.safe import is_path_safe


def write_files(files, commit_message):
    """Write a batch of files and return the Python doctest reports."""
    if not files:
        return "No files to write"

    # Check every entry before writing the first file.
    for entry in files:
        path = entry["path"]
        if not is_path_safe(path):
            return "Invalid path"
        if not isinstance(entry["contents"], str):
            return "File contents must be text"

    repo = git.Repo(".")
    paths = []

    for entry in files:
        path = entry["path"]
        contents = entry["contents"]

        with open(path, "w", encoding="utf-8") as file:
            file.write(contents)

        paths.append(path)

    repo.index.add(paths)
    repo.index.commit("[docchat] " + commit_message)

    reports = []
    for path in paths:
        if path.endswith(".py"):
            reports.append(path + "\n" + doctests(path))

    if reports:
        return "\n".join(reports)

    return "Wrote " + ", ".join(paths)