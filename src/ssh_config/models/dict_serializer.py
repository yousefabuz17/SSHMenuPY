from ..utils.common import (
    SENTINEL,
    ClassProperty,
    is_dict,
    is_iterable,
    type_name,
    valid_str_value,
)
from ..utils.exceptions import DataException
from ..utils.os_modules import AT_SYMBOL, COLON, SEPARATOR
from .hostblock import HostBlock
from .hostblock_key import HostBlockKey
from .hostblocks import HostBlocks


class DictSerializer(dict):
    """
    Represents a serialized SSH configuration as a dictionary.
    This class is used to manage SSH configurations in a dictionary-like format,
    allowing for easy access and manipulation of host blocks.

    :Arguments:
    - *args: Optional initial data to populate the dictionary.
    - **kwargs: Additional key-value pairs to add to the dictionary.

    :Purpose:
    - Normalize and store SSH configuration data in a structured format.
    - Convert raw string keys into `HostBlockKey` instances for
        consistent and unique key representation.
    - Provide efficient retrieval and manipulation of `HostBlock`
        objects grouped within `HostBlocks` containers.

    :Example Usage:
    ```python
    config_data = {
        'key': [<HostBlock host=['*'] profile={...}>, ...]
    }
    serialized_config = DictSerializer(config_data)
    # Key names are automatically converted to HostBlockKey instances.
    # E.g serialized_config['config::123abc'] will contain [<HostBlock host=['example.com'] profile={...}>, ...]
    print(serialized_config['config::123abc'])  # Access host blocks by key
    print(serialized_config)  # Print the entire serialized configuration
    print(serialized_config['::123abc']) # Access by key id without the config name
    print(serialized_config.find_key('example.com'))  # Find a host block by its name or id
    print(serialized_config.find_key('::123abc'))  # Find by id only
    print(serialized_config.pop('::123abc'))  # Remove and return the host block by id
    print(serialized_config.pop('example.com', default=None))  # Remove by host name with default value
    ```
    """

    def __init__(self, *args, **kwargs):
        _dict = {}

        if args:
            if len(args) > 1:
                raise TypeError(f"{type_name(self)!r} expected at most 1 argument")

            _dict.update(dict(args[0]))

        _dict.update(kwargs)
        sk = _dict.pop("serialize_key", True)

        # Normalize dictionary keys before initialization.
        # This step converts all input keys into `HostBlockKey` instances,
        # ensuring consistency and preventing lookup errors when performing
        # operations such as retrieval, updates, or serialization.
        super(DictSerializer, self).__init__(
            {k if not sk else self.convert_key(k): v for k, v in _dict.items()}
        )

    def __repr__(self):
        try:
            return "{{{}\n}}".format(
                "\n".join(
                    "{!r}:[\n{}]".format(
                        k,
                        "\n".join("    {},".format(None if not _v else _v) for _v in v),
                    )
                    for k, v in super(DictSerializer, self).items()
                )
            )
        except Exception:
            return super(DictSerializer, self).__repr__()

    __str__ = __repr__

    def __setitem__(self, key, value):
        key = self.convert_key(key)
        super(DictSerializer, self).__setitem__(key, value)

    def __getitem__(self, key):
        try:
            return super(DictSerializer, self).__getitem__(key)
        except Exception:
            pass

        try:
            found_key = self.find_key(key)
            return self[found_key[0]]
        except (AttributeError, TypeError, KeyError) as e:
            raise AttributeError(
                f"Key {key!r} not found in serialized configuration."
            ) from e

    def __contains__(self, key):
        try:
            return self.find_key(key, check_key_only=True)
        except Exception:
            return super(DictSerializer, self).__contains__(key)

    def __eq__(self, other):
        if is_dict(other) and not isinstance(other, DictSerializer):
            other = self.new(other)

        def unpack_keys(keys):
            return [k.id for k in keys]

        def unpack_values(items):
            return [j.to_dict() for _k, v in items.items() for j in v]

        return all(
            (
                unpack_values(self).__eq__(unpack_values(other)),
                unpack_keys(self).__eq__(unpack_keys(other)),
            )
        )

    def __ne__(self, value):
        return not self.__eq__(value)

    def max(self):
        return max((len(v) for _k, v in self.items()), default=0)

    @ClassProperty
    def new(cls):
        return DictSerializer

    @classmethod
    def is_serialized(cls, __dict):
        return isinstance(__dict, cls)

    @classmethod
    def convert_key(cls, key):
        return HostBlockKey.convert_key(key)

    @classmethod
    def create_hostblock(cls, raw_host_block):
        return HostBlock.create_hostblock(raw_host_block)

    def deepcopy(self):
        return self.new(super(DictSerializer, self).copy())

    @property
    def original_dict(self):
        return {k.path: v for k, v in self.items()}

    def fromkeys(self, iterable, value=None):
        return self.new({self.convert_key(k): value for k in iterable})

    def get(self, key, default=None):
        try:
            return self.__getitem__(key)
        except Exception:
            return default

    def get_key(self, key):
        found_key = self.find_key(key)
        if found_key:
            # (key, value) pair: returns the found key
            return next(iter(found_key))

    def setdefault(self, key, default=None):
        found_key = self.get_key(key)
        if found_key:
            key = self.convert_key(found_key)

        return super(DictSerializer, self).setdefault(key, default)

    def update(self, *args, **kwargs):
        return super(DictSerializer, self).update(self.new(*args, **kwargs))

    def pop(self, key, default=SENTINEL):
        _super_pop = super(DictSerializer, self).pop
        try:
            return _super_pop(key)
        except Exception:
            if self.__contains__(key):
                key = self.get_key(key)
                if key:
                    return _super_pop(key)
            else:
                if default is not SENTINEL:
                    return default

                if default is None:
                    return default
                else:
                    # Raise error from the parent class
                    self.__getitem__(key)

    def find_key(self, key, check_key_only=False):
        def _return_items(*__items):
            return True if check_key_only else __items

        if not valid_str_value(key):
            return

        for k, v in self.items():
            key_name = k.key_name
            key_path = k.path
            repr_id = k.repr_id
            key_id = k.id
            items = (k, v)

            if key in (
                key_name,  # <key>::@<full-id>
                key_path,  # <full-path>
                repr_id,  # <basename(path)>::@<id[:7]>
                key_id,  # <full-id>
            ):
                return _return_items(*items)

            if key.startswith((COLON, AT_SYMBOL)):
                k_id = key.lstrip(SEPARATOR)
                if key_id.startswith(k_id):
                    return _return_items(*items)

            for hostblock in v:
                items = (k, hostblock)
                if HostBlocks.validate_hbs(hostblock, key):
                    return _return_items(*items)

    def find_value(self, hostblock_host, main_key=None):
        if not hostblock_host:
            return

        def validate_hbs(h):
            return HostBlocks.validate_hbs(h, hostblock_host)

        if main_key:
            found_key = self.find_key(main_key)

            if not found_key:
                return

            _config, k_vals = found_key

            if not is_iterable(k_vals):
                k_vals = [k_vals]

            return next(map(validate_hbs, k_vals), None)
        else:
            for _config, hostblocks in self.items():
                return next(map(validate_hbs, hostblocks), None)

    @classmethod
    def serialize_data(cls, data):
        """
        Convert raw SSH configuration data into a fully structured
        `DictSerializer` instance.

        This method ensures all configuration entries are normalized and stored
        as `HostBlocks` containers, each containing multiple `HostBlock` objects
        representing individual host definitions.

        **Behavior:**
        - If `data` is already an instance of `DictSerializer`, it is returned unchanged.
        - Otherwise, raw data (dict or iterable) is validated and transformed into
        a consistent structure.
        - Each configuration entry (key) maps to a `HostBlocks` object.
        - Each `HostBlocks` container is populated with `HostBlock` instances
        created by unpacking raw host block definitions.
        - After population, `HostBlocks` is locked to enforce immutability.

        :param data: A dictionary or iterable of `(config_key, hostblocks)` pairs.
                    Example:
                    {
                        "config::abc123": [
                            {"Host": ["example.com"], "User": ["root"], "Port": ["22"]},
                            {"Host": ["db.internal"], "User": ["admin"]}
                        ]
                    }
        :return: A new `DictSerializer` instance containing fully serialized data.
        :raises DataException: If `data` is not iterable or has an invalid structure.

        :example:
        ```python
        raw_data = {"config::abc123": [{"Host": ["example.com"], "User": ["root"], "Port": ["22"]}]}
        serialized = DictSerializer.serialize_data(raw_data)
        print(serialized["config::abc123"])  # -> HostBlocks([...])
        ```
        """
        if cls.is_serialized(data):
            return data

        if not is_iterable(data):
            raise DataException(
                f"Data must be a valid iterable or dictionary, got: {type_name(data)}"
            )

        all_serialized_configs = {}

        if is_dict(data):
            data = data.items()

        for config, hostblocks in data:
            config_hostblocks = HostBlocks()
            config_hostblocks.unlock

            if hostblocks:
                config_hostblocks.extend(map(HostBlock.unpack_hostblock, hostblocks))

            config_hostblocks.lock
            all_serialized_configs[config] = config_hostblocks
        return cls.new(all_serialized_configs)
