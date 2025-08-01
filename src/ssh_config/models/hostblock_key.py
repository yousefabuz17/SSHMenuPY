from ..utils.common import (
    ClassProperty,
    hexdigest,
    is_config_file,
    make_private,
    search_separator,
    split_key,
    valid_str_value,
)
from ..utils.os_modules import SEPARATOR, basename
from .arg_analyzer import ArgAnalyzer
from .global_directives import GlobalDirectives


class HostBlockKey(str):
    """
    This class is used to create a unique identifier for a host block
    based on the configuration file path and its hash.

    :Arguments:
    - key (str): The path to the SSH configuration file (can be a regular string or a path-like object).

    :Purpose:
    - To create a unique key name for each host block based on the configuration file path.
    - Avoids name collisions by appending a hash of the key to the key name.
    - The key name is generated in the format `<key>@<hash>`, where `<hash>` is a short hash of the key.

    :Attributes:
        key_name (str): A unique name for the host block, combining the key and its hash.
        path (str): The absolute path to the configuration file.

    :Example Usage:
    ```python
    host_block_key = HostBlockKey("/path/to/ssh_config")
    print(host_block_key)  # Outputs: 'ssh_config@<hash>'
    print(host_block_key.key_name)  # Outputs: ssh_config@<hash>
    print(host_block_key.path)  # Outputs: /path/to/ssh_config
    ```
    """

    KEY_ATTRIBUTES = (
        "id",
        "path",
        "key_name",
        "repr_id",
    )
    OTHER_ATTRIBUTES = GlobalDirectives.MAIN_ATTRIBUTES

    __slots__ = tuple(map(make_private, KEY_ATTRIBUTES + OTHER_ATTRIBUTES))

    def __new__(cls, key=None):
        _new_super = super(HostBlockKey, cls).__new__

        if valid_str_value(key):
            config_id = cls.get_hex_id(key)
            config = cls._abs_path(key)
            identifier = cls.create_identifier(config, hash_id=config_id)
            obj = _new_super(cls, identifier)
            obj._id = config_id
            obj._path = config
            obj._key_name = identifier
            obj._repr_id = cls._repr_key(identifier)

            for k in cls.OTHER_ATTRIBUTES:
                priv_k = make_private(k)
                setattr(obj, priv_k, cls._get_directives(config, attr=k))

        else:
            obj = _new_super(cls)
            for attr in cls.__slots__:
                setattr(obj, attr, "")

        return obj

    def __repr__(self):
        return f"{self._repr_id!r}"

    def __str__(self):
        return f"{self.key_name!r}"

    def __bytes__(self):
        return self.key_name.encode("utf-8")

    def __hash__(self):
        return hash(self.id)

    def __len__(self):
        return len(self.path)

    def __eq__(self, value):
        return self.id == self.convert_key(value).id

    def __ne__(self, value):
        return not self.__eq__(value)

    def __contains__(self, directive):
        return directive in self.all_directives

    @ClassProperty
    def main_attributes(cls):
        return cls.KEY_ATTRIBUTES + cls.OTHER_ATTRIBUTES

    @classmethod
    def _repr_key(cls, key):
        key = split_key(key, return_with_id=True)
        if len(key) == 2:
            key, _id = key
        else:
            key = key[0]
            _id = ""
        return cls.create_identifier(key, hash_id=_id, full_id=False)

    @staticmethod
    def _get_directives(config, attr="directives"):
        try:
            gd = GlobalDirectives(config)
            return getattr(gd, attr)
        except Exception:
            pass
        return []

    @staticmethod
    def _abs_path(config):
        try:
            valid_cf = ArgAnalyzer._validate_fp(config)
        except Exception:
            valid_cf = None

        if not valid_cf:
            valid_cf = config

        return valid_cf

    @staticmethod
    def get_hex_id(key, full_value=True):
        return hexdigest(key, full_value=full_value)

    @classmethod
    def create_identifier(cls, config, hash_id=None, full_id=True):
        if any((search_separator(config), cls.is_hostblock_key(config))):
            return config

        config_base = None

        if is_config_file(config):
            config_base = basename(config)
            config = cls._abs_path(config)

        if hash_id is None:
            hash_id = cls.get_hex_id(config, full_value=full_id)

        if not full_id:
            hash_id = hash_id[slice(0, 7)]

        if config_base is None:
            config_base = config

        return "{}{}{}".format(config_base, SEPARATOR, hash_id)

    @classmethod
    def is_hostblock_key(cls, host):
        return isinstance(host, HostBlockKey)

    @classmethod
    def convert_key(cls, key):
        if not cls.is_hostblock_key(key):
            key = HostBlockKey(key)
        return key

    @property
    def key_name(self):
        return self._key_name

    @property
    def path(self):
        return self._path

    @property
    def repr_id(self):
        return self._repr_id

    @property
    def directives(self):
        return self._directives

    @property
    def wildcard_directives(self):
        return self._wildcard_directives

    @property
    def broken_directives(self):
        return self._broken_directives

    @property
    def has_directives(self):
        return self._has_directives

    @property
    def num_directives(self):
        return self._num_directives

    @property
    def all_directives(self):
        return self._all_directives

    @property
    def asdict(self):
        return {k: getattr(self, k) for k in self.main_attributes}

    @property
    def id(self):
        return self._id
