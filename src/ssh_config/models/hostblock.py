import shlex
from functools import wraps

from ..utils.common import (
    ELLIPSIS,
    MATCH_HOST,
    STAR,
    add_indent,
    escape,
    escape_values,
    fix_expansion_host,
    host_matcher,
    host_to_regex,
    is_dict,
    is_iterable,
    is_negative_alias,
    is_string,
    match_host,
    match_host_to_block,
    repr_empty,
    type_name,
    valid_str_value,
)
from ..utils.exceptions import (
    HostBlockException,
)


class HostBlock(object):
    """
    Represents a single SSH host block configuration.

    This class is used to encapsulate SSH host configurations.
    It is initialized with a dictionary representing the host block,
    which MUST contain the 'Host' key with an iterable of host patterns.

    :Arguments:
    - host_block (dict): The raw host block configuration.

    :Host Block Structure:
    - The 'Host' (Union[Iterable, str]) key is required and must be a string, list, or tuple of host patterns.
    - The first item in the 'Host' list is considered the primary host.
    - Additional items (if any) are treated as aliases.
    - Negation is supported by prefixing a pattern with '!'.
    - The main host can be a wildcard pattern like '*', which indicates that this block is a configuration block for all hosts.

    :Example <host_block>:
    A valid host block might look like the following:

    ```python
    host_block = {
        "Host": ["*.example.com", "!backup.example.com"],
        "HostName": "192.168.100.20",
        "User": "admin",
        "IdentityFile": ["~/.ssh/id_rsa", "~/.ssh/id_ed25519"],
        "Port": "22",
        "ProxyJump": "jump.corp.internal",
        "ProxyCommand": "ssh -W %h:%p bastion1",
    }
    ```

    :Attributes:
    - `host` (list): List of host patterns, with the first being the main host.
    - `main_host` (str): The primary host pattern.
    - `aliases` (list): List of additional host aliases.
    - `negate` (list): List of negated host patterns (those starting with '!').
    - `is_global_block` (bool): True if the main host is '*', indicating a configuration block.
    - `profile` (dict): Dictionary containing all other SSH configuration parameters.

    :Methods:
    - `__repr__(as_config_lines=False)`: Returns a string representation of the host block.
    - `to_config_lines()`: Converts the host block into a list of configuration lines.
    - `add_alias(host_alias)`: Adds a new alias to the host block.
    - `get(key, default=None)`: Retrieves a value from the host block by key, returning `default` if the key is not found.
    - `update_profile(key, value)`: Updates or adds a key-value pair in the profile.
    - `pop_profile(key)`: Removes a key from the profile and returns its value, raising an error if the key does not exist.

    :Example Usage:
    ```python
    raw_host_block = {
        "Host": ["*.example.com", "git-server", "!backup.example.com"],
        "HostName": "192.168.100.20",
        "User": "admin",
        "IdentityFile": ["~/.ssh/id_rsa", "~/.ssh/id_ed25519"],
    }
    host_block = HostBlock(raw_host_block)
    print(host_block)

    # Accessing attributes
    print(host_block.main_host)  # '*.example.com'
    print(host_block.aliases)  # ['git-server']
    print(host_block.negate)  # ['!backup.example.com']
    print(host_block.is_global_block)  # False
    ```

    :Class Representation:
    - If only one host is present:
        - <HostBlock host=['*.example.com'] profile={...}>
    - If multiple hosts are present:
        - <HostBlock host=['*.example.com', '...'] profile={...}>
    - If the main host is a wildcard:
        - <HostBlock host=['*'] profile={...}>
    - If no profile is provided:
        - <HostBlock host=['*.example.com'] profile={}>
    """

    MAIN_ATTRIBUTES = [
        "aliases",
        "host",
        "is_global_block",
        "is_match_block",
        "main_host",
        "negate",
        "profile",
    ]

    def __init__(self, host_block):
        self._hb, self.is_match_block = self._validate_hostblock(host_block)

        if self.is_match_block:
            self.__b_key = "Match"
        else:
            self.__b_key = "Host"

        self.host = self._hb.pop(self.__b_key)
        self.main_host = self.host[0]
        self.aliases = self.host[1:]
        self.negate = [alias for alias in self.aliases if is_negative_alias(alias)]
        self.is_global_block = self.is_global_configuration(self.main_host)
        self.profile = {
            k: v if is_string(v) else v[0] if is_iterable(v) and len(v) == 1 else v
            for k, v in self._hb.items()
        }

        self._initiate_profile_attrs()

        self._all_attributes = None

    def __repr__(self, as_config_lines=False):
        if as_config_lines:
            return self.__str__()

        return "<{} {}={} profile={}>".format(
            type_name(self),
            self.__b_key.lower(),
            [self.main_host, ELLIPSIS] if len(self.host) > 1 else [self.main_host],
            repr_empty(self.profile),
        )

    def __str__(self):
        try:
            return " ".join(self.to_config_lines())
        except Exception:
            return self.__repr__(as_config_lines=False)

    def __getattribute__(self, name):
        try:
            return super(HostBlock, self).__getattribute__(name)
        except (AttributeError, TypeError):
            pass

    def __getitem__(self, key):
        try:
            return self.__getattribute__(key)
        except AttributeError as ae:
            raise HostBlockException(
                f"Key {key!r} not found in host block.\nAvailable options are: {self.MAIN_ATTRIBUTES}"
            ) from ae

    def check_instance(func):
        @wraps(func)
        def wrapper(self, other):
            if not self.is_hostblock(other):
                other = self.create_hostblock(other)
            return func(self.__len__(), other.__len__())

        return wrapper

    def __len__(self):
        return len(self.profile)

    @check_instance
    def __lt__(self, other):
        return self < other

    @check_instance
    def __le__(self, other):
        return self <= other

    @check_instance
    def __gt__(self, other):
        return self > other

    @check_instance
    def __ge__(self, other):
        return self >= other

    @classmethod
    def is_hostblock(cls, host):
        return isinstance(host, cls)

    @classmethod
    def create_hostblock(cls, raw_host_block):
        if not cls.is_hostblock(raw_host_block):
            raw_host_block = cls(raw_host_block)
        return raw_host_block

    @staticmethod
    def is_global_configuration(host):
        return host == STAR

    def _initiate_profile_attrs(self):
        for k, v in self.profile.items():
            setattr(self, k, v)

    @classmethod
    def _validate_hostblock(cls, raw_host_block):
        if cls.is_hostblock(raw_host_block):
            return raw_host_block

        if not is_dict(raw_host_block):
            raise HostBlockException(
                f"Host block must be a dictionary, got: {type_name(raw_host_block)}"
            )

        if not MATCH_HOST.search(escape_values(values=raw_host_block.keys())):
            raise HostBlockException("Host block must contain 'Host' or 'Match' key")

        # Make a copy of the original raw host block
        # to avoid modifying the original data.
        raw_host_block = raw_host_block.copy()

        if "host" in raw_host_block:
            raw_host_block["Host"] = raw_host_block.pop("host")

        if "match" in raw_host_block:
            raw_host_block["Match"] = raw_host_block.pop("match")

        host_key_val = raw_host_block.get("Host")
        match_key_val = raw_host_block.get("Match")
        if match_key_val:
            is_match_key = True
            b_key = "Match"
        else:
            is_match_key = False
            b_key = "Host"

        if not any((host_key_val, match_key_val)):
            raise HostBlockException(
                f"Host block must contain a value for 'Host' or 'Match' key, got: {list(raw_host_block.keys())}"
            )

        iterable_host = raw_host_block[b_key]

        if valid_str_value(iterable_host):
            iterable_host = [iterable_host]
            raw_host_block[b_key] = iterable_host

        if not is_iterable(iterable_host):
            raise HostBlockException(
                f"{b_key!r} value must be a list or tuple, got: {type_name(iterable_host)}"
            )

        if not all(filter(valid_str_value, iterable_host)):
            raise HostBlockException(
                f"{b_key!r} key is required in host block and cannot be empty."
            )

        return raw_host_block, is_match_key

    def _get_all_attributes(self):
        return self.MAIN_ATTRIBUTES + list(self.profile.keys())

    @staticmethod
    def unpack_hostblock(raw_host_block):
        if not raw_host_block:
            return

        if HostBlock.is_hostblock(raw_host_block):
            return raw_host_block

        valid_hb = HostBlock._validate_hostblock(raw_host_block)

        raw_host_block, match_status = valid_hb

        if is_dict(raw_host_block):
            raw_host_block = [raw_host_block]

        for key in raw_host_block:
            match_block = key.get("Match")
            if match_block:
                hosts = match_block
            else:
                hosts = key.get("Host")

            if is_string(hosts):
                hosts = [hosts]

            b_key = "Match" if match_status else "Host"
            negate = key.pop("Negate", "")
            if negate:
                if is_string(negate):
                    negate = [negate]

                hosts.extend(["!" + i for i in negate])

            key.setdefault("Profile", {})
            aliases = key["Profile"].pop("Aliases", "")

            if aliases:
                hosts.extend(aliases)

            new_data = key["Profile"].copy()
            new_data.update({b_key: hosts})
        return new_data

    def to_config(self):
        config_lines = ["{} {}\n".format(self.__b_key, " ".join(self.host))]

        for k, v in self.profile.items():
            values = [v] if is_string(v) else v
            indent_key = "" if k == "Comments" else k
            num_spaces = 3 if k == "Comments" else None

            config_lines.extend(
                add_indent(indent_key, val, num_spaces=num_spaces) for val in values
            )
        return config_lines

    def to_ini(self):
        profile = ["[{} {}]".format(self.__b_key, self.main_host)]
        kv_str = "{} = {}"

        for k, v in self.profile.items():
            values = [v] if is_string(v) else v
            profile.extend(
                val if k == "Comments" else kv_str.format(k, val) for val in values
            )

        return profile

    def to_yaml(self):
        def _space(key, x=4):
            return add_indent(key, num_spaces=x, indent_only=True)

        host = [_space('"{}"'.format(self.main_host), x=2)]
        profile = []

        for k, v in self.profile.items():
            indented_key = _space(k)
            if is_string(v):
                line = (
                    _space(v) if k == "Comments" else "{}: {}".format(indented_key, v)
                )
                profile.append(line)
            else:
                profile.append(indented_key)
                prefix = "" if k == "Comments" else "- "
                profile.extend(_space("{}{}".format(prefix, i), x=6) for i in v)

        host.extend(profile)
        return host

    def to_toml(self):
        profile = ["[{} {}]".format(self.__b_key, self.main_host)]

        for k, v in self.profile.items():
            values = [v] if is_string(v) else v

            if k == "Comments":
                profile.extend(values)
            elif is_string(v):
                profile.append("{} = {}".format(k, v))
            else:
                profile.append("{} = [".format(k))
                profile.extend(
                    add_indent("", val + ",", num_spaces=2) for val in values
                )
                profile.append("]")

        return "\n".join(profile)

    def to_hcl(self):
        profile = [
            '{} "{}" {{'.format(
                self.__b_key.lower(),
                " ".join(self.host) if self.is_match_block else self.main_host,
            )
        ]

        for k, v in self.profile.items():
            values = [v] if is_string(v) else v

            if k == "Comments":
                profile.append(add_indent("", " ".join(values), num_spaces=2))
            elif is_string(v):
                profile.append("  {} = {}".format(k, v))
            else:
                profile.append("{} = [".format(k))
                profile.extend(
                    add_indent("", val + ",", num_spaces=2) for val in values
                )
                profile.append("]")

        profile.append("}")

        return "\n".join(profile)

    def to_xml(self, header=None):
        return NotImplemented

    def to_jinja2(self):
        return NotImplemented

    def to_dict(self):
        return {
            self.__b_key: " ".join(self.host),
            **{
                k:
                # TODO: Keep directive values as lists
                " ".join(v) if not is_string(v) else v
                for k, v in self.profile.items()
            },
        }

    def to_json(self):
        import json

        return json.dumps(self.to_dict())

    def add_alias(self, host_alias):
        if host_alias not in self.host:
            self.host.append(host_alias)

    def get(self, key, default=None):
        try:
            return self.__getitem__(key)
        except HostBlockException:
            return default

    def check_profile_attrs(self, *, key="", value=""):
        def key_matches():
            return key and any(
                (
                    key in self._get_all_attributes(),
                    self.get(key),
                    match_host_to_block(key, profile.keys()),
                )
            )

        def value_matches():
            values = profile.values()
            return value and any(
                (match_host_to_block(value, values), host_matcher(value, values))
            )

        key = key if valid_str_value(key) else ""
        value = value if valid_str_value(value) else ""
        profile = self.profile

        if not any((key, value)):
            raise HostBlockException(
                "At least one of 'key' or 'value' must be provided for query_hostblock."
            )

        _check = [any, all][all((key, value))]
        return _check((key_matches(), value_matches()))

    def valid_match_host(self, matchblock_host, use_fn_matcher=False):
        if any(
            (
                not valid_str_value(matchblock_host),
                not self.is_match_block,
                self.is_global_configuration(matchblock_host),
            )
        ):
            return

        org_mbh = matchblock_host

        if use_fn_matcher:
            return host_matcher(org_mbh, self.host)

        def _host_to_regex(__i):
            return host_to_regex(__i, with_prefixes=False)

        escape_mbh = "|".join(_host_to_regex(i) for i in shlex.split(org_mbh))

        split_mb_hosts = shlex.split(" ".join(self.host))
        return next(
            (
                m
                for m in split_mb_hosts
                if any(
                    (
                        match_host(escape_mbh, m),
                        match_host(escape_mbh, host_to_regex(m)),
                        match_host(escape_mbh, _host_to_regex(m)),
                        match_host(org_mbh, _host_to_regex(m)),
                    )
                )
            ),
            None,
        )

    def valid_host(self, host, use_fn_matcher=True):
        def __match_host(__host=None, advance_search=False):
            if advance_search:
                # Advanced search
                h = host_to_regex(__host, with_prefixes=False)
                v = fix_expansion_host(escape_values(s="|", values=hosts))
            else:
                h = fix_expansion_host("|".join(hosts))
                v = __host
            return match_host(h, v)

        if any(
            (
                not valid_str_value(host),
                self.is_global_configuration(host),
                self.is_global_block,
                self.is_match_block,
            )
        ):
            # Omit if the host is a:
            #   - global configuration (main host is '*')
            #     for the reason that it matches any host (is treated as a wildcard).
            #   - match block host, this is handled separately.
            return

        hosts = self.host

        if use_fn_matcher:
            return host_matcher(host, hosts)

        escaped_host = escape(host)
        return any(
            (
                host in hosts,
                escaped_host in hosts,
                __match_host(host),
                __match_host(host, advance_search=True),
                __match_host(escaped_host, advance_search=True),
            )
        )

    @property
    def all_attributes(self):
        if self._all_attributes is None:
            self._all_attributes = self._get_all_attributes()
        return self._all_attributes
