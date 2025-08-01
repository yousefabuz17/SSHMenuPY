from functools import lru_cache

from ..directives.constants import OFFLINE_DIRECTIVES
from ..directives.realtime import RealTimeDirectives
from ..models import ArgAnalyzer, DictSerializer, GlobalDirectives, Paths
from ..recursive.resolver import Resolver
from ..utils.common import (
    DEFAULT_KEY_NAME,
    DEFAULT_SSH_CONFIGS,
    HOSTBLOCK_MATCH,
    MATCH_HOST_LINE,
    MATCH_INCLUDE,
    ClassProperty,
    abs_path,
    is_comment,
    is_iterable,
    is_negate,
    is_string,
    is_wildcard_path,
    valid_str_value,
)
from ..utils.exceptions import (
    ArgException,
    EmptyDataException,
    FileException,
    ForceMapException,
    RecursionException,
)


class CoreTextParser(object):
    __slots__ = (
        "_text_analyzer",
        "_text",
        "_include_empty",
        "_use_rt_directives",
        "_parsed_text",
        "_parsed_data",
        "_found_directives",
    )

    def __init__(self, text="", include_empty=False, use_realtime_directives=False):
        self._text_analyzer = ArgAnalyzer(text)
        self._text = self._text_analyzer._fp_or_text
        self._include_empty = include_empty
        self._use_rt_directives = use_realtime_directives

        self._parsed_text = None
        self._parsed_data = None
        self._found_directives = None

    @classmethod
    def extract_directives(cls, raw_text_lines, with_include_key=False):
        return GlobalDirectives.extract_directives(
            raw_text_lines, with_include_key=with_include_key
        )

    def _get_rt_directives(self):
        if self._use_rt_directives:
            return RealTimeDirectives().realtime_directives

    def _split_block_attrs(self, line):
        delim = [" ", "="]["=" in line]
        try:
            key, value = line.split(delim, 1)
            return key.strip(), value.strip()
        except Exception:
            pass

    def _clean_text(self, return_directives=False):
        clean_data = {}
        host = None
        raw_text = self._text
        include_directives = []

        if self._text_analyzer.is_str_type() and is_string(raw_text):
            raw_text = raw_text.splitlines()

        for line in raw_text:
            orig_line = line[:]
            line = line.strip()
            comment = is_comment(line)

            if not line:
                continue

            if MATCH_INCLUDE.match(line):
                i_directive = self.extract_directives(line, with_include_key=False)
                if i_directive:
                    include_directives.extend(i_directive)
                continue

            if MATCH_HOST_LINE.match(line):
                host = line
                host_parts = host.split()
                host_or_match_key = host_parts[0]
                if host_or_match_key.islower():
                    host_parts[0] = host_or_match_key.capitalize()
                    host = " ".join(host_parts)

                if host not in clean_data:
                    clean_data[host] = []
                continue

            if not host and comment:
                continue

            if host:
                host_block = line
                if comment:
                    if orig_line.startswith(" "):
                        clean_data[host].append(host_block)

                if HOSTBLOCK_MATCH.match(host_block):
                    parts = self._split_block_attrs(host_block)
                    if parts and len(parts) == 2:
                        clean_data[host].append(parts)
                    else:
                        clean_data[host].append(host_block)

        if return_directives:
            return include_directives
        return clean_data

    @classmethod
    def _format_parsed_text(cls, parsed_text, main_directives=None):
        if any((main_directives is None, not is_iterable(main_directives))):
            main_directives = OFFLINE_DIRECTIVES

        ssh_config_file = []
        for raw_host, entries in parsed_text.items():
            b_key = "Match" if raw_host.startswith("Match") else "Host"
            block = {b_key: "", "Profile": {}}

            # Split out host, aliases (if any) and negated hosts
            hosts = raw_host.replace("{} ".format(b_key), "").split()
            host_aliases = [h for h in hosts if not is_negate(h)]

            block[b_key] = [host_aliases.pop(0)]

            if len(host_aliases) > 0:
                block["Profile"]["Aliases"] = host_aliases

            negates = [h[1:] for h in hosts if is_negate(h)]
            if negates:
                block["Negate"] = negates

            directives = {}

            for item in entries:
                if is_iterable(item) and len(item) == 2:
                    key = item[0]
                    val = item[1]

                    if key in main_directives:
                        # Handle multiple directives like 'IdentityFile'
                        directives.setdefault(key, []).append(val)

                        val = directives[key]

                    block["Profile"][key] = val

                elif valid_str_value(item):
                    # Handle lone strings like 'ProxyCommand ssh ...'
                    # along with comments within the hostblock
                    if is_comment(item):
                        block["Profile"].setdefault("Comments", []).append(item)
                    else:
                        items = item.strip().split()
                        key = items[0]
                        val = " ".join(items[1:])
                        block["Profile"].setdefault(key, []).append(val)

            ssh_config_file.append(block)
        return ssh_config_file

    def _parse_text(self):
        return self._format_parsed_text(
            self._clean_text(), main_directives=self._get_rt_directives()
        )

    def _parse_directives(self):
        return self._clean_text(return_directives=True)

    def _is_empty(self):
        return not any((self._clean_text(), self._parse_directives()))

    def _get_df_data(self):
        if not self._is_empty():
            data = self._parse_text()
        else:
            if not self._include_empty:
                raise EmptyDataException(
                    "The SSH config text is empty or could not be parsed."
                    "\nIf the text is not empty but contains directives, "
                    "try using 'include_empty=True' to bypass the exception."
                    f"\nText: {self._text}"
                )
            data = []

        return DictSerializer.serialize_data({DEFAULT_KEY_NAME: data})

    @property
    def parsed_text(self):
        if self._parsed_text is None:
            self._parsed_text = self._parse_text()
        return self._parsed_text

    @property
    def parsed_data(self):
        if self._parsed_data is None:
            self._parsed_data = self._get_df_data()
        return self._parsed_data

    @property
    def found_directives(self):
        if self._found_directives is None:
            self._found_directives = self._parse_directives()
        return self._found_directives


class CoreFileParser(Resolver):
    __slots__ = (
        "_cf",
        "_include_d",
        "_include_gc",
        "_include_empty",
        "_include_r",
        "_is_wildcard_path",
        "_sf",
        "_resolved_jumps",
    )

    def __init__(
        self,
        config_file="",
        *,
        include_directives=False,
        include_global_config=False,
        include_empty=False,
        include_recursive=False,
        recursion_depth=None,
    ):
        self._cf = self._current_file(config_file)
        self._include_d = include_directives
        self._include_gc = include_global_config
        self._include_empty = include_empty
        self._include_r = include_recursive
        self._recursion_depth = recursion_depth
        self._is_wildcard_path = is_wildcard_path(self._cf)
        self._sf = None
        self._resolved_jumps = None

        super(CoreFileParser, self).__init__(
            use_recursion=self._include_r, recursion_depth=self._recursion_depth
        )

    @ClassProperty
    def file_parser(cls):
        return CoreFileParser

    @ClassProperty
    def text_parser(cls):
        return CoreTextParser

    @staticmethod
    @lru_cache(maxsize=None)
    def _current_file(cf):
        if not cf:
            # '~/.ssh/config'
            cf = DEFAULT_SSH_CONFIGS[1]
        return abs_path(cf)

    @staticmethod
    @lru_cache(maxsize=32)
    def _readlines(config_file):
        try:
            f = open(config_file)
            raw_config_file = f.readlines()
            f.close()
            return raw_config_file
        except Exception as e:
            raise FileException(
                f"An error occurred while trying to parse the following file:\n{config_file}\nError: {e}"
            )

    @classmethod
    def parse_from_lines(cls, lines_of_text):
        return cls.text_parser(lines_of_text).parsed_text

    @classmethod
    def parse_directives_from_lines(cls, lines_of_text):
        return cls.text_parser(lines_of_text).found_directives

    def _parse_directives(self, return_jumps=False):
        recursor = super(CoreFileParser, self)

        try:
            recursor.start_recursion()
        except RecursionError as re:
            raise RecursionException(
                "Recursion limit reached while parsing SSH directives. "
                "This may be due to circular `Include` references in the SSH config files. "
                "Consider decreasing the recursion depth limit or checking for circular references."
            ) from re

        parsed_directives = recursor.resolved_data

        if return_jumps:
            return recursor.recursion_jumps
        return parsed_directives

    @property
    def resolved_jumps(self):
        return self._parse_directives(return_jumps=True)

    def _raw_config(self):
        if not self._is_wildcard_path:
            return self._readlines(self._cf)

    def _parse_config(self):
        raw_config = self._raw_config()
        if raw_config:
            parsed_config = self.parse_from_lines(raw_config)
        else:
            parsed_config = raw_config

        return parsed_config

    def _file_data(self):
        file_data = {}
        cf = self._cf
        is_wc_path = self._is_wildcard_path
        data = None
        directives = None
        has_directives = False

        if not is_wc_path:
            data = self._parse_config()
            file_data.update({cf: data})

        if any((self._include_d, self._include_r)):
            # If 'include_directives' or 'include_recursive' is True,
            # we will parse the directives from the config file
            # and include them in the file data.
            directives = self._parse_directives()
            if directives:
                has_directives = True

            file_data.update(directives)

        if not any((data, self._include_empty, has_directives)):
            # If the config file is empty or does not exist,
            # we will not raise an exception if 'include_empty' is True
            # This allows us to still include the global directives
            # without raising an exception if the path is a wildcard path
            if not is_wc_path:
                raise EmptyDataException(
                    "The SSH config file is empty or could not be read."
                    "\nIf the file is not empty but contains directives, "
                    "try using 'include_directives=True' or 'include_empty=True' to bypass the exception."
                    f"\nFile: {cf}"
                )

        return file_data

    def _parse_all(self):
        all_parsed_configs = self._file_data()
        parsed_other_config = None

        if self._include_gc:
            # If 'include_all' is True, will include the other default SSH config file that may be empty
            # but still contains global directives.
            # E.g, /etc/ssh/ssh_config
            for config in DEFAULT_SSH_CONFIGS:
                if not Paths.is_equal(config, self._cf):
                    try:
                        # Attempt to parse the other default config file
                        parser = self.file_parser(
                            config,
                            include_directives=self._include_d,
                            include_empty=self._include_empty,
                            include_recursive=self._include_r,
                            recursion_depth=self._recursion_depth,
                        )
                        parsed_other_config = parser._file_data()
                    except Exception:
                        pass

                if not parsed_other_config and self._include_empty:
                    # If the config file is not valid or does not exist,
                    # we will create an empty host block for it
                    # This allows us to still include the global directives
                    # without raising an exception
                    parsed_other_config = {config: []}
                else:
                    all_parsed_configs.update(parsed_other_config)
        return all_parsed_configs

    @property
    def found_directives(self):
        return set(self._parse_directives().keys())

    @property
    def serialized_file(self):
        if self._sf is None:
            self._sf = DictSerializer.serialize_data(self._parse_all())
        return self._sf


class CoreArgMapper(ArgAnalyzer):
    def __init__(self, fp_or_text, **kwargs):
        super(CoreArgMapper, self).__init__(fp_or_text)
        self._args = fp_or_text
        self._kwargs = kwargs
        (self._resolved_jumps, self._found_directives, self._data) = self.__map__()

    def __map__(self):
        return self.map(self._org, **self._kwargs)

    @classmethod
    def __fparser(cls, fp, **kwargs):
        parser = CoreFileParser(fp, **kwargs)
        serialized_file = parser.serialized_file

        resolved_jumps = parser.resolved_jumps
        found_directives = parser.found_directives
        return resolved_jumps, found_directives, serialized_file

    @classmethod
    def map(cls, fp_or_text, **kwargs):
        def t_parser():
            ctp = CoreTextParser(
                text=fp_or_text,
                include_empty=include_empty,
                use_realtime_directives=use_realtime_d,
            )
            return NotImplemented, ctp.found_directives, ctp

        use_realtime_d = kwargs.pop("use_realtime_directives", False)
        include_empty = kwargs.get("include_empty", False)

        try:
            force_map = kwargs.pop("force_map", None)

            def f_parser(fp):
                return cls.__fparser(fp, **kwargs)

            if valid_str_value(force_map):
                # If 'force_map' is explicitly provided, use it to override the default
                # mapping behavior. This is particularly useful for testing purposes or
                # to manually enforce a specific parser type in cases where automatic
                # mapping may fail or yield incorrect results.
                #
                # Currently, the only supported values are "file" and "text", which enforces the use
                # of the file-based and text-based parsers.
                force_map = force_map.lower()
                if force_map in ("file", "text"):
                    if force_map == "file":
                        return f_parser(fp_or_text)
                    return t_parser()
                else:
                    raise ForceMapException(
                        f"Unsupported 'force_map' value: {force_map!r}. Expected 'file' or 'text'."
                    )

            arg_analyzer = ArgAnalyzer(fp_or_text)
            is_wildcard = arg_analyzer.is_wildcard_type()
            is_list_type = arg_analyzer.is_list_type()

            if arg_analyzer.is_config() and not is_wildcard:
                return f_parser(fp_or_text)

            if any(
                (is_wildcard, arg_analyzer.is_list_type(), arg_analyzer.is_str_type())
            ):
                config_dict = DictSerializer()
                found_directives = []
                if is_list_type:
                    for fp in fp_or_text:
                        if ArgAnalyzer._validate_fp(fp):
                            _rj, _directives, fp_data = f_parser(fp)
                            found_directives.extend(_directives)
                            config_dict.update(fp_data)

                if is_wildcard:
                    fp_or_text = [fp_or_text]

                # Resolved jumps for text-parser not implemented yet
                (_resolved_jumps, _found_directives, text_parser) = t_parser()

                if _found_directives:
                    for d in _found_directives:
                        _rj, _directives, d_data = f_parser(d)
                        found_directives.extend(_directives)
                        config_dict.update(d_data)

                if not text_parser._is_empty() or not config_dict:
                    # Insert the default key with its data
                    # if no data was parsed other than text input.
                    data = text_parser.parsed_data
                    config_dict.update(data)

                # Check if the default key exists in the configuration dictionary
                # Only proceed if ALL of the following conditions are met:
                if DEFAULT_KEY_NAME in config_dict and all(
                    (
                        # 1. The dictionary has more than one key (not just the default key)
                        len(config_dict) > 1,
                        # 2. The default key's value is empty
                        not config_dict[DEFAULT_KEY_NAME],
                    )
                ):
                    # Safely remove the default key since its empty
                    # and was mainly to be used as a placeholder.
                    config_dict.pop(DEFAULT_KEY_NAME)

                return _resolved_jumps, set(found_directives), config_dict
        except ArgException as ae:
            raise ArgException(
                f"Unsupported argument type for SSH config mapping. Expected a file path or text input, got: {ae!r}"
            )


__all__ = (
    "CoreArgMapper",
    "CoreTextParser",
    "CoreFileParser",
)
