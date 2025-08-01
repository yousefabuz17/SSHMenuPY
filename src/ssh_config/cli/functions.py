def store_true(func, *args, **kwargs):
    from functools import partial

    return partial(func, *args, action="store_true", **kwargs)


def has_flag(parsed_arg, attr):
    return hasattr(parsed_arg, attr) and getattr(parsed_arg, attr)


def split_kwarg(arg, value_only=False):
    if "=" in arg:
        key, value = arg.split("=", 1)

        try:
            value = eval(value)
        except Exception:
            pass

        if value_only:
            return value
        return {key: value}
    return arg


def get_kwargs_from_args(args):
    from ..utils.common import is_dict, is_string

    kwargs = {}
    _args = []

    if is_string(args):
        args = [args]

    for a in args:
        split_a = split_kwarg(a)
        if is_dict(split_a):
            kwargs.update(split_a)
        else:
            _args.append(split_a)
    return _args, kwargs


def read_sys():
    import sys

    return sys.stdin.read()


def metadata_holder(merge=True):
    from ..utils.metadata import (
        __author__,
        __copyright__,
        __license__,
        __url__,
        __version__,
    )

    metadata = {
        "author": __author__,
        "copyright": __copyright__,
        "license_type": __license__,
        "url": __url__,
        "version": __version__,
    }
    source_files = {
        "readme": "README.md",
        "license": "LICENSE.md",
    }

    if merge:
        metadata.update(source_files)
        return metadata
    return metadata, source_files


def all_metadata(keys_only=False):
    all_m = metadata_holder(merge=True)
    if keys_only:
        return list(all_m.keys())
    return all_m


def read_file(fp):
    from ..utils.common import validate_path

    try:
        fp = validate_path(fp)
        return open(fp).read()
    except Exception:
        return f"File not found or cannot be read: {fp}"


def project_root_file(key):
    metadata, source_files = metadata_holder(merge=False)
    file = metadata.get(key, source_files.get(key))
    return read_file(file)
