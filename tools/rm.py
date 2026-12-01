"""Delete files matching a path or glob."""
import glob
import os
import git
from tools.safe import is_path_safe

def rm(path):
    """Delete matching files and commit the deletion."""
    if not is_path_safe(path):
        return "Invalid path"

    files = []

    for name in glob.glob(path):
        if not is_path_safe(name):
            return "Invalid path"
        if os.path.isfile(name):
            files.append(name)

    if not files:
        return "No matching files"

    repo = git.Repo(".")
    untracked = repo.untracked_files
    tracked = []

    for name in files:
        name = os.path.normpath(name)
        if name not in untracked and not repo.ignored(name):
            tracked.append(name)

    if tracked:
        repo.index.remove(tracked)

    for name in files:
        os.remove(name)

    repo.index.commit("[docchat] rm " + path)

    return "Removed " + ", ".join(files)