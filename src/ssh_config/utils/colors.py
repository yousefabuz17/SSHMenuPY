from ..utils.common import is_string

COLORS = {
    "black": "\033[30m",
    "red": "\033[31m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "blue": "\033[34m",
    "magenta": "\033[35m",
    "cyan": "\033[36m",
    "white": "\033[37m",
    "reset": "\033[0m",
}


def get_color(color="green") -> str:
    if not is_string(color):
        color = "green"
    color = color.lower()
    return COLORS.get(color, COLORS["green"])


def color_string(s, color=None) -> str:
    return "{}{}{}".format(get_color(color), s, get_color(color="reset"))


__all__ = ("COLORS", "get_color", "color_string")
