from ..models import HostBlock
from ..utils.stat_modules import add_write_permissions, has_write_permissions
from .core import _WriterFunctions


class SSHConfigWriter(_WriterFunctions):
    """
    SSHConfigWriter is a dedicated utility for safely writing OpenSSH client
    configuration files to disk. It ensures that the file system interactions
    respect permissions, file overwrite behavior, and formatting conventions.

    This class is typically used in conjunction with a configuration builder
    (e.g., `SSHConfigBuilder`) to serialize and persist structured SSH config
    data composed of Host blocks and optional `Include` directives.

    Parameters
    ----------
    - file_path (str): Absolute or relative path to the SSH configuration file.
    - overwrite (bool): Whether to overwrite the file if it's not empty. Defaults to False.

    Methods
    ------------
    - open_file():
        Opens the SSH config file for writing, handling file existence and
        overwrite logic. Raises a WriterException on unsafe writes.

    - write(host_blocks, include_directive_paths=None):
        Writes `Include` directives followed by Host blocks to the file.
        Handles permission elevation if required.

    - check_permissions():
        Verifies write access to the target file path.

    - add_permission():
        Attempts to add full write permissions to the file using system-level tools.

    - file_is_empty (property):
        Returns whether the target file is currently empty, with caching.

    Usage Example:
        >>> cw = SSHConfigWriter("/home/user/.ssh/custom_config", overwrite=True)
        >>> cw.write(host_blocks=my_blocks, include_directive_paths=["~/.ssh/includes/common"])

    Raises
    -------
    - WriterException: If file cannot be safely written or opened due to permission or state.
    """

    __slots__ = (
        "_file_path",
        "_overwrite",
        "_file_is_empty",
    )

    def __init__(self, file_path=None, *, overwrite: bool = False):
        self._file_path = self._check_fp(file_path)
        self._overwrite = overwrite
        self._file_is_empty = None

    def check_contents(self):
        """
        Checks if the SSH configuration file exists and is empty.
        """
        return self._check_file(self._file_path)

    def check_permissions(self):
        return has_write_permissions(self._file_path)

    def add_permission(self):
        add_write_permissions(self._file_path, all_permissions=True)

    def open_file(self):
        """
        Creates a file for writing the SSH configuration. If the file already exists
        and is not empty, an exception is raised unless `overwrite` is set to True.

        Returns:
            file: An open file object ready for writing SSH configuration.
        Raises:
            WriterException: If the file already exists and is not empty,
                unless `overwrite` is set to True.
        """
        return self._open_file(self._file_path, overwrite=self._overwrite)

    def write(
        self,
        host_blocks,
        *,
        include_directive_paths=None,
    ):
        with self.open_file() as p:
            if not self.check_permissions():
                # Check and add writing permissions
                self.add_permission()

            if include_directive_paths:
                for i in include_directive_paths:
                    p.writelines(i + "\n")
                p.write("\n")

            for hb in host_blocks:
                # Attempt to convert the raw dictionary
                # to a HostBlock instance if it isn't already.
                # Will raise an error if not validated.
                hb = HostBlock.create_hostblock(hb)

                p.writelines(hb.to_config_lines())
                p.write("\n")

    @property
    def file_is_empty(self):
        if self._file_is_empty is None:
            if not self.check_contents():
                self._file_is_empty = False
            else:
                self._file_is_empty = True
        return self._file_is_empty


__all__ = ("SSHConfigWriter",)
