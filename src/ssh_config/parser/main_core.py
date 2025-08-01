# =============================================================================
# Main SSH Configuration Core Module
# =============================================================================
#
# This module defines the central class (`MainCore`) used to orchestrate the
# parsing, building, analysis, recursion, and validation of SSH configuration files.
#
# It serves as the primary API layer that connects multiple subsystems and
# helper components related to SSH config processing. These subsystems include:
#   - Argument analyzers
#   - Directive mappers
#   - Real-time and static directive resolvers (recursion)
#   - Configuration file builders and writers
#   - Data analysis and serialization layers
#
# -----------------------------------------------------------------------------
#
# -----------------------------------------------------------------------------
# Integration:
# -----------------------------------------------------------------------------
#
# The `MainCore` class is intended to be subclassed or composed into a more
# specialized parser class. Its methods and properties are often called
# internally within the parser lifecycle or CLI tools built on top of it.
#
# -----------------------------------------------------------------------------


from ..builder.config_builder import SSHConfigBuilder
from ..directives.constants import OFFLINE_DIRECTIVES
from ..directives.realtime import RealTimeDirectives
from ..models import (
    ArgAnalyzer,
    DictSerializer,
    GlobalDirectives,
    HostBlock,
    HostBlockKey,
)
from ..recursive.resolver import Resolver
from ..timer import TimeObject
from ..utils.common import (
    DEFAULT_SSH_CONFIGS,
    ClassProperty,
    abs_path,
)
from ..writer.config_writer import SSHConfigWriter
from .cores import CoreArgMapper, CoreFileParser, CoreTextParser
from .properties import DataAnalyzer


class CoreParents(object):
    """
    Internal mixin class that consolidates references to all core components
    used by MainCore and its derived parser classes.

    This class provides direct access to all essential classes and modules involved
    in SSH configuration parsing, serialization, directive resolution, and data analysis.
    """

    _ArgAnalyzer = ArgAnalyzer
    _ArgMapper = CoreArgMapper
    _ConfigBuilder = SSHConfigBuilder
    _FileParser = CoreFileParser
    _TextParser = CoreTextParser
    _ConfigWriter = SSHConfigWriter
    _DataAnalyzer = DataAnalyzer
    _DictSerializer = DictSerializer
    _GlobalDirectives = GlobalDirectives
    _HostBlock = HostBlock
    _HostBlockKey = HostBlockKey
    _RealTimeDirectives = RealTimeDirectives
    _Resolver = Resolver
    _TimeObject = TimeObject


class MainCore(CoreParents):
    """
    Core orchestrator class for managing the parsing, analysis, validation, and
    generation of SSH configuration files.

    The `MainCore` class serves as the central access point for building, writing,
    and analyzing SSH configuration files. It provides unified access to supporting
    components such as directive analyzers, configuration builders/writers, and
    serializers, while exposing utility methods for validating paths, matching host
    blocks, and converting host glob patterns into regular expressions.

    This class is designed to handle complex, real-world SSH configurations that may
    include nested `Include` directives, wildcard paths, and global directives. It is
    capable of building new configurations from structured data, validating and hashing
    existing config files, and recursively resolving configuration paths in accordance
    with OpenSSH behavior.
    """

    # region ClassP
    @ClassProperty
    def dict_serializer(cls):
        return cls._DictSerializer

    @ClassProperty
    def default_directives(cls):
        """
        Returns a set of default SSH directives used in the SSH configuration.
        """
        return OFFLINE_DIRECTIVES

    @ClassProperty
    def default_configs(cls):
        return tuple(map(abs_path, DEFAULT_SSH_CONFIGS))

    @ClassProperty
    def home_ssh_config(cls):
        return cls.default_configs[1]

    # region ClassM
    @classmethod
    def create_hostblock(cls, host_block):
        return cls._HostBlock(host_block)

    @classmethod
    def create_hostblock_key(cls, key):
        return cls._HostBlockKey(key)

    @classmethod
    def glob_directives(cls, config_file):
        """
        This method is used to handle global directives such as `Include` and wildcard
        directives in the SSH configuration.
        """
        return cls._GlobalDirectives(config_file)

    @classmethod
    def get_directives(cls, config_file):
        return cls.glob_directives(config_file).directives

    @classmethod
    def get_wildcard_directives(cls, config_file):
        return cls.glob_directives(config_file).wildcard_directives

    @classmethod
    def get_realtime_directives(cls):
        return cls._RealTimeDirectives().realtime_directives

    @classmethod
    def config_writer(cls, file_path, *, overwrite=False):
        return cls._ConfigWriter(file_path, overwrite=overwrite)

    @classmethod
    def config_builder(
        cls, file_path, /, host_blocks=None, *, include_directive_paths=None
    ):
        return cls._ConfigBuilder(
            file_path, host_blocks, include_directive_paths=include_directive_paths
        )

    @classmethod
    def create_ssh_file(cls, fp):
        return cls.config_writer(fp, overwrite=True).open_file()

    @classmethod
    def build_ssh_file(
        cls,
        file_path,
        /,
        host_blocks=None,
        *,
        include_directive_paths=None,
        overwrite=False,
        parse_after_build=True,
        **parser_kwargs,
    ):
        """
        Builds an SSH configuration file from the provided host blocks and includes
        any specified directive paths. This method allows for the creation of a new
        SSH configuration file or the modification of an existing one.

        :param host_blocks: A list of host blocks to include in the SSH configuration.
        :param include_directive_paths: Optional; a list of paths to include directives.
        :param overwrite: If True, overwrites the existing SSH configuration file.
        :param parse_after_build: If True, parses the built configuration file after writing.
        :return: An instance of SSHConfigParser with the built configuration if `parse_after_build` is True,
                    otherwise returns the SSHConfigBuilder instance.
        :raises FileException: If the configuration file does not exist or is empty.
        :raises BuildException: If the SSH configuration file is still empty after writing.
        """

        cb = cls.config_builder(
            file_path,
            host_blocks=host_blocks,
            include_directive_paths=include_directive_paths,
        )
        build_config = cb.build(overwrite=overwrite)
        if parse_after_build:
            build_config = cls(cb.path, **parser_kwargs)
        return build_config


__all__ = (
    "CoreParents",
    "MainCore",
)
