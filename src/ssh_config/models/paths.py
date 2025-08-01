from ..utils.common import (
    is_config_file,
    posix_to_string,
    type_name,
    unexpand_path,
)
from ..utils.exceptions import ArgException


class Paths(object):
    def __init__(self, path=None):
        self._path = self._validate(path)

    def __eq__(self, value):
        return self._path == self._validate(value)

    def __ne__(self, value):
        return not self.__eq__(value)

    @classmethod
    def is_paths(cls, path):
        return isinstance(path, cls)

    @classmethod
    def _validate(cls, path):
        if path is None:
            path = ""

        if is_config_file(path):
            path = unexpand_path(path)

        if cls.is_paths(path):
            path = path.path

        try:
            return posix_to_string(path)
        except Exception as e:
            raise ArgException(
                f"Invalid path type: {type_name(path)!r}. Expected a string or Paths instance."
            ) from e

    @classmethod
    def is_equal(cls, *paths):
        if not paths:
            raise ArgException(
                "Paths comparison requires exactly two paths to compare."
            )

        len_paths = len(paths)

        if len_paths != 2:
            raise ArgException(
                f"Paths comparison requires exactly two paths, got: {len_paths}"
            )

        path1, path2 = map(cls, paths)
        return path1.__eq__(path2)

    @property
    def path(self):
        return self._path
