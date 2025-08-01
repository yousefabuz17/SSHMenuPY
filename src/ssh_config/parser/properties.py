# =============================================================================
# SSH Configuration Data Properties & Analysis Layer
# =============================================================================
#
# This file provides internal analytical support for the SSH configuration
# parsing framework. It defines supporting classes that help interpret and
# extract insights from parsed SSH config data, such as host blocks,
# configuration files, and host directives.
#
# The design follows a compositional inheritance model, where this analysis
# logic is isolated in dedicated classes and later injected into the main
# parser class (typically named `SSHConfigParser`) via inheritance.
#
# -----------------------------------------------------------------------------
# Design Notes:
# -----------------------------------------------------------------------------
#
# - `self.data` is expected to be dict(DictSerializer instance) where each key is a unique
#   identifier (file path::@<hash>) representing a parsed SSH config file,
#   and the value is a list (HostBlocks instance) of HostBlock instances.
#
# - This module is not standalone. It requires integration with the main parser.
#   Functions like `get_all_main_hosts()` or `get_all_configs()` must be defined
#   in the parent parser class for full functionality.
#
# - Time tracking via `self._parsed_time` is optional and should be set during
#   parsing using the utility function `time_obj()` from `utils.common`.
#
# -----------------------------------------------------------------------------


from ..utils.common import (
    fix_expansion_path,
    get_obj_default_kwargs,
    hexdigest,
    host_to_regex,
    is_config_file,
    is_file_empty,
    is_list,
    match_host,
    match_host_to_block,
    posix_to_string,
    regex_compile,
    search_separator,
    unexpand_path,
    unpack_set,
    valid_str_value,
    validate_idirectives,
    validate_path,
)
from ..utils.exceptions import (
    ArgException,
    DataException,
    DependencyException,
    EmptyDataException,
)
from ..utils.stat_modules import has_write_permissions


class _StaticUtils(object):
    """
    A collection of static utility methods for internal operations related to SSH config parsing
    and validation.

    This class provides stateless helper functions used throughout the SSHConfigParser framework.
    All methods are designed to be used without instantiating the class, and offer reusable
    functionality for path handling, regex operations, host matching, directive validation, and
    permission checking.
    """

    fix_expansion_path = staticmethod(fix_expansion_path)
    has_write_permissions = staticmethod(has_write_permissions)
    hexdigest = staticmethod(hexdigest)
    host_to_regex = staticmethod(host_to_regex)
    is_config_file = staticmethod(is_config_file)
    is_file_empty = staticmethod(is_file_empty)
    match_host = staticmethod(match_host)
    match_host_to_block = staticmethod(match_host_to_block)
    posix_to_string = staticmethod(posix_to_string)
    regex_compile = staticmethod(regex_compile)
    search_separator = staticmethod(search_separator)
    unexpand_path = staticmethod(unexpand_path)
    validate_idirectives = staticmethod(validate_idirectives)
    validate_path = staticmethod(validate_path)


class _DataMethods(object):
    """
    _DataMethods provides access to all fundamental container operations
    for the underlying `self.data` attribute.

    It exposes common dunder methods and functions so that the parent class behaves like a
    native container (e.g., dict-like), supporting indexing, iteration, membership checks,
    length queries, and string representations.

    All methods are proxied from `self.data`, which is expected to be an instance of
    `DictSerializer`.
    """

    def __iter__(self):
        """
        Return an iterator over the parsed config serialized keys of the internal data.
        """
        return self.data.__iter__()

    def __next__(self):
        """
        Return the next parsed configs from the internal iterator.
        """
        return self.data.__next__()

    def __len__(self):
        """
        Return the number of parsed configs in the internal data.
        """
        return self.data.__len__()

    def __getitem__(self, key):
        """
        Return the list of hostblocks associated with the given parsed config key.
        """
        return self.data.__getitem__(key)

    def __contains__(self, key):
        """
        Return True if the parsed config key exists in the internal data, False otherwise.
        """
        return self.data.__contains__(key)

    def __setitem__(self, key, value):
        """
        Set the value for the given key in the internal data.
        """
        self.data.__setitem__(key, value)

    def __eq__(self, other):
        """
        Check if the internal data is equal to another object.
        """
        return self.data.__eq__(other)

    def __ne__(self, value):
        """
        Check if the internal data is not equal to another object.
        """
        return self.data.__ne__(value)

    def max(self):
        return self.data.max()

    def clear(self):
        """
        Clears all parsed SSH configurations from the internal data store.
        """
        return self.data.clear()

    def copy(self):
        """
        Returns a shallow copy of the internal data.
        """
        return self.data.copy()

    def deepcopy(self):
        """
        Returns a deep copy of the internal data.

        This method creates a new instance of the internal data structure,
        ensuring that all nested objects are also copied.
        """
        return self.data.deepcopy()

    def keys(self):
        """
        Returns an iterable view of the keys in the internal data.
        """
        return self.data.keys()

    def values(self):
        """
        Returns an iterable view of the values in the internal data.
        """
        return self.data.values()

    def items(self):
        """
        Returns an iterable view of the key-value pairs in the internal data.
        """
        return self.data.items()

    def fromkeys(self, iterable, value=None):
        """
        Creates a new dictionary with keys from the given iterable and a specified value.
        """
        return self.data.fromkeys(iterable, value=value)

    def update(self, *args, **kwargs):
        """
        Updates the internal data with key-value pairs from another dictionary or iterable.
        """
        self.data.update(*args, **kwargs)

    def popitem(self):
        """
        Removes and returns a (key, value) pair from the internal data.
        """
        return self.data.popitem()

    def setdefault(self, key, default=None):
        """
        Sets the default value for a key in the internal data if it does not already exist.
        """
        return self.data.setdefault(key, default)

    def pop(self, key, default=None):
        """
        Removes and returns the specified configuration from the internal store.
        """
        return self.data.pop(key, default)

    def get(self, key, default=None):
        """
        Retrieves a configuration by key, returning a fallback if not found.
        """
        return self.data.get(key, default=default)

    def get_key(self, key):
        """
        Retrieves a configuration by key, raising an exception if not found.
        """
        return self.data.get_key(key)

    def find_key(self, key, check_only=False):
        """
        Searches for a specific key in all SSH config files.

        Parameters
        ----------
        key : str
            The key or host to search for.

        check_only : bool, optional
            If True, only checks config-level keys, not host-level data.

        Returns
        -------
        tuple
            (config_key, host_blocks) if found.
        """
        return self.data.find_key(key, check_key_only=check_only)

    def find_value(self, hostblock_host, main_key=None):
        """
        Finds a HostBlock with a matching host value, optionally within a specific config.

        Parameters
        ----------
        hostblock_host : str
            The host name or alias to match.

        key : str, optional
            An optional config identifier to narrow the search scope.

        Returns
        -------
        HostBlock | None
            The first matching HostBlock or None if not found.
        """
        return self.data.find_value(hostblock_host, main_key=main_key)


class _DataProperties(object):
    """
    _DataProperties provides analytical and structural metadata for the parsed SSH configuration data.

    This class offers introspective utilities and properties that expose detailed insights about
    the current SSH configuration state, including total host blocks, parsing duration,
    memory footprint, and configuration statistics such as empty files or valid host mappings.

    Intended to be mixed into higher-level classes (e.g., SSHConfigParser), it assumes the presence
    of `self.data` (a `DictSerializer` instance) and other supporting attributes
    like `_parsed_time`, `_count`, `_total_parsed`, `_total_empty`, etc.
    """

    def _time_parser(self, *args, **kwargs):
        from ..timer import TimeObject

        _super = kwargs.pop("super")
        self._time_process = kwargs.pop("time_process", False)

        # Retrieve the default keyword argument names from the TimeObject class constructor.
        to_kwargs = get_obj_default_kwargs(TimeObject.__init__)
        org_to_kwargs = to_kwargs.copy()

        # Remove any keys from `to_kwargs` that are also present in the caller's `kwargs`.
        # This efficiently filters out any set parameters for TimeObject.
        # The result helps determine whether any TimeObject-related kwargs are being used.
        to_kwargs.difference_update(kwargs)

        if self._time_process or to_kwargs.__lt__(org_to_kwargs):
            # If time_process is True or TimeObject kwargs were set, create a TimeObject
            timer = TimeObject(
                _super,
                *args,
                timeout=kwargs.pop("timeout", None),
                warn_after=kwargs.pop("warn_after", None),
                warn_interval=kwargs.pop("warn_interval", None),
                **kwargs,
            )
            timer._recursion_enabled = kwargs.get("include_recursive", False)
            timer.start()

            if self._time_process:
                # Only set parsed_time if time_process is True
                self._parsed_time = timer.duration
        else:
            _super(*args, **kwargs)

        if not hasattr(self, "_parsed_time"):
            # Initialize _parsed_time to None if 'time_process was not set,
            self._parsed_time = None

    def _get_total_parsed(self):
        return sum(
            1 for config, hb in self.data.items() if len(hb) or config.has_directives
        )

    def _get_total_empty(self):
        num_files = self.data.__len__()
        total_parsed = self._get_total_parsed()
        return num_files - total_parsed

    def _get_average_speed(self):
        if self._time_process:
            return self.count / self.parsed_time

    @property
    def memory_address(self):
        """
        Returns the memory address of the current instance.

        This can be useful when inspecting identity in memory for debugging
        or comparison purposes.
        """
        return self._memory_address

    @property
    def parsed_time(self):
        """
        Returns the total time taken to parse the SSH configuration(s), if available.
        This value is set only when `time_process=True` is used during initialization.

        """
        return self._parsed_time

    @property
    def total_empty(self):
        """
        Returns the total number of SSH configuration files that contain no
        valid HostBlocks or global directives.
        """
        if self._total_empty is None:
            self._total_empty = self._get_total_empty()
        return self._total_empty

    @property
    def total_parsed(self):
        """
        Returns the total number of SSH configuration files that contain
        at least one valid HostBlock or directive.
        """
        if self._total_parsed is None:
            self._total_parsed = self._get_total_parsed()
        return self._total_parsed

    @property
    def count(self):
        """
        Returns the total number of SSH configuration sources parsed,
        including main config and any files found via `Include` directives.
        """
        if self._count is None:
            self._count = self.data.__len__()
        return self._count

    @property
    def average_speed(self):
        if self._average_speed is None:
            self._average_speed = self._get_average_speed()
        return self._average_speed

    @property
    def resolved_jumps(self):
        return self._resolved_jumps

    @property
    def found_directives(self):
        return self._found_directives

    @property
    def all_main_hosts(self):
        """
        Returns a list of all `main_host` values found in the parsed HostBlocks.
        """
        if self._all_main_hosts is None:
            self._all_main_hosts = self.get_all_main_hosts()
        return self._all_main_hosts

    @property
    def all_match_blocks(self):
        if self._all_match_blocks is None:
            self._all_match_blocks = self.get_all_match_blocks()
        return self._all_match_blocks

    @property
    def all_configs(self):
        """
        Returns a list of all SSH configuration files parsed.

        This includes the primary configuration file as well as any files
        discovered via recursive `Include` directives.
        """
        if self._all_configs is None:
            self._all_configs = self.get_all_parsed_configs()
        return self._all_configs

    @property
    def global_configurations(self):
        """
        Returns a mapping of config keys to global configuration blocks.

        These blocks may represent global settings (i.e., not tied to a specific Host).

        E.g, Host *
        """
        if self._gb_configurations is None:
            self._gb_configurations = self.get_all_global_configurations()
        return self._gb_configurations

    @property
    def to_dict(self):
        """
        Converts the entire SSH configuration into a nested dictionary format.

        Each configuration key maps to an index-based mapping of its HostBlocks,
        where each HostBlock is serialized via `.to_dict()`.

        Returns:
            dict: A dictionary of the form:
                {
                    'config@id': {
                        1: {...},  # HostBlock #1
                        2: {...},  # HostBlock #2
                        ...
                    },
                    ...
                }
        """
        new_dict = {}
        for config, hostblocks in self.data.items():
            new_dict.setdefault(config, [])
            for h in hostblocks:
                new_dict[config].append(h.to_dict())
        return new_dict


class DataAnalyzer(
    _DataMethods,
    _DataProperties,
    _StaticUtils
    ):
    """
    DataAnalyzer provides a unified interface for analyzing and manipulating parsed SSH
    configuration data. It integrates container operations, computed properties, and high-level
    query utilities into a single, extensible mixin to support SSHConfigParser.

    This class is designed to work on top of `self.data`, a structured dictionary mapping config
    identifiers to lists of `HostBlock` instances. It enables dynamic introspection, querying,
    mutation, and visualization of SSH config files.

    Core Capabilities
    -----------------
    - **Container-like Behavior** (via `_DataMethods`)
      Provides indexing, iteration, membership testing, and string representation of `self.data`.

    - **Properties & Aggregates** (via `_DataProperties`)
      Summarizes file count, host count, config count, and lists all parsed keys.

    - **Mutation Utilities**
      - `append(host, host_block)`: Append a new `HostBlock` to an existing host entry.

    - **Formatted Output**
      - `config_viewer(format_type)`: Export SSH config in OpenSSH, INI, or YAML format.
      - `summary()`: Print a readable summary of all config blocks and statistics.

    - **Exploration & Analysis**
      - `get_all_parsed_configs()`: List all parsed SSH config identifiers.
      - `get_all_main_hosts()`: Extract all user-defined main hosts.
      - `get_all_global_configurations()`: Retrieve global configuration metadata.
      - `has_configuration(host)`: Check if a specific host block is a configuration block.

    - **Directive Inspection**
      - `get_directives_by_key(key)`
      - `get_wildcard_directives_by_key(key)`
      - `get_num_directives_by_key(key)`
      - `has_directives(key)`

    - **Host & Directive Queries**
      - `find_host_profile(attr)`: Filter HostBlocks containing a specific directive.
      - `query_host(host)`: Match hosts using alias, wildcard, or exact value.
      - `query_hosts(*hosts)`: Query multiple hostnames in a batch.
      - `query_hostblock(key)`: Match configs by a single SSH option.
      - `query_hostblocks(*keys)`: Query multiple directive keys at once.

    - **Visualization**
      - `draw_proxyjump_graph()`: Generate a directed graph of ProxyJump connections
        using NetworkX and Matplotlib.

    Intended Usage
    --------------
    This class is designed as a composition of utility behaviors and is not standalone.
    It is meant to be inherited by the primary SSHConfigParser class or equivalent,
    giving it robust introspection and transformation powers over SSH configuration data.

    Exceptions
    ----------
    Raises various exceptions including:
    - `ArgException`, `DependencyException`, `DataException`

    Example
    -------
    >>> parser = SSHConfigParser()
    >>> parser.load("~/.ssh/config")
    >>> parser.summary()
    >>> parser.query_host("github.com")
    >>> parser.draw_proxyjump_graph()
    """

    def update_data(self, fp_or_text="", **kwargs):
        """
        Re-parses the provided SSH config input and updates the internal data structure.

        This method accepts a new SSH configuration source (either a filepath or raw config text),
        re-parses it using the internal parser, and merges the resulting configuration into
        the existing `self.data` dictionary.

        This is commonly used to refresh the configuration state after editing or to include additional
        files dynamically using `Include` directives or manual reload logic.
        """
        parsed_arg = self._FileParser(fp_or_text, **kwargs).serialized_file
        self.data.update(parsed_arg)

    def append(self, host, host_block):
        """
        Appends a new HostBlock to an existing host entry in the SSH configuration.

        This method adds a validated `HostBlock` (either as a dictionary or pre-constructed
        instance) to the configuration entry identified by the given host. If the host
        does not already exist in the configuration, an exception is raised.

        Parameters
        ----------
        host : str
            The main host identifier to which the new block should be appended.

        host_block : dict | HostBlock
            The new host block to append. Can be provided as a raw dictionary or a
            `HostBlock` instance.
        """
        s_config = self.data
        host_block = s_config.create_hostblock(host_block)

        # Raise an exception if the host is not found
        s_config.__getitem__(host)

        config_host, _hostblocks = s_config.find_key(host)
        self.data[config_host].append(host_block)

    def config_viewer(self, format_type=""):
        """
        Returns a string-formatted view of the entire SSH configuration in the specified format.

        Supports multiple output formats for human-readable inspection or serialization,
        including OpenSSH-style `config`, INI-style, YAML and much more.

        Parameters
        ----------
        format_type : str, optional
            Output format for the configuration. Must be one of:
            "config" (default)
            "ini"
            "yaml" or "yml"
            "dict"

        Returns
        -------
        str
            The serialized SSH configuration string in the requested format.

        Raises
        ------
        ArgException
            If the specified format is unsupported.

        Examples
        --------
        >>> ssh_parser.config_viewer("config")
        >>> ssh_parser.config_viewer("yaml")
        """

        # Supported format mappings
        format_map = {
            "config": lambda: "\n".join(
                "".join(hb.to_config()) for v in self.data.values() for hb in v
            ),
            "ini": lambda: "\n\n".join(
                "\n".join(hb.to_ini()) for v in self.data.values() for hb in v
            ),
            "yaml": lambda: to_yaml(),
            "yml": lambda: format_map["yaml"](),
            "toml": lambda: "\n".join(
                hb.to_toml() + "\n" for v in self.data.values() for hb in v
            ),
            "hcl": lambda: "\n".join(
                hb.to_hcl() + "\n" for v in self.data.values() for hb in v
            ),
            "dict": lambda: {k: hb.to_dict() for k, v in self.data.items() for hb in v},
            "json": lambda: {k: hb.to_json() for k, v in self.data.items() for hb in v},
        }

        def to_yaml():
            try:
                import yaml

                return yaml.dump(format_map["dict"]())
            except Exception:
                return "Hosts:\n" + "\n\n".join(
                    "\n".join(hb.to_yaml()) for v in self.data.values() for hb in v
                )

        ft = format_type.lower() if valid_str_value(format_type) else "config"
        not_implemented_yet = ("xml", "jinja2")

        if ft in not_implemented_yet:
            return NotImplemented

        if ft not in format_map:
            raise ArgException(
                "Invalid format type specified. Supported formats are: {}".format(
                    ", ".join(format_map)
                )
            )
        return format_map[ft]()

    def get_all_parsed_configs(self, full_path=True):
        """
        Returns a list of all SSH configuration file identifiers.

        Parameters
        ----------
        full_path : bool, optional
            Whether to return the absolute file path (`True`) or just the identifier key (`False`).

        Returns
        -------
        list[str]
            All SSH config paths or keys currently loaded.
        """
        return [k.path if full_path else k for k in self.data]

    def get_all_main_hosts(self):
        """
        Returns a list of all primary host names across SSH configurations.

        Returns
        -------
        list[str]
            All main hosts found in user-defined (non-configuration) HostBlocks.
        """
        return [
            j.main_host
            for v in self.data.values()
            for j in v
            if not any((j.is_global_block, j.is_match_block))
        ]

    def get_all_match_blocks(self):
        return [j for v in self.data.values() for j in v if j.is_match_block]

    def get_all_global_configurations(self):
        """
        Returns a dictionary of SSH configuration metadata blocks.

        Extracts all `HostBlock` instances marked as `is_global_block`, which
        typically hold global or metadata information about the SSH config file.

        Returns
        -------
        dict
            A dictionary mapping config identifiers to configuration metadata blocks.
        """
        configurations = {}
        for config, hostblocks in self.data.items():
            for hostblock in hostblocks:
                if hostblock.is_global_block:
                    configurations[config] = hostblock
        return configurations

    def analyze_key(self, key, attr="directives"):
        """
        Internal utility to analyze and return specific attributes of a config key.

        Parameters
        ----------
        key : str
            The target key to search.

        attr : str
            The attribute to retrieve from the matched config object.

        Returns
        -------
        Any
            The requested attribute value from the matched config object.

        Raises
        ------
        ArgException
            If the key is invalid or not found.
        """
        # Raise an error from parent class
        self.__getitem__(key)

        config = self.get_key(key)
        main_attrs = config.main_attributes
        attr = attr.lower()

        if attr not in (main_attrs + ("all",)):
            raise ArgException(
                "Invalid attribute '{}' for config key '{}'. Available attributes: {}".format(
                    attr, key, ", ".join(main_attrs)
                )
            )

        if attr == "all":
            # Return all main attributes of the config
            return config.asdict
        return getattr(config, attr)

    def get_directives_by_key(self, key):
        """
        Returns all raw directive lines for a given SSH config identifier.

        Parameters
        ----------
        key : str
            The configuration key or identifier.

        Returns
        -------
        list[str]
            A list of raw directive lines defined in the config header.
        """
        return self.analyze_key(key)

    def get_wildcard_directives_by_key(self, key):
        """
        Returns a list of wildcard Include directives found in a specific SSH config.

        Parameters
        ----------
        key : str
            The config identifier to query.

        Returns
        -------
        list[str]
            Wildcard Include directives such as `Include *.conf`.
        """
        return self.analyze_key(key, attr="wildcard_directives")

    def get_broken_directives_by_key(self, key):
        return self.analyze_key(key, attr="broken_directives")

    def get_num_directives_by_key(self, key):
        """
        Returns the number of header-level directives in the specified SSH config.

        Parameters
        ----------
        key : str
            The config file identifier.

        Returns
        -------
        int
            Count of directives present in the config file header.
        """
        return self.analyze_key(key, attr="num_directives")

    def has_directives(self, key):
        """
        Checks if a given SSH config file contains any global directives.

        Parameters
        ----------
        key : str
            The config file identifier.

        Returns
        -------
        bool
            True if directives are present, otherwise False.
        """
        return self.analyze_key(key, attr="has_directives")

    def has_broken_directives(self, key):
        return self.analyze_key(key, attr="broken_directives")

    def has_configuration(self, host):
        # Raise an error from parent class
        self.__getitem__(host)

        _found_host, hostblocks = self.find_key(host)
        return any((hostblock.is_global_block for hostblock in hostblocks))

    def has_configurations(self, *hosts):
        return tuple(map(self.has_configuration, hosts))

    def query_match_block(
        self, matchblock_host, include_hostblock=True, use_fn_matcher=False
    ):
        return unpack_set(
            (
                config if not include_hostblock else (config, hb)
                for config, hostblocks in self.data.items()
                for hb in hostblocks
                if hb.valid_match_host(matchblock_host, use_fn_matcher=use_fn_matcher)
            )
        )

    def query_match_blocks(
        self, *matchblock_hosts, include_hostblock=True, use_fn_matcher=False
    ):
        def query_match_func(h):
            return self.query_match_block(
                h, include_hostblock=include_hostblock, use_fn_matcher=use_fn_matcher
            )

        return tuple(map(query_match_func, matchblock_hosts))

    def query_host(self, host, include_hostblock=True, use_fn_matcher=True):
        """
        Retrieves host blocks that match the given host name, including aliases and patterns.

        This method checks each HostBlock for explicit or wildcard matches against the provided
        host value. It accounts for wildcards (e.g., `*.example.com`), negations (`!`), and
        custom aliases. It can return config identifiers only or include matching HostBlocks.

        Parameters
        ----------
        host : str
            The host name to search for in SSH config blocks (e.g., `github.com`, `*.internal`).
        include_hostblock : bool, default=True
            If True, returns a tuple of (config_identifier, HostBlock) per match.
            If False, returns only the config_identifier.

        Returns
        -------
        set
            A set of matching config identifiers or (identifier, HostBlock) tuples.

        Example
        -------
        >>> ssh_parser.query_host("example.com")
        {
            ('config::gb22dda1', <HostBlock host=["example.com"] profile={"User": "user", ...}>)
        }

        >>> ssh_parser.query_host("example.com", include_hostblock=False)
        {'config::gb22dda1'}

        # Negated hosts will not match
        >>> ssh_parser.query_host("backup.example.com")
        set()

        # Wildcards will match subdomains
        >>> ssh_parser.query_host("test.example.com")
        {
            ('config::gb22dda1', <HostBlock host=["*.example.com"] profile={...}>),
            ('ssh_config::sf23422', <HostBlock host=["*.example.com"] profile={...}>)
        }
        """
        return unpack_set(
            (
                config if not include_hostblock else (config, hb)
                for config, hostblocks in self.data.items()
                for hb in hostblocks
                # Check if host matches any of its aliases (including wildcards)
                if hb.valid_host(host, use_fn_matcher=use_fn_matcher)
            )
        )

    def query_hosts(self, *hosts, include_hostblock=True, use_fn_matcher=True):
        """
        Queries multiple host names and returns all matches per host.

        This is a batch-processing wrapper over `query_host`, used to evaluate
        multiple hosts in a single call.

        Parameters
        ----------
        *hosts : str
            One or more host names to match.
        include_hostblock : bool, default=True
            Whether to include full HostBlock instances in the result.

        Returns
        -------
        tuple
            A tuple of query results for each host, where each element corresponds
            to the return value of `query_host`.

        Example
        -------
        >>> ssh_parser.query_hosts("example.com", "github.com")
        (
            {('config::gb22dda1', <HostBlock host=["example.com"] profile={...}>)},
            {('config::zxy913a2', <HostBlock host=["github.com"] profile={...}>)}
        )
        """

        def query_hosts_func(h):
            return self.query_host(
                h, include_hostblock=include_hostblock, use_fn_matcher=use_fn_matcher
            )

        return tuple(map(query_hosts_func, hosts))

    def query_hostblock(self, *, key="", value="", include_config=True):
        return unpack_set(
            (
                hb if not include_config else (config, hb)
                for config, hostblocks in self.data.items()
                for hb in hostblocks
                if hb.check_profile_attrs(key=key, value=value)
            )
        )

    def query_hostblocks(self, include_config=True, **keys_and_values) -> dict:
        """
        Batch-query SSH host blocks using multiple key-value directives.

        This method enables complex querying of SSH host blocks across all loaded configurations
        by dynamically submitting multiple key-value pairs. Each pair (e.g., `key1=value`, `value1=value`)
        is grouped by a shared numeric suffix and processed together as one query. The method is
        ideal for multi-condition filtering, such as retrieving all hosts that match specific
        combinations of directives (e.g., `User=bob` and `Port=22`).

        Parameters
        ----------
        include_config : bool, optional
            Whether to include the full `HostBlock` objects in the returned query results.
            If False, only the identifiers will be returned. Default is True.

        **keys_and_values : dict[str, str]
            Arbitrary number of SSH directive keys and values using a key-value syntax that
            must follow a specific pattern:
                - Keys must be of the format `keyN` or `valueN`, where N is a shared integer suffix
                indicating the pair grouping.
                - Example: key1="User", value1="bob", key2="Port", value2="22"

        Returns
        -------
        tuple[set[tuple[str, HostBlock]]]
            A tuple where each element represents a set of matches for one submitted key-value pair.
            Each set contains tuples in the form of:
                (config_file_id: str, matching_hostblock: HostBlock)

        Raises
        ------
        ArgException
            If a submitted key does not conform to the expected `keyN` or `valueN` format.

        Examples
        --------
        >>> ssh_parser.query_hostblocks(key1="User", value1="admin", key2="Port", value2="22")
        (
            {
                ('config::df23142', <HostBlock host=['dev1'] profile={'User': 'admin'}>),
                ...
            },
            {
                ('ssh_config::ws24225', <HostBlock host=['web1'] profile={'Port': '22'}>),
                ...
            }
        )

        Notes
        -----
        - The returned tuple's order corresponds to the numeric suffix (N) in keyN/valueN.
        - If only a directive key (keyN) is provided without a valueN, the query will match any host block
        containing that directive key regardless of its value.
        - This function delegates actual matching logic to `self.query_hostblock(...)` internally.
        """

        k_val_pair = {}
        kv_queries = {}
        for key, value in keys_and_values.items():
            # key = name: # [key|value]<int> (to be submitted together)
            # key<int>: <hostblock key>
            # value<int>: <value associated with the specified key (if applicable)>
            #   NOTE: <int> for value must match or else it will not query together

            idx_postfix = key.lstrip("keyvalue")
            if not idx_postfix.isdigit():
                raise ArgException(
                    "Invalid key format '{}'. Expected format: key1, value1, etc.".format(
                        key
                    )
                )

            valid_key = key.startswith("key") or key.startswith("value")
            if valid_key and key.endswith(str(idx_postfix)):
                k_val_pair.setdefault(idx_postfix, {})[key] = value

        for (
            idx,
            kvs,
        ) in k_val_pair.items():
            # Query each found key-value pair
            key_value = kvs.get("key{}".format(idx))
            associated_val = kvs.get("value{}".format(idx))

            kv_queries[idx] = self.query_hostblock(
                key=key_value, value=associated_val, include_config=include_config
            )
        return kv_queries

    def draw_proxyjump_graph(
        self,
        parsed_data=None,
        view=True,
        cleanup=True,
        output_format="pdf",
        output_path=None,
    ):
        """
        Visualizes ProxyJump relationships across SSH configurations as a directed graph.

        This method generates an interactive directed graph representing the logical
        flow of `ProxyJump` connections between SSH hosts, helping users understand
        jump-host topologies and connectivity chains. It uses NetworkX for graph construction
        and Matplotlib for visualization.

        If no `parsed_data` is provided, the method defaults to using the internal
        configuration data (`self.data`), which is expected to be a dictionary where
        each key is a config identifier (e.g., a file name or custom ID) and each value
        is a list of `HostBlock` instances.

        Each `HostBlock` must include a `main_host` attribute and optionally a `ProxyJump`
        value (either as a string or single-item list). An edge is drawn from the proxy
        to the destination host.

        Parameters
        ----------
        parsed_data : dict[str, list[HostBlock]], optional
            A dictionary mapping config identifiers to lists of `HostBlock` instances.
            If None, the method uses the current instance’s data (`self.data`).

        view : bool, optional
        Whether to open the generated graph after rendering. Default is True.

        output_format : str, optional
        The format to render the output graph. Default is 'pdf'.

        output_path : str, optional
        File path (without extension) to save the graph output. If None, a temporary file is used.


        Raises
        ------
        DependencyException
            If `Graphviz` is not installed.

        DataException
            If the input data does not contain valid HostBlock instances or no
            proxy relationships were found.

        Examples
        --------
        >>> ssh_parser.draw_proxyjump_graph()
        # Displays a graph:
        #   bastion --> app-gateway --> db.internal

        >>> ssh_parser.draw_proxyjump_graph(custom_data)
        # Visualize custom parsed SSH config proxy chains
        """
        try:
            from graphviz import Digraph
        except ImportError:
            raise DependencyException(
                "Graphviz is required to draw the proxy jump graph."
            )

        if parsed_data is None:
            parsed_data = self.data

        g = Digraph(format=output_format)
        g.attr(rankdir="LR", size="8,5")

        has_edges = False

        for _config, hostblocks in parsed_data.items():
            for hb in hostblocks:
                if not any((hasattr(hb, "is_global_block"), hasattr(hb, "main_host"))):
                    raise DataException(
                        "The provided data does not contain valid HostBlock instances."
                    )

                if not hb.is_global_block:
                    host = hb.main_host
                    proxy = hb.ProxyJump

                    if proxy:
                        if is_list(proxy) and len(proxy) == 1:
                            proxy = proxy[0]

                        g.edge(proxy, host)
                        has_edges = True
                    else:
                        g.node(host)

        if not has_edges:
            raise EmptyDataException(
                "No proxy jump relationships found in the provided data."
            )

        if output_path:
            g.render(filename=output_path, view=view, cleanup=cleanup)
        else:
            g.view(cleanup=cleanup)


__all__ = ("DataAnalyzer",)
