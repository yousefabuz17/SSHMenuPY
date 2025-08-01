from functools import lru_cache

from ..utils.common import (
    MATCH_INCLUDE,
    abs_path,
    fix_expansion_path,
    is_list,
    is_string,
    is_wildcard_path,
    make_private,
    process_cmd,
    validate_path,
)
from ..utils.os_modules import basename, dirname
from ..utils.warning import WarningSeverity
from .arg_analyzer import ArgAnalyzer


class GlobalDirectives(ArgAnalyzer):
    """
    Represents global directives in an SSH configuration file.
    This class is used to find and manage global directives in an SSH configuration file.
    It processes directives that include other configuration files, allowing for
    dynamic inclusion of SSH configurations.

    :Arguments:
    - config_file (str): Path to the SSH configuration file.

    :Attributes:
    - directives (list): List of absolute paths to included configuration files.
    - wildcard_directives (list): List of wildcard directives that match multiple files.

    :Example Usage:
    ```python
    global_directives = GlobalDirectives("/path/to/ssh_config")
    print(global_directives.directives)  # List of included configuration files
    print(global_directives.wildcard_directives)  # List of wildcard directives
    ```
    """

    MAIN_ATTRIBUTES = (
        "directives",
        "wildcard_directives",
        "broken_directives",
        "has_directives",
        "num_directives",
        "all_directives",
    )

    __slots__ = ("_fp_or_text",) + tuple(map(make_private, MAIN_ATTRIBUTES))

    def __init__(self, fp_or_text):
        super(GlobalDirectives, self).__init__(fp_or_text)
        self._directives = None
        self._wildcard_directives = None
        self._broken_directives = None
        self._has_directives = None
        self._num_directives = None
        self._all_directives = None

    @classmethod
    def extract_directives(
        cls,
        directives,
        with_include_key=False,
        return_broken_directives=False,
    ):
        """
        Extracts valid 'Include' directives from a list of strings.

        :param directives: A list of strings containing SSH configuration directives.

        """
        # 'Include </path./>' -> '</path./>'
        if is_string(directives):
            directives = directives.splitlines()

        if not is_list(directives):
            return

        include_directives = []
        broken_directives = []

        if directives:
            for s in directives:
                s = s.strip()
                if s and MATCH_INCLUDE.match(s):
                    key_and_directive = cls.extract_directive(s)
                    if key_and_directive:
                        include_key, directive = key_and_directive
                        fixed_directive = fix_expansion_path(directive)
                        valid_directive = cls._validate_fp(fixed_directive)

                        if valid_directive:
                            if with_include_key:
                                items = (include_key, valid_directive)
                            else:
                                items = valid_directive
                            include_directives.append(items)
                        else:
                            broken_directives.append(fixed_directive)

        if return_broken_directives:
            return broken_directives
        return include_directives

    @classmethod
    def extract_directive(cls, __directive):
        d = __directive.split(maxsplit=1)
        if d and len(d) == 2:
            include_key, directive = d
            return include_key, directive

    @staticmethod
    def _is_directive_optional(include_key):
        return include_key.lower().endswith("optional")

    def _find_global_directives(self, **kwargs):
        data = self._fp_or_text

        if self.is_config() and not self.is_wildcard_type():
            pattern = "^[[:space:]]*Include(Optional)?[[:space:]]+[^#]+"
            i_directives = process_cmd(
                ["grep", "-E", pattern, validate_path(data)], unpack_process=False
            )
        else:
            i_directives = data

        return self.extract_directives(i_directives, **kwargs)

    def _glob_directives(self, wild_cards_only=False):
        i_directives = self._find_global_directives(with_include_key=True)

        if not i_directives:
            return i_directives

        all_include_directives = []
        wild_card_directives = []

        for include_key, directive in i_directives:
            directive = abs_path(directive)
            if is_wildcard_path(directive):
                wild_card_directives.append(directive)
                directive_dirname = dirname(directive)
                pattern_ext = basename(directive)

                if not directive_dirname:
                    directive_dirname = "."

                abs_directive = abs_path(directive_dirname)

                find_cmd = [
                    "find",
                    f"{abs_directive}",
                    "-maxdepth",
                    "1",
                    "-type",
                    "f",
                    "-name",
                    f"{pattern_ext}",
                ]

                wcard_files, stderr, return_code = process_cmd(find_cmd)

                optional_directive = self._is_directive_optional(include_key)

                if return_code != 0 and not optional_directive:
                    WarningSeverity.warn(
                        "An error occurred while processing wildcard directive '{}' and will be skipped:\nError: {!r}".format(
                            directive, stderr.strip() if stderr else "Unknown error"
                        ),
                        stacklevel=2,
                    )
                    continue

                if wcard_files:
                    for wc in wcard_files.splitlines():
                        valid_wc = validate_path(wc, raise_error=False)
                        if valid_wc:
                            all_include_directives.append(valid_wc)
            else:
                all_include_directives.append(directive)

        if wild_cards_only:
            return wild_card_directives
        return all_include_directives

    @lru_cache(maxsize=None)
    def _get_all_directives(self, combine=False):
        i_directives = self._glob_directives()
        wc_directives = self._glob_directives(wild_cards_only=True)

        if combine:
            return i_directives + wc_directives

        return i_directives, wc_directives

    @property
    def directives(self):
        if self._directives is None:
            self._directives = self._get_all_directives()[0]
        return self._directives

    @property
    def wildcard_directives(self):
        if self._wildcard_directives is None:
            self._wildcard_directives = self._get_all_directives()[1]
        return self._wildcard_directives

    @property
    def broken_directives(self):
        if self._broken_directives is None:
            self._broken_directives = self._find_global_directives(
                return_broken_directives=True
            )
        return self._broken_directives

    @property
    def has_directives(self):
        if self._has_directives is None:
            self._has_directives = any(self._get_all_directives(combine=True))
        return self._has_directives

    @property
    def num_directives(self):
        if self._num_directives is None:
            self._num_directives = len(self._get_all_directives(combine=True))
        return self._num_directives

    @property
    def all_directives(self):
        if self._all_directives is None:
            self._all_directives = self._get_all_directives(combine=True)
        return self._all_directives
