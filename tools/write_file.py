"""Write one file and commit the change."""
from tools.write_files import write_files

def write_file(path, contents, commit_message):
    """Write one file and return its doctest report if it is Python."""
    file = {
        "path": path,
        "contents": contents,
    }

    return write_files([file], commit_message)