from ..utils.colors import color_string
from ..utils.common import (
    ClassProperty,
    is_int,
    is_string,
    type_name,
    unexpand_path,
)
from ..utils.os_modules import cpu_count


class WarningSeverity(object):
    """
    A utility class for classifying CPU core counts into severity levels
    to provide contextual performance warnings during SSH configuration parsing.

    This class is designed to help identify and warn users about potential
    performance issues when parsing large or deeply nested SSH configurations
    on underpowered machines. It classifies CPU core counts into defined
    severity bands

    Severity levels
    ---------------
    - LOW:        1–2 cores
    - MEDIUM:     3–6 cores
    - AVERAGE:    7–12 cores
    - HIGH:       13–23 cores
    - VERY_HIGH:  300 cores (expandable as needed)

    Core Features
    -------------
    - Dynamically categorize severity based on core count.
    - Query severity by category name or core count.
    - Automatically evaluate the current system's core severity level.
    - Log warning messages once per unique message using optional color formatting.

    Attributes
    ----------
    - `VERBOSE_MESSAGES` (set): Tracks already displayed messages to prevent duplicates.
    - `MIN_WARNING_CORES` (int): Minimum core count threshold to trigger warnings.
    - `LOW–VERY_HIGH` (range): Static ranges defining each severity level.

    Methods
    -------
    - `severities`: Returns a mapping of severity names to their corresponding ranges.
    - `check_by_cat`(category): Returns the range associated with the given category name.
    - `check_by_level`(level): Returns the category name corresponding to a numeric core count.
    - `_check_severity`(level): Resolves severity using either category name or core count.
    - `get_cpu_count`(): Returns the system's available CPU core count.
    - `check_machine_severity`(): Returns the system’s severity category and corresponding range.
    - `warn`(msg, color): Prints a colored warning message only once per unique message.

    Example:
        >>> WarningSeverity._check_severity(16)
        'high'

        >>> cat, cores = WarningSeverity.check_machine_severity()
        >>> print(f"CPU Category: {cat}, Core Range: {list(cores)}")

    """

    VERBOSE_MESSAGES = set()
    MIN_WARNING_CORES = 3

    LOW = range(1, 3)
    MEDIUM = range(3, 7)
    AVERAGE = range(7, 13)
    HIGH = range(13, 24)
    VERY_HIGH = range(24, 301)

    @ClassProperty
    def severities(cls):
        return {
            "low": cls.LOW,
            "medium": cls.MEDIUM,
            "average": cls.AVERAGE,
            "high": cls.HIGH,
            "very_high": cls.VERY_HIGH,
        }

    @classmethod
    def _check_severity(cls, level=None):
        if is_int(level):
            return cls.check_by_level(level)
        return cls.check_by_cat(level)

    @classmethod
    def check_by_cat(cls, category=None):
        df_val = cls.LOW
        if not is_string(category):
            category = df_val
        return cls.severities.get(category.lower(), df_val)

    @classmethod
    def check_by_level(cls, level, return_stacklevel=False):
        def _check_by_level(arg, l=1):
            if return_stacklevel:
                return l
            return arg

        keys = list(cls.severities.keys())
        if level in cls.VERY_HIGH:
            return _check_by_level(keys[-1])
        elif level in cls.HIGH:
            return _check_by_level(keys[3])
        elif level in cls.AVERAGE:
            return _check_by_level(keys[2], l=2)
        elif level in cls.MEDIUM:
            return _check_by_level(keys[1], l=3)
        else:
            return _check_by_level(keys[0], l=3)

    @classmethod
    def get_cpu_count(cls):
        return cpu_count()

    @classmethod
    def check_machine_severity(cls):
        _cpu_count = cls.get_cpu_count()
        cpu_cat = cls._check_severity(_cpu_count)
        cpu_range = cls.check_by_cat(category=cpu_cat)
        return cpu_cat, cpu_range

    @classmethod
    def get_stack_level(cls, level):
        level = cls._check_severity(level)
        return cls.check_by_level(level, return_stacklevel=True)

    @classmethod
    def warn(cls, msg="", stacklevel=1, color="yellow"):
        def formatwarning(msg, category, filename, lineno, line=None):
            return "{}:{}: {}: {}\n".format(
                unexpand_path(filename), lineno, type_name(category), msg
            )

        import warnings

        warnings.formatwarning = formatwarning

        if msg not in cls.VERBOSE_MESSAGES:
            cls.VERBOSE_MESSAGES.add(msg)
            if color:
                msg = color_string(msg, color=color)
            warnings.warn(msg, stacklevel=stacklevel, category=RuntimeWarning)

    @classmethod
    def raise_warning(cls, msg="", exception=None):
        if not exception:
            exception = Exception
        msg = color_string(msg, color="red")
        raise exception(msg)


__all__ = ("WarningSeverity",)
