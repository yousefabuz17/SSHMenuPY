import re
import subprocess

from .exceptions import DataException, FileException
from .os_modules import (
    SEPARATOR,
    SLASH,
    TILDE,
    abs_path,
    env_path,
    expanduser,
    get_filesize,
    is_dir,
    is_file,
    normalize_path,
    os_access,
    osjoin,
    path_exists,
    posix_to_string,
)
from .stat_modules import has_write_permissions


def compiler(pattern, multi_line=False):
    flags = re.IGNORECASE
    if multi_line:
        flags |= re.MULTILINE
    return re.compile(pattern, flags=flags)


STAR = "*"
ELLIPSIS = "..."
SENTINEL = object()
PIPE = subprocess.PIPE
DEFAULT_KEY_NAME = "_DEFAULT_SSH_CONFIG"
DEFAULT_SSH_CONFIGS = (
    "/etc/ssh/ssh_config",
    "~/.ssh/config",
)
DEFAULT_FILE_NAME = "ssh_config_file"

HOST_MATCH = "host|match"
INCLUDE_MATCH = "include"
MATCH_HOST = compiler(r"({})".format(HOST_MATCH), multi_line=True)
MATCH_INCLUDE = compiler(r"({})".format(INCLUDE_MATCH), multi_line=True)
MATCH_HOST_LINE = compiler(r"^({})[ =](?P<name>.*)".format(HOST_MATCH), multi_line=True)
EXPANSION_MATCH_PATH = compiler(r"^\$\{([^}]*)\}*\.*", multi_line=False)
EXPANSION_MATCH_HOST_PAT = r"\[(\d+)-(\d+)\]"
EXPANSION_MATCH_HOST = compiler(EXPANSION_MATCH_HOST_PAT, multi_line=False)
HOSTBLOCK_MATCH = compiler(r"(\w+)(?:\s*=\s*|\s+)(.+)")
LIST_TUPLE = (list, tuple)
popen = subprocess.Popen


try:
    # Python 3.7+
    RegexType = re.Pattern
    PatternError = re.PatternError
except AttributeError:
    # Python 2
    RegexType = type(compiler(""))
    PatternError = re.error


class ClassProperty(object):
    """
    A decorator to create a class property that can be accessed like an attribute.
    """

    def __init__(self, fget):
        self.fget = fget

    def __get__(self, instance, owner):
        return self.fget(owner)


def type_name(obj):
    if not isinstance(obj, type):
        obj = type(obj)

    def _gattr(n):
        return getattr(obj, n, None)

    return _gattr("__name__") or _gattr("__qualname__") or repr(obj)


def s_suffix(obj):
    if is_int(obj):
        len_obj = obj
    else:
        len_obj = len(obj)
    return "s" if len_obj != 1 else ""


def fix_asterisk(s=STAR):
    """Escape asterisks in a string to prevent them from being interpreted as wildcards."""
    if s == STAR:
        s = escape(s)
    return s


def hexdigest(cf="", full_value=False):
    import hashlib

    if cf:
        cf = abs_path(cf)

    cf_id = hashlib.blake2b(cf.encode("utf-8")).hexdigest()
    if full_value:
        return cf_id
    return cf_id[:7]


def get_memory_address(obj):
    return hex(id(obj))


def terminal_size(attr="columns"):
    from shutil import get_terminal_size

    ts = get_terminal_size()
    if not attr:
        return ts
    return getattr(ts, attr)


def force_exit(status=None):
    import sys

    sys.exit(status)


def add_slash(p, slash_end=False):
    # Prepend a slash if:
    # - `slash_end` is False (i.e., we're not forcing only a trailing slash), AND
    # - the path does NOT already start with "/" (absolute path) or "~" (home dir)
    if not any(
        (
            slash_end,
            p.startswith((SLASH, TILDE)),
        )
    ):
        p = SLASH + p

    # Append a trailing slash only if `slash_end` is True and it's not already there
    if slash_end and not p.endswith(SLASH):
        p += SLASH
    return p


def unexpand_path(path):
    """
    Convert a file path to a user-friendly format, replacing the home directory
    with a tilde (~) and ensuring it has a trailing slash.
    This function handles both absolute paths and environment variables, converting
    them to a consistent format.

    Steps:
    1. Normalizes and standardizes the given path.
    2. If the path contains a known environment variable substitution, unexpands it.
    3. If the path is inside the user’s home directory, replaces that portion with `~`.
    4. Ensures proper leading/trailing slashes depending on path type.
    """

    def add_tilde(p):
        p = add_slash(p)  # Ensure leading slash for accurate matching

        # Replace home path with `~` if applicable
        if p.startswith(home):
            p = p[len(home) :]  # Strip the home prefix
            if not p.startswith(TILDE):
                # Prepend ~ to the stripped path (and ensure leading slash remains)
                p = "{}{}".format(TILDE, add_slash(p))

        # Add trailing slash if it's a directory, else remove it
        if is_dir(p):
            p = add_slash(p)
        else:
            p = p.rstrip(SLASH)

        return p

    home = add_slash(expanduser())  # Get user's home with leading slash
    a_path = add_slash(normalize_path(path))  # Normalize and standardize the input path

    e_path = env_path(path)  # Check if path includes known env variable substitution
    if e_path:
        return add_tilde(e_path)

    # Replace home directory with tilde if applicable
    if a_path.startswith(home):
        return add_tilde(a_path)

    return path  # Return as-is if no unexpansion is needed


def fix_expansion_host(host):
    found_expansion = EXPANSION_MATCH_HOST.search(host)
    if found_expansion:
        start, end = int(found_expansion[1]), int(found_expansion[2])
        padded = len(found_expansion[1])  # preserve leading zeros
        nums = [str(i).zfill(padded) for i in range(start, end + 1)]
        return re.sub(EXPANSION_MATCH_HOST_PAT, "({})".format("|".join(nums)), host)
    else:
        return host


def fix_expansion_path(path):
    split_path = list(filter(bool, path.split(SLASH)))

    # Create a copy so we can safely modify it during iteration
    split_path_copy = split_path[:]

    # Flags to track whether we encountered any expansion and if any was successfully resolved
    found_key = False
    expanded = False

    for idx, part in enumerate(split_path):
        # Match the entire path segment against a shell-style expansion like ${VAR} or ${VAR:-default}
        expansion_match = EXPANSION_MATCH_PATH.match(part)

        if expansion_match:
            expanded = True

            # Extract the inner expression (e.g., ENVIRONMENT or ENVIRONMENT:-default)
            param_key = expansion_match.group(1)
            expansion_sep = ":-"

            if search_separator(param_key, expansion_sep):
                key, default = param_key.split(expansion_sep, 1)
            else:
                key, default = param_key, ""

            # Resolve the environment variable, falling back to the default if provided
            env_value = env_path(key, default=default)
            if env_value:
                found_key = True
                split_path_copy[idx] = env_value

    # If an expansion was found but no key resolved to a value, return None (invalid path)
    if expanded and not found_key:
        return

    if not found_key and not expanded:
        # If no expansion was found, return the original path
        # without any modifications
        return path

    # Reconstruct the path with the modified segments and add a trailing slash
    # if the original path ended with a slash
    fixed_path = osjoin(split_path_copy.pop(0), *split_path_copy)
    return add_slash(fixed_path, slash_end=path.endswith(SLASH))


def search_separator(key, sep=SEPARATOR):
    return bool(regex_compile(sep).search(key))


def split_key(key, return_with_id=False):
    repr_key = str(key)
    if search_separator(repr_key):
        key_and_id = repr_key.split(SEPARATOR)
        if return_with_id:
            return key_and_id
        return key_and_id[0]
    else:
        return key


def process_cmd(cmd, unpack_process=True):
    process = popen(
        cmd,
        stderr=PIPE,
        stdout=PIPE,
        universal_newlines=True,
    )

    results, stderr = process.communicate()
    return_code = process.returncode
    if not results or return_code != 0:
        results = ""

    if not unpack_process:
        return results

    return results, stderr, return_code


def set_delimiter(s="", container_type=None):
    delimiters = {
        list: ("[", "]"),
        tuple: ("(", ")"),
        set: ("{", "}"),
        frozenset: ("frozenset({", "})"),
        dict: ("{", "}"),
        str: ('"', '"'),
        None: ("<", ">"),
    }
    pre, post = delimiters.get(container_type, delimiters[None])
    return "{}{}{}".format(pre, s, post)


def repr_empty(obj=None, container_type=set):
    return set_delimiter(ELLIPSIS if obj else "", container_type=container_type)


def regex_compile(pattern):
    try:
        return compiler(pattern)
    except PatternError:
        return compiler(host_to_regex(pattern))


def make_private(s, underscore="_"):
    return underscore + s


# region Escape
def escape_values(s=" ", values=None):
    if is_iterable(values):
        return s.join(map(escape, values))
    return str(values)


def escape(s=""):
    return re.escape(s)


# region AddF
def add_indent(*args, num_spaces=4, indent_only=False):
    if not num_spaces:
        num_spaces = 4

    if len(args) == 1:
        arg = args[0]
        if is_string(arg):
            arg = [arg]
        args = arg

    space = " " * num_spaces

    if indent_only:
        return "{}{}".format(space, " ".join(map(str, args)))
    else:
        return "{}{} {}\n".format(space, *map(str, args))


def add_prefix(s, prefix="Include"):
    return "{} {}".format(prefix, s)


def get_obj_default_kwargs(obj, attr=None):
    import inspect

    if attr is None:
        attr = "KEYWORD_ONLY"
    params = inspect.signature(obj).parameters
    return set(
        (
            k
            for k, v in params.items()
            if v.kind == getattr(inspect.Parameter, attr.upper())
        )
    )


# region Unpack
def unpack_set(iterable):
    tuple_set = tuple(set(iterable))
    if len(tuple_set) == 1:
        tuple_set = tuple_set[0]
    return tuple_set


def unpack_iterator(func, data, iterable_type=list):
    if iterable_type not in LIST_TUPLE:
        iterable_type = list
    return iterable_type(map(func, data))


# region IsFunc
def is_comment(s):
    """Check if a string is a comment."""
    return s.startswith("#")


def is_negate(s):
    """Check if a string is a negated pattern."""
    return s.startswith("!")


def is_file_empty(fp, full_check=False):
    def is_file_actually_empty(_fp):
        file_obj = open(_fp)
        current_pos = file_obj.tell()
        first_char = file_obj.read(1)
        file_obj.seek(current_pos)
        return not first_char

    fp_size_bool = get_filesize(fp) == 0
    if full_check:
        return any((fp_size_bool, is_file_actually_empty(fp)))
    return fp_size_bool


def is_path_structure(fp):
    try:
        pattern = r"""
    ^                               # start of string
    (?:                             # either…
      [^/]+\.[^/]+                  #   1) single filename with extension (no '/')
      |                             # or
      [^/]+(?:/[^/]+)+              #   2) directory path with at least one '/'
    )
    $                               # end of string
    """
        return bool(compiler(pattern).match(fp))
    except:
        return False


def is_wildcard_path(fp):
    if fp and is_iterable(fp):
        if is_list(fp):
            return STAR in fp

        def search(s):
            return compiler(s).search(fp)

        return all((not search("\n"), search(fix_asterisk())))


def is_config_file(fp):
    if is_string(fp):
        fp = posix_to_string(fp)
        return any(
            (
                is_path_structure(fp),
                bool(validate_path(fp, raise_error=False)),
                is_wildcard_path(fp),
                fp == "",
            )
        )


def is_string(s):
    """Check if the object is a string."""
    return isinstance(s, str)


def is_iterable(obj, only_list=False):
    """Check if the object is iterable. If only_list is True, check if it is a list or tuple."""
    try:
        if only_list:
            return isinstance(obj, LIST_TUPLE)

        iter(obj)
        return True
    except TypeError:
        return False


def is_list(obj):
    """Check if the object is a list or tuple."""
    return is_iterable(obj, only_list=True)


def is_dict(obj):
    """Check if the object is a dictionary."""
    return isinstance(obj, dict)


def is_int(obj):
    return isinstance(obj, int)


def is_float(obj):
    return isinstance(obj, float)


def is_negative_alias(host_alias):
    _, negate = host_to_regex(host_alias, pattern_only=False)
    return negate


# region Validate
def validate_path(
    cf, raise_error=True, check_write_permissions=False, check_contents=False
):
    valid_fp = ""

    try:
        if not cf:
            return valid_fp

        valid_fp = abs_path(cf)

        if not path_exists(valid_fp):
            if raise_error:
                raise FileException(
                    "The specified file does not exist: {}".format(valid_fp)
                )
            return

        if is_dir(valid_fp) or is_wildcard_path(valid_fp):
            # If the path is a directory, we skip validation.
            # This is for wildcard paths or directories when parsing recursively
            if raise_error:
                raise FileException(
                    "The specified path is a directory, not a file: {}".format(valid_fp)
                )
        else:
            if not is_file(valid_fp):
                if raise_error:
                    raise FileException(
                        "The specified file is not a valid file: {}".format(valid_fp)
                    )
                return

            if is_file(valid_fp) and check_contents:
                if is_file_empty(valid_fp, full_check=True):
                    if raise_error:
                        raise FileException(
                            "The specified file is empty: {}".format(valid_fp)
                        )
                    return

            if not os_access(valid_fp):
                if raise_error:
                    raise FileException(
                        "The specified file is not readable: {}".format(valid_fp)
                    )
                return

            # if check_write_permissions and not os_access(valid_fp, mode=WRITE_ACCESS):
            if check_write_permissions and not has_write_permissions(valid_fp):
                if raise_error:
                    raise FileException(
                        "The specified file is not writeable: {}".format(valid_fp)
                    )
                return

    except Exception as e:
        if raise_error:
            raise FileException(
                f"An error occured while trying to validate the specified path: {cf}"
            ) from e
        return

    if not valid_fp:
        if raise_error:
            raise FileException(
                "The specified file path is empty or invalid.\nProvided Path: {}".format(
                    cf
                )
            )
        return

    return valid_fp


def validate_idirectives(i_directives):
    if i_directives is None:
        return

    if not is_list(i_directives):
        raise DataException(
            "Include directives must be an iterable of strings, got: {}".format(
                type_name(i_directives)
            )
        )

    if not all(map(is_string, i_directives)):
        raise DataException(
            "All include directives must be strings, got: {}".format(
                unpack_iterator(type_name, i_directives)
            )
        )

    return unpack_iterator(unexpand_path, i_directives)


def valid_str_value(arg=None):
    """
    Check if the argument is a valid string value.
    A valid string value is defined as a non-empty string that is not None
    and is a valid string type.
    """
    return all((bool(arg), is_string(arg)))


def valid_int_value(arg=None):
    valid_int = all((bool(arg), any((is_int(arg), is_float(arg)))))
    return valid_int and valid_int > 0


# region Match
def match_host(main_host, hostblock_host):
    return regex_compile(main_host).search(hostblock_host)


def host_matcher(host, hosts):
    import fnmatch

    def fnmatchcase(name, patterns):
        return any(fnmatch.fnmatchcase(name, pat) for pat in patterns)

    return any(
        fnmatchcase(host, h) if not is_string(h) else fnmatch.fnmatch(host, h)
        for h in hosts
    )


def match_host_to_block(hostname, host_patterns):
    """
    Determines whether a hostname matches an SSH 'Host' block pattern list.

    This function supports multiple SSH glob-style host patterns, including:
    - Positive patterns (e.g., 'dev*', '*.example.com')
    - Negated patterns (e.g., '!dev9')

    A match is valid if:
    - The hostname matches at least one positive pattern.
    - The hostname does not match any negative pattern.

    Parameters
    ----------
    hostname : str
        The host name to check (e.g., 'dev3', 'server.internal').
    host_patterns : list[str] or list[re.Pattern]
        A list of SSH host patterns or precompiled regex patterns. If strings are
        passed, they will be converted using `host_to_regex()`.

    Returns
    -------
    bool
        True if the hostname matches the pattern rules, False otherwise.

    Raises
    ------
    ValueError
        If a pattern fails to compile into a valid regular expression.

    Examples
    --------
    >>> match_host_to_block("dev3", ["dev*", "!dev9"])
    True

    >>> match_host_to_block("backup.example.com", ["backup*", "!backup.example.com"])
    False
    """
    positives = []
    negatives = []

    for raw in host_patterns:
        if not raw or raw == STAR:
            continue

        if is_list(raw):
            raw = escape_values(s="|", values=raw)

        regex, is_neg = host_to_regex(raw, pattern_only=False)
        try:
            compiled = regex_compile(regex)
        except PatternError as pe:
            raise ValueError(
                "Regex compilation failed for pattern {!r} -> {}: {}".format(
                    raw, regex, str(pe)
                )
            )
        (negatives if is_neg else positives).append(compiled)

    return (
        all((positives, negatives))
        or any(p.match(hostname) for p in positives)
        or any(n.match(hostname) for n in negatives)
    )


def host_to_regex(glob_pattern, pattern_only=True, with_prefixes=True):
    """
    Converts an SSH-style host glob pattern into a regular expression.

    This function supports standard SSH `Host` wildcard rules, converting:
    - `*` to match any sequence of characters
    - `?` to match a single character
    It also handles negated patterns that begin with `!`.

    Parameters
    ----------
    glob_pattern : str
        The SSH-style glob pattern to convert (e.g. '*.example.com', '!dev?').
    pattern_only : bool, optional
        If True, return only the compiled regex pattern string (no negation flag).
        If False, return a tuple of (regex_pattern, is_negated).

    Returns
    -------
    str or tuple[str, bool]
        The regex string alone (if `pattern_only` is True), or a tuple:
        (regex pattern string, is_negated) where `is_negated` is True if the
        pattern started with '!'.

    Raises
    ------
    ValueError
        If the pattern is empty or invalid after stripping negation.

    Examples
    --------
    >>> host_to_regex("dev*")
    ('^dev.*$', False)

    >>> host_to_regex("!backup.example.com")
    ('^backup\\.example\\.com$', True)
    """
    if isinstance(glob_pattern, RegexType):
        return glob_pattern

    negate = is_negate(glob_pattern)
    pattern = glob_pattern[1:] if negate else glob_pattern

    if not pattern:
        raise ValueError(
            "Invalid pattern: {!r} is empty after '!' strip.".format(glob_pattern)
        )

    fixed_pat = escape(pattern).replace(r"\*", ".*").replace(r"\?", ".")

    if fixed_pat and fixed_pat[0] in "*+?{}":
        fixed_pat = "." + fixed_pat

    _string = "{}" if not with_prefixes else "^{}$"
    regex = _string.format(fixed_pat)

    if pattern_only:
        return regex
    return regex, negate
