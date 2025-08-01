from functools import wraps

from ..utils.common import STAR, match_host, type_name
from ..utils.exceptions import ImmutableException
from .hostblock import HostBlock


class HostBlocks(list):
    __slots__ = ("__immutable",)

    def __init__(self):
        self.__immutable = True
        super(HostBlocks, self).__init__()

    def __repr__(self, as_config_lines=True):
        return "\n".join([hb.__repr__(as_config_lines=as_config_lines) for hb in self])

    def check_immutable(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            if self.is_locked:
                raise ImmutableException(
                    f"[LOCKED] Modification not allowed: {type_name(self)!r} instance is immutable."
                )
            return func(self, *args, **kwargs)

        return wrapper

    @check_immutable
    def __setitem__(self, value):
        return super(HostBlocks, self).__getitem__(value)

    @property
    def is_locked(self):
        return self.__immutable

    @property
    def lock(self):
        self.__immutable = True

    @property
    def unlock(self):
        self.__immutable = False

    def _convert_object(self, item):
        return HostBlock.create_hostblock(item)

    def get_host(self, host, use_fn_matcher=True):
        return next((hb for hb in self if hb.valid_host(host, use_fn_matcher)), None)

    def has_host(self, host, use_fn_matcher=True):
        return self.get_host(host, use_fn_matcher) is not None

    def find_hostblock(self, *, key="", value=""):
        return next(
            (hb for hb in self if hb.check_profile_attrs(key=key, value=value)), None
        )

    def has_hostblock(self, *, key="", value=""):
        return self.find_hostblock(key=key, value=value) is not None

    @staticmethod
    def validate_hbs(main_host, hostblock_host):
        if hasattr(main_host, "main_host"):
            mh = main_host.main_host
            _is_config = main_host.is_global_block
        else:
            mh = main_host
            _is_config = mh == STAR

        if _is_config:
            return

        return any(
            (
                mh == hostblock_host,
                mh.startswith(hostblock_host),
                match_host(mh, hostblock_host),
            )
        )

    @check_immutable
    def insert(self, index, item):
        return super(HostBlocks, self).insert(index, self._convert_object(item))

    @check_immutable
    def append(self, *args, **kwargs):
        if args:
            for i in args:
                super(HostBlocks, self).append(self._convert_object(i))

        super(HostBlocks, self).append(self._convert_object(kwargs))

    @check_immutable
    def extend(self, iterable, **kwargs):
        iterable = map(self._convert_object, iterable)
        super(HostBlocks, self).extend(iterable)

        if kwargs:
            self.append(**kwargs)


__all__ = ("HostBlocks",)
