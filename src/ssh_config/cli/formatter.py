from argparse import ArgumentDefaultsHelpFormatter, RawTextHelpFormatter


class CliFormatter(RawTextHelpFormatter, ArgumentDefaultsHelpFormatter):
    pass


__all__ = ("CliFormatter",)
