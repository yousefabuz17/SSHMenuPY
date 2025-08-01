from typing import List

from ..models import DictSerializer, HostBlock
from ..utils.common import (
    MATCH_HOST_LINE,
    ClassProperty,
    add_prefix,
    is_dict,
    is_list,
    repr_empty,
    type_name,
    unpack_iterator,
    validate_idirectives,
)
from ..utils.exceptions import BuildException, DataException
from ..utils.os_modules import basename
from ..writer.config_writer import SSHConfigWriter


class SSHConfigBuilder(SSHConfigWriter):
    """
    SSHConfigBuilder provides a high-level interface for constructing, validating,
    and serializing OpenSSH client configuration files, including support for
    `Host` blocks and `Include` directives.

    It inherits from `SSHConfigWriter` to provide seamless integration between the
    building and writing stages of SSH config generation. This class is typically
    used in CLI tools or backend systems that programmatically manage SSH configurations.

    Parameters
    ----------
    - file_path (str): Absolute or relative path to the target SSH config file.
        If a directory is passed or the path ends with a slash, a default filename
        is automatically appended.
    - host_blocks (list[dict | HostBlock], optional): A list of host block definitions,
        either as raw dictionaries or pre-instantiated HostBlock objects.
    - include_directive_paths (list[str], optional): Paths to be injected at the top
        of the SSH config file using OpenSSH's `Include` directive.

    Properties
    ----------
    - path (str): The resolved absolute path to the SSH config file.
    - key_name (str): The derived basename or key label of the config.
    - id (str): A unique identifier for the config file path (e.g., a hash).
    - serialized_data (str): Final serialized SSH config string.
    - serialized_idirectives (list[str]): Serialized list of `Include` directive lines.

    Methods
    -------
    - build(*args, **kwargs):
        Finalizes and writes the SSH configuration file to disk. Validates host blocks,
        serializes config, and invokes the writer. Raises if the file remains empty.

    - create_file():
        Creates an empty file in write mode with overwrite enabled, respecting
        permission and directory safety.

    Raises
    ------
    - DataException: If host block input is invalid, not a list, or malformed.
    - BuildException: If the config file remains empty after a write attempt.

    Example
    -------
        >>> builder = SSHConfigBuilder(
        ...     file_path="~/.ssh/my_config",
        ...     host_blocks=[{"Host": "github", "HostName": "github.com"}],
        ...     include_directive_paths=["~/.ssh/includes/common"],
        ... )
        >>> builder.build()

    Notes
    -----
    This class delegates file writing to the `SSHConfigWriter` base class, but
    retains full control over config structure, path validation, and directive handling.
    """

    __slots__ = (
        "_hbs",
        "_idp",
        "_path",
        "_key_name",
        "_id",
        "_sd",
        "_sidp",
    )

    def __init__(self, file_path, /, host_blocks=None, *, include_directive_paths=None):
        super(SSHConfigBuilder, self).__init__(file_path)
        self._file_path = self._check_fp(self._file_path)
        self._hbs = self._validate_data(host_blocks)
        self._idp = validate_idirectives(include_directive_paths)

        self._path = None
        self._key_name = None
        self._id = None
        self._sd = None
        self._sidp = None

    def __repr__(self, basename_only=True) -> str:
        return "<{}(file={!r}, id={!r}, hostblocks={}, directives={})>".format(
            type_name(self),
            basename(self.path) if basename_only else self.path,
            self.id,
            repr_empty(self._hbs, container_type=list),
            repr_empty(self._idp, container_type=list),
        )

    def __str__(self) -> str:
        return super(SSHConfigBuilder, self).__str__()

    @ClassProperty
    def core_writer(cls):
        return SSHConfigWriter

    def _config_writer(self, overwrite=False):
        return self.core_writer(self._file_path, overwrite=overwrite)

    def _validate_data(self, host_blocks=None):
        if host_blocks is None:
            return

        if not is_list(host_blocks):
            raise DataException(
                f"Host blocks must be a list of dictionaries or HostBlock instances, got: {type_name(host_blocks)}"
            )

        # Validate each host block
        map(HostBlock._validate_hostblock, host_blocks)

        if is_dict(host_blocks[0]):
            # If the host blocks are dictionaries, serialize them
            host_blocks = unpack_iterator(HostBlock.create_hostblock, host_blocks)

        return host_blocks

    def _serialized_data(self, data=None):
        if data is None:
            data = {self._file_path: self._hbs}
        return DictSerializer.serialize_data(data)

    def _serialized_idirectives(self) -> List[str]:
        if self._idp:
            return [add_prefix(i) for i in self._idp if not MATCH_HOST_LINE.match(i)]

    def _get_sd_item(self, item):
        sd = self._serialized_data()
        serialized_path_key = list(sd.keys())[0]
        return getattr(serialized_path_key, item)

    def create_file(self) -> None:
        self._config_writer(overwrite=True).open_file()

    def build(self, overwrite=False):
        cw = self._config_writer(overwrite=overwrite)
        cw.write(self._hbs, include_directive_paths=self._idp)
        if cw.file_is_empty:
            raise BuildException(
                "The SSH config file is still empty after writing. Check the provided host blocks and directives."
            )
        return self

    @property
    def path(self):
        if self._path is None:
            self._path = self._get_sd_item("path")
        return self._path

    @property
    def key_name(self):
        if self._key_name is None:
            self._key_name = self._get_sd_item("key_name")
        return self._key_name

    @property
    def id(self):
        if self._id is None:
            self._id = self._get_sd_item("id")
        return self._id

    @property
    def serialized_data(self):
        if self._sd is None:
            self._sd = self._serialized_data()
        return self._sd

    @property
    def serialized_idirectives(self):
        if self._sidp is None:
            self._sidp = self._serialized_idirectives()
        return self._sidp


__all__ = ("SSHConfigBuilder",)
