from ..utils.colors import color_string
from ..utils.common import (
    add_indent,
    get_memory_address,
    repr_empty,
    s_suffix,
    set_delimiter,
    terminal_size,
    type_name,
)
from .main_core import MainCore


class SSHConfigParser(
    MainCore._ArgMapper,
    MainCore._DataAnalyzer,
    MainCore,
):
    """
    SSHConfigParser provides a high-level interface for parsing and interacting with
    OpenSSH configuration files, including advanced support for recursive includes,
    directive normalization, wildcard path expansion, host pattern matching, and structured serialization.

    This class enables reading, interpreting, and manipulating one or more SSH
    configuration files programmatically. It supports complex setups involving
    multiple included configuration files and custom host rules. The parser normalizes
    host blocks into structured representations and allows querying, manipulating, and
    serializing the configurations in a safe and predictable manner.

    Key-Features
    ----------
    - Parses global and host-specific directives from SSH config files
    - Recursively handles nested `Include` directives and wildcard includes
    - Serializes parsed data into structured host blocks with support for aliases and negations
    - Supports querying hosts, appending new host blocks, and inspecting host-level configurations
    - Automatically detects and uses default system and user SSH config paths
    - Enables alias resolution and configuration manipulation

    Parameters
    ----------
    fp_or_text : Union[str, list[str, ...], Path], optional
        - **str (path)**: Path to a configuration file (e.g., `~/.ssh/config`). Supports wildcards
            if `include_recursive=True`.
        - **str (raw text)**: If the string does not resolve to a path or is not a valid file, it is
            treated as raw SSH config content.
        - **list[str] (split lines)**: A list of raw SSH config lines as strings (e.g., from `readlines()`).
        - **list[str] (paths)**: A list of file paths (with optional wildcards), parsed together as multiple configs.

        ~~ This flexible input model allows use in both CLI tools and programmatic interfaces.

    repr_summary : bool, default=True
        If True, printing the object will return a rich summary of parsed configs.
    include_directives : bool, default=True
        Whether to parse directive values from the config files.
    include_global_config : bool, default=False
        If True, includes system-wide configs (e.g., `/etc/ssh/ssh_config`) alongside
        user-level config.
    include_empty : bool, default=False
        If True, includes configs that are empty or do not contain host blocks.
    include_recursive : bool, default=False
        If True, recursively resolves all nested `Include` directives.
    use_realtime_directives : bool, default=False
        If True, retrieves and validates directives from a real-time source (e.g., GitHub).
    time_process : bool, default=False
        If True, enables precise timing measurement of the parsing process.
    **time_kwargs : dict, optional
        Additional keyword arguments for the timer, such as `timeout`, `warn_after`, and `warn_interval`.
        These control how long the parser will wait before issuing warnings or timing out.
    warn_after : float, default=3.0
        The time (in seconds) after which a warning will be issued if parsing takes too long.
    warn_interval : float, default=1.0
        The interval (in seconds) at which warnings will be repeated if parsing continues to take time.
    timeout : float, optional
        The maximum time (in seconds) to wait for the parsing process to complete before raising a timeout error.
        If None, no timeout is applied and the process will run until completion or until all files are parsed.

    Attributes
    ----------
    data : dict
        A mapping of config file representations to their parsed host blocks.
    count : int
        Total number of config files processed.
    total_empty : int
        Number of config files that were empty or had no relevant blocks.
    total_parsed : int
        Total number of host blocks parsed across all configs.
    parsed_time : float
        Elapsed time (in seconds) taken to complete parsing, if enabled.

    Notes
    -----
    - Host block parsing is structured and includes support for negated patterns (`!host`).
    - When timing is enabled, parsing duration is stored in `parsed_time`.
    - Host directives are parsed, validated, and accessible via the `.data` property.
    - `Include` paths are normalized, validated, and resolved recursively (if enabled).
    - Realtime directive fetching can be used to validate against upstream OpenSSH changes.
    - Designed for integration in professional SSH tooling, CI/CD, security scanning, and dev environments.
    """

    __slots__ = (
        "_data",
        "_kwargs",
        "_time_process",
        "_repr_summary",
        "_all_main_hosts",
        "_all_match_blocks",
        "_all_configs",
        "_gb_configurations",
        "_count",
        "_total_empty",
        "_total_parsed",
        "_average_speed",
    )

    def __init__(
        self,
        fp_or_text="",
        *,
        repr_summary: bool = False,
        include_directives: bool = False,
        include_global_config: bool = False,
        include_empty: bool = False,
        include_recursive: bool = False,
        recursion_depth: int = None,
        use_realtime_directives: bool = False,
        force_map: str = None,
        time_process: bool = False,
        **time_kwargs,
    ):
        self._repr_summary = repr_summary
        self._time_parser(
            fp_or_text,
            super=self.__init,
            time_process=time_process,
            include_directives=include_directives,
            include_global_config=include_global_config,
            include_empty=include_empty,
            include_recursive=include_recursive,
            recursion_depth=recursion_depth,
            use_realtime_directives=use_realtime_directives,
            force_map=force_map,
            **time_kwargs,
        )

        # ======== MainCore._DataAnalyzer._DataProperties Methods =============
        self._memory_address = get_memory_address(self)
        self._all_main_hosts = None
        self._all_match_blocks = None
        self._all_configs = None
        self._gb_configurations = None
        self._count = None
        self._total_empty = None
        self._total_parsed = None
        self._average_speed = None

    def __repr__(self):
        """
        Return the official string representation of the internal data.
        """
        try:
            return "<{}({} File{}: {}, Address: {}{})>".format(
                type_name(self),
                self.count,
                s_suffix(self.count),
                repr_empty(
                    self.get_all_parsed_configs(full_path=False), container_type=list
                ),
                self._memory_address,
                ", Time: {:.6f}".format(self.parsed_time) if self._time_process else "",
            )
        except Exception:
            return "<{}(Data: {})>".format(
                type_name(self), repr_empty(container_type=list)
            )

    def __str__(self, repr_summary=None):
        """
        Return the informal string representation of the internal data.

        If `repr_summary` is provided, it will be used to generate a summary of the
        parsed configurations. If not provided, the instance variable `_repr_summary`
        will be used to determine whether to generate a summary or return the default
        representation.
        """

        if repr_summary is None:
            # Use the instance variable if not provided
            # This allows overriding the default behavior when printing
            # the object directly
            repr_summary = self._repr_summary

        if not repr_summary:
            # If no summary is requested, return the default representation
            # This is useful for printing the object directly to save resources
            return self.__repr__()

        try:
            __name = type_name(self)
            width = (len(__name) + terminal_size()) // 2
            prefix = "{} Summary".format(__name).center(width, "=")

            lines = ["", prefix]

            for config, hostblocks in self.data.items():
                hb_len = len(hostblocks)
                num_directives = config.num_directives

                config_repr = config.__repr__()

                if hb_len or config.has_directives:
                    # Only count configs with hostblocks or directives
                    cf_color = color_string(config_repr)
                else:
                    cf_color = color_string(config_repr, color="red")

                config_summary = "{} hostblock{}, {} directive{}".format(
                    hb_len, s_suffix(hb_len), num_directives, s_suffix(num_directives)
                )

                lines.append(
                    add_indent(
                        "•",
                        cf_color.replace("'", ""),
                        set_delimiter(config_summary),
                        indent_only=True,
                    )
                )

            lines.extend(
                [
                    f"Memory Address: {self._memory_address}",
                    f"Number of Configurations: {self.count}",
                    f"Empty Configurations: {self.total_empty}",
                    f"Total Parsed: {self.total_parsed}",
                ]
            )

            if self._time_process:
                lines.extend(
                    [
                        "Time Completed: {:.6f} seconds".format(self.parsed_time),
                        "Avg. Speed: {:.2f} files/sec".format(self.average_speed),
                    ]
                )

            lines.extend(["".center(width, "="), ""])
            full_str = "\n".join(lines)
            return full_str
        except Exception:
            return self.__repr__()

    def __init(self, *args, **kwargs):
        super(SSHConfigParser, self).__init__(*args, **kwargs)

    # =========== MainCore.CoreArgAnalyzer Properties =============
    @property
    def kwargs(self):
        """
        Returns the keyword arguments used to initialize the parser.
        This includes options like `include_directives`, `include_global_config`,
        `include_empty`, `include_recursive`, and `use_realtime_directives`.
        These options control how the SSH configuration files are parsed and processed.
        """
        return self._kwargs

    @property
    def args(self):
        """
        Returns the positional arguments used to initialize the parser.
        This includes the file paths, raw text content or iterable of directives that were passed to the parser.
        """
        return self._args

    # =========== SSHConfigParser Methods =============
    def summary(self):
        """
        Returns a summarized string representation of the SSH configuration.
        """
        return self.__str__(repr_summary=True)

    @property
    def data(self):
        """
        Returns the parsed SSH configuration data as a serialized dictionary.
        The data structure is a mapping of configuration file representations to their
        parsed host blocks, including directives and other relevant metadata.
        """
        return self._data


__all__ = ("SSHConfigParser",)
