from ..utils.common import is_int, s_suffix
from ..utils.warning import WarningSeverity
from .base_classes import _BaseDirective


class Resolver(_BaseDirective, WarningSeverity):
    """
    Resolver class for handling SSH configuration directives.
    This class extends the _BaseDirective class to provide functionality for
    recursively parsing and resolving SSH directives, particularly `Include` directives.
    It allows for the resolution of directives and their nested directives,
    enabling a comprehensive view of the SSH configuration structure.

    Args:
        use_recursion (bool): Whether or not to recursively resolve nested
            Include directives found within each parsed file.

    Properties:
        main_data (dict):
            Dictionary containing the parsed result of the main (root) directive.

        resolved_data (dict):
            Dictionary mapping each nested directive to its parsed contents.
            All entries are discovered and parsed recursively based on the initial directive.

    Methods:
        start_recursion(main_directive: Optional[str] = None) -> None:
            Initiates recursive parsing of all nested directives starting from the
            given directive. If not provided, the root directive is used.

    """

    __slots__ = (
        "_use_recursion",
        "_main_data",
        "_resolved_directives",
        "_r_jumps",
    )

    def __init__(self, use_recursion=False, recursion_depth=None):
        super(Resolver, self).__init__(self.file_parser, directive=self._cf)
        self._use_recursion = use_recursion
        self._recursion_depth = recursion_depth
        self._main_data = None
        self._resolved_directives = {}
        self._r_jumps = None

    def _base_directive(self, directive):
        return self.base_directive(self.file_parser, directive)

    def _check_machine(self):
        _cpu_count = self.get_cpu_count()
        warning_key, warning_levels = self.check_machine_severity()

        if any(
            (warning_key in ("low", "medium"), self.MIN_WARNING_CORES in warning_levels)
        ):
            self.warn(
                "Detected {} CPU core{} [category: {!r}].\n"
                "Parsing performance may be impacted when resolving recursive SSH Include directives.".format(
                    _cpu_count,
                    s_suffix(_cpu_count),
                    warning_key.capitalize(),
                )
            )

    def _validate_depth(self):
        if not is_int(self._recursion_depth) or self._recursion_depth < 1:
            self._recursion_depth = None

    def _recurse_directives(self, core):
        if not core.is_empty():
            if self._r_jumps is None:
                # Starting point
                self._r_jumps = 0

            for d in core.directives:
                if d in self._resolved_directives:
                    # Skip if already parsed
                    # Also helps with wildcard recursions for the same files
                    continue

                core.update_parsed()
                cd_data = self._base_directive(d).parsed_directive

                self._resolved_directives[d] = cd_data

                # Increment depth and recurse
                # Each increment indicates a jump into a new directive
                self._r_jumps += 1

                if self._use_recursion:
                    self._check_machine()
                    self._validate_depth()

                    if (
                        self._recursion_depth is None
                        or self._r_jumps < self._recursion_depth
                    ):
                        # Recursively parse nested directives
                        self.start_recursion(d)

    def start_recursion(self, main_directive=None):
        """
        Initiates recursive parsing of all nested directives starting from the
        given directive.

        Args:
            main_directive (Optional[str]): The directive to start recursion from.
                If None, the root directive is used.
        """
        if main_directive is None:
            main_directive = self._directive

        core_dir = self._base_directive(main_directive)
        self._recurse_directives(core_dir)

    @property
    def recursion_jumps(self):
        return self._r_jumps

    @property
    def main_data(self):
        """
        Parses the root directive and returns its main contents.
        """
        if self._main_data is None:
            self._main_data = {self._cf: self._parse_directive()}
        return self._main_data

    @property
    def resolved_data(self):
        """
        Returns a dictionary mapping each resolved directive to its parsed contents.
        This includes all directives discovered and parsed recursively based on the
        initial directive.
        """
        return self._resolved_directives


__all__ = ("Resolver",)
