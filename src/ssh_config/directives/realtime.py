from functools import lru_cache
from typing import (
    List,
    NoReturn,
    Set,
    Union,
)

from ..utils.common import ClassProperty, is_list, is_string, type_name, valid_str_value
from ..utils.exceptions import (
    DependencyException,
    RealTimeException,
    UrlDataException,
)
from .constants import EXCLUDE_DIRECTIVES, OFFLINE_DIRECTIVES, WEB_DIRECTIVE_URL


class RealTimeDirectives(object):
    """
    A utility class to retrieve, parse, and manage real-time directives from a remote
    source defined by a web URL.

    This class fetches directive definitions from a designated online resource, processes
    the raw data to extract relevant directive blocks, cleans and normalizes the directive
    entries, and caches results for optimized repeated access.

    Class Properties:
        default_directives (set): A predefined set of offline directives excluded by default.
        main_url (str): The URL of the web resource hosting the directives source.

    Methods:
        realtime_directives (property): Provides access to the cleaned set of real-time directives,
            fetching and caching them if accessed for the first time.

    Exceptions:
        Raises UrlDataException if fetched data is invalid or empty.
        Raises RealTimeException if expected directive blocks are not found in the raw content.

    Usage:
        >>> rt = RealTimeDirectives()
        >>> directives = rt.realtime_directives
        >>> print(directives)

    Notes:
        - This class depends on the structure of the remote source remaining stable,
            especially the identifiers that demarcate the directive block.
        - Network errors or changes to the remote content structure will raise exceptions
            with informative messages guiding troubleshooting.
    """

    __slots__ = (
        "_cleaned_directives",
        "_rt_directives",
    )

    def __init__(self):
        self._cleaned_directives = set()
        self._rt_directives = None

    def __repr__(self) -> str:
        return "<{}({!r})>".format(type_name(self), self.main_url)

    __str__ = __repr__

    def __len__(self) -> int:
        if self._rt_directives is not None:
            rt = self.realtime_directives
        else:
            rt = self.default_directives
        return rt.__len__()

    @ClassProperty
    def default_directives(cls) -> Set[str]:
        return OFFLINE_DIRECTIVES

    @ClassProperty
    def main_url(cls) -> str:
        return WEB_DIRECTIVE_URL

    @lru_cache(maxsize=1)
    def _parse_url(self):
        try:
            import requests
        except ImportError as ie:
            raise DependencyException(
                "Module {!r} is required to retrieve the real time directives."
            ) from ie

        return requests.get(self.main_url)

    def _raise_error(self, exception, s="retrieve") -> NoReturn:
        raise exception(
            f"Failed to {s!r} real-time directives from the main source. Please check the GitHub URL for any changes or issues."
        )

    def _raw_contents(self, as_string=True) -> Union[List[str], str]:
        raw_contents = self._parse_url()
        if raw_contents.ok:
            raw_contents = raw_contents.text

        if not valid_str_value(raw_contents):
            self._raise_error(UrlDataException)

        if not as_string:
            raw_contents = raw_contents.splitlines()
        return raw_contents

    def _get_idx_from_raw(self, key) -> int:
        lines = self._raw_contents(as_string=False)
        return lines.index(key)

    @lru_cache(maxsize=1)
    def _get_raw_directives(self) -> Union[List[str], str]:
        lines = self._raw_contents(as_string=False)
        try:
            # Find the start and end indices where the primary
            # directives block is defined.
            s_key, e_key = "typedef enum {", "} OpCodes;"

            s_key_idx = self._get_idx_from_raw(s_key)
            e_key_idx = self._get_idx_from_raw(e_key)
        except ValueError:
            self._raise_error(RealTimeException, "find")
        return lines[s_key_idx + 1 : e_key_idx]

    def _fix_directive(self, directive) -> Union[List[str], str]:
        d = directive.strip()
        clean_d = d.lstrip("\to").replace(",", " ")
        split_d = clean_d.split()
        if len(split_d) == 1:
            return split_d[0]
        return list(map(self._fix_directive, split_d))

    def _add_directive(self, directive) -> None:
        self._cleaned_directives.add(directive)

    def _update_directives(self) -> None:
        self._cleaned_directives.update(OFFLINE_DIRECTIVES)
        self._cleaned_directives.difference_update(EXCLUDE_DIRECTIVES)

    def _clean_and_update_directives(self, directives=None) -> None:
        if is_string(directives):
            fix_d = self._fix_directive(directives)
            self._add_directive(fix_d)
        else:
            for d in directives:
                d = self._fix_directive(d)
                if set(d) != set(EXCLUDE_DIRECTIVES):
                    if is_list(d):
                        self._clean_and_update_directives(d)
                    else:
                        self._add_directive(d)

        self._update_directives()

    def _get_rt_directives(self) -> set:
        raw_directives = self._get_raw_directives()
        self._clean_and_update_directives(raw_directives)
        return self._cleaned_directives

    @property
    def realtime_directives(self) -> StopAsyncIteration:
        if self._rt_directives is None:
            self._rt_directives = self._get_rt_directives()
        return self._rt_directives


__all__ = ("RealTimeDirectives",)
