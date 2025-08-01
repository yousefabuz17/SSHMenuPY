from ..utils.common import (
    abs_path,
    add_prefix,
    is_config_file,
    is_iterable,
    is_list,
    is_string,
    is_wildcard_path,
    type_name,
)
from ..utils.exceptions import ArgException
from .paths import Paths


class ArgAnalyzer(object):
    def __init__(self, fp_or_text=""):
        self._org = fp_or_text
        (
            self._fp_or_text,
            self._is_config,
            self._is_wildcard,
        ) = self._validate_arg(fp_or_text)

    def is_config(self):
        return self._is_config

    def is_wildcard_type(self):
        return self._is_wildcard

    def is_list_type(self):
        return is_list(self._org)

    def is_str_type(self):
        arg = self._org
        if self.is_list_type() and len(arg) == 1:
            arg = arg[0]
        return is_string(arg)

    @staticmethod
    def _validate_fp(fp):
        if Paths.is_paths(fp):
            fp = fp.path

        if is_config_file(fp):
            return abs_path(fp)

    def _validate_arg(self, arg):
        if not is_iterable(arg):
            raise ArgException(
                f"Argument must be a valid iterable or string, got: {type_name(arg)}"
            )

        if is_list(arg) and len(arg) == 1:
            arg = arg[0]

        valid_fp = self._validate_fp(arg)
        wc_path = is_wildcard_path(valid_fp)

        is_wildcard = False
        is_config = False

        if valid_fp:
            is_config = True
            if wc_path:
                is_wildcard = True
                valid_fp = self._validate_text([add_prefix(valid_fp)])
            return valid_fp, is_config, is_wildcard
        return self._validate_text(arg), is_config, is_wildcard

    @staticmethod
    def _validate_text(text):
        text_is_list = is_list(text)
        text_is_string = is_string(text)

        if not any((text_is_string, text_is_list)):
            raise ArgException(
                f"Text must be a string or a list of strings, got: {type_name(text)}"
            )

        if not text and text_is_string:
            return ""

        if text_is_list and not all(map(is_string, text)):
            raise ArgException(
                "All items in the list must be strings, got: {}".format(
                    [type_name(i) for i in text if not is_string(i)]
                )
            )

        return text
