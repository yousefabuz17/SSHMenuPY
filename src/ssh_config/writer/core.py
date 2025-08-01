from ..utils.common import (
    DEFAULT_FILE_NAME,
    ClassProperty,
    is_config_file,
    is_dir,
    is_file,
    is_file_empty,
    is_string,
    validate_path,
)
from ..utils.exceptions import WriterException
from ..utils.os_modules import abs_path, osjoin
from ..utils.stat_modules import has_write_permissions


class _WriterFunctions(object):
    @ClassProperty
    def default_file_name(cls):
        return DEFAULT_FILE_NAME

    @staticmethod
    def _check_file(file):
        return is_file_empty(file, full_check=True)

    @classmethod
    def _check_fp(cls, fp):
        df = cls.default_file_name

        if not fp or not is_config_file(fp):
            valid_fp = df
        else:
            valid_fp = validate_path(fp, raise_error=False)
            if valid_fp and is_dir(valid_fp):
                # If the path is a directory or ends with a slash, append the default file name
                # to ensure it points to a file
                # E.g, "/not/valid/dir/" becomes "/not/valid/dir/ssh_config"
                valid_fp = osjoin(valid_fp, df)

        if not valid_fp and is_string(fp):
            # Fallback to original arg
            valid_fp = fp
        return abs_path(valid_fp)

    @classmethod
    def _open_file(cls, file, overwrite=False):
        if not has_write_permissions(file):
            raise WriterException(f"File does not exist or is not writable: {file}")

        mode = "w"
        if not overwrite:
            if is_file(file):
                if not cls._check_file(file):
                    raise WriterException(
                        f"File already exists and is not empty, otherwise set `overwrite=True` to overwrite it: {file}"
                    )
                else:
                    mode = "a"
        return open(file, mode=mode)


__all__ = ("_WriterFunctions",)
