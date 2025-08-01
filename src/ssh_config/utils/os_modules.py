import os
from functools import lru_cache

AT_SYMBOL = "@"
TILDE = "~"
SLASH = os.sep
READ_ACCESS = os.R_OK
WRITE_ACCESS = os.W_OK
COLON = os.pathsep
SEPARATOR = (COLON * 2) + AT_SYMBOL  # '::@'


@lru_cache()
def posix_to_string(fp):
    if hasattr(fp, "as_posix") and callable(fp.as_posix):
        fp = fp.as_posix()
    return fp.strip()


def abs_path(fp):
    """Return a stable, normalized absolute path string."""
    fp = normalize_path(fp)
    try:
        # Resolve symlinks and return real path for full consistency
        return os.path.realpath(fp)
    except Exception:
        return os.path.abspath(fp)


def basename(fp):
    """Return the base name of a file path."""
    return os.path.basename(abs_path(fp))


def chmod(fp, mode, **kwargs):
    return os.chmod(abs_path(fp), mode, **kwargs)


def dirname(fp):
    """Return the directory name of a file path."""
    return os.path.dirname(abs_path(fp))


def env_path(key, default=None):
    """Return the value of an environment variable or a default value."""
    return os.environ.get(key, default)


def expanduser(fp="~"):
    """Expand the user directory in a file path."""
    return os.path.expanduser(expandvars(fp))


def expandvars(fp):
    return os.path.expandvars(posix_to_string(fp))


def is_file(fp):
    """Check if the given file path is a file."""
    return os.path.isfile(abs_path(fp))


def is_dir(fp):
    """Check if the given path is a directory."""
    fp = abs_path(fp)
    return os.path.isdir(fp) or fp.endswith(SLASH)


def normalize_path(fp):
    """Normalize a file path by expanding user directory and removing redundant separators."""
    return os.path.normpath(expanduser(fp))


def os_access(fp, mode=None, **kwarg):
    """Check if the given file path has the specified access mode."""
    if not mode:
        mode = READ_ACCESS
    return os.access(abs_path(fp), mode, **kwarg)


def osjoin(fp, /, *paths):
    """Join a file path with additional paths."""
    return os.path.join(fp, *paths)


def path_exists(fp):
    """Check if the given file path exists."""
    return os.path.exists(abs_path(fp))


def get_filesize(fp):
    return os.path.getsize(abs_path(fp))


def cpu_count():
    FALL_BACK = 1

    if hasattr(os, "cpu_count") and callable(os.cpu_count):
        try:
            total_count = os.cpu_count()
        except Exception:
            pass
    else:
        import multiprocessing

        total_count = multiprocessing.cpu_count()

    if not isinstance(total_count, int) or total_count <= 1:
        total_count = FALL_BACK

    return total_count


def get_permissions(fp):
    return os.stat(fp).st_mode
