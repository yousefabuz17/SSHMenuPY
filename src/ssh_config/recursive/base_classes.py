from ..models import GlobalDirectives
from ..utils.common import ClassProperty


class _BaseFunctions(object):
    """
    Base class providing utility functions for tracking and evaluating
    parsed SSH `Include` directives.

    This class is used to:
    - Track which directives have already been parsed
    - Determine if a directive is empty or already handled
    - Serve as a shared utility base for parsing workflows

    Attributes:
        PARSED_DIRECTIVES (set): Class-level set containing all parsed directives.

    Class Methods:
        _update_parsed(directive):
            Marks a directive as parsed to avoid redundant processing.

        _is_parsed(directive) -> bool:
            Checks if a given directive has already been parsed.

    Static Methods:
        _is_empty(directive) -> bool:
            Returns True if the given directive is empty (None or falsy).
    """

    PARSED_DIRECTIVES = set()

    @classmethod
    def _update_parsed(cls, directive):
        cls.PARSED_DIRECTIVES.add(directive)

    @classmethod
    def _is_parsed(cls, directive):
        return directive in cls.PARSED_DIRECTIVES

    @staticmethod
    def _is_empty(directive):
        return not directive

    @staticmethod
    def _get_directives(directive):
        return GlobalDirectives(directive).directives


class _BaseDirective(_BaseFunctions):
    """
    Abstract base class representing a single parsed SSH directive.

    This class encapsulates the logic for parsing and tracking the state
    of an individual directive (e.g., an `Include` path) during recursive
    SSH config processing. It builds on `_BaseFunctions` to support
    directive deduplication, lazy evaluation, and memoization.

    The directive is evaluated through a `file_parser` callable, which must
    return an object exposing a `_parse_config()` method. The parsed
    configuration data is memoized and returned on-demand.

    Attributes:
        file_parser (Callable): A parser class or callable responsible for
            processing the directive path.
        _directive (str): The raw directive string (e.g., an `Include` path).
        _directives (list | None): List of discovered directives from the parser.
        _parsed_directive (Any | None): Parsed configuration data from this directive.
        _has_been_parsed (bool): Internal flag to indicate if this directive has been parsed.

    Properties:
        directives (list): Lazily returns any further directives found within
            this directive's file (e.g., nested `Include`s).
        parsed_directive (Any): Lazily returns the parsed config object from
            invoking the directive's file parser.

    Methods:
        is_parsed() -> bool:
            Returns True if the directive has already been parsed, either
            by set-tracking or via internal flag.

        is_empty() -> bool:
            Returns True if the directive is None or evaluates to False.

        update_parsed():
            Marks this directive as parsed by adding it to the global parsed
            directive set, ensuring it is not processed again.

    Example:
        >>> directive = _BaseDirective(MyParser, "~/ssh/config.d/common.conf")
        >>> if not directive.is_parsed():
        ...     result = directive.parsed_directive
        ...     directive.update_parsed()

    Note:
        This class is typically used internally by recursive config parsers
        to avoid redundant parsing of the same `Include` paths and to support
        dynamic evaluation of directive content on-demand.
    """

    def __init__(self, file_parser, directive):
        self.file_parser = file_parser
        self._directive = directive
        self._directives = None
        self._parsed_directive = None
        self._has_been_parsed = False

    @ClassProperty
    def base_directive(cls):
        return _BaseDirective

    def _fileparse_directive(self):
        return self.file_parser(self._directive)

    def _parse_directive(self):
        fp_cls = self._fileparse_directive()
        d_data = fp_cls._parse_config()
        self._has_been_parsed = True
        return d_data

    def is_parsed(self):
        """
        Checks if the directive has been parsed by checking if it exists
        in the parsed directives set.
        """
        return self._is_parsed(self._directive) or self._has_been_parsed

    def is_empty(self):
        """
        Checks if the directive is empty by evaluating its truthiness.
        """
        return self._is_empty(self._directive)

    def update_parsed(self):
        """
        Updates the parsed state of the directive by adding it to the
        parsed directives set if it has not been parsed yet.
        This method should be called after the directive has been successfully parsed
        to ensure it is tracked and not processed again.
        If the directive is empty, it will still be added to the parsed set.
        """
        if not self.is_parsed():
            self._update_parsed(self._directive)

    @property
    def directives(self):
        if self._directives is None:
            self._directives = self._get_directives(self._directive)
        return self._directives

    @property
    def parsed_directive(self):
        if self._parsed_directive is None:
            self._parsed_directive = self._parse_directive()
        return self._parsed_directive


__all__ = ("_BaseFunctions", "_BaseDirective")
