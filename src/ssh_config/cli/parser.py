from argparse import ArgumentParser

from ..parser.config_parser import SSHConfigParser
from ..utils.common import is_config_file, is_list, popen, terminal_size
from .formatter import CliFormatter
from .functions import (
    all_metadata,
    get_kwargs_from_args,
    has_flag,
    project_root_file,
    read_sys,
    store_true,
)


def cli_parser(
    default_args=None,
    repr_results=True,
):
    arg_parser = ArgumentParser(
        description=(
            "Command-line interface for the `SSHMenuPY` project.\n\n"
            "This tool provides functionalities for parsing and analyzing SSH configuration files, "
            "along with access to project metadata and timing options.\n"
            "Supports flexible input formats and optional behaviors controlled via flags."
        ),
        formatter_class=CliFormatter,
    )

    # ─────────────── Main ArgParser ───────────────
    ap_true = store_true(arg_parser.add_argument)
    ap_true(
        "--run-tests",
        help="Run the project's test suite to ensure everything is functioning correctly.",
    )

    # ─────────────── Metadata Flags ───────────────
    ap_true("--author", help="Print the name of the author of the 'SSHMenuPY' project.")
    ap_true("--copyright", help="Display the copyright notice.")
    ap_true("--readme", help="Print the content of the project's README.md file.")
    ap_true("--license", help="Print the full LICENSE.md file.")
    ap_true(
        "--license-type", help="Show the short license identifier (e.g., MIT, GPLv3)."
    )
    ap_true("--url", help="Show the project’s homepage or repository URL.")
    ap_true("--version", help="Print the current version of 'SSHMenuPY'.")

    # ─────────────── SSHConfigParser Flags ───────────────
    ap_true(
        "-s",
        "--summary",
        default=True,
        help="Display a summary of parsed SSH config blocks including host counts, directives, and more.",
    )
    ap_true(
        "-d",
        "--directives",
        help="Enable parsing of nested 'Include <path>' directives in the SSH config.",
    )
    ap_true(
        "-g",
        "--global-config",
        help="Include system-wide SSH config files (e.g., /etc/ssh/ssh_config, ~/.ssh/config).",
    )
    ap_true("-e", "--empty", help="Allow processing of empty SSH configuration files.")
    ap_true(
        "-r",
        "--recursive",
        help="Recursively follow and parse included config files or directories.",
    )
    ap_true(
        "-l",
        "--recursive-depth",
        help="Set the maximum depth for recursive parsing of included files or directories.",
    )
    ap_true(
        "-u",
        "--use-realtime",
        help="Enable real-time directive evaluation for more accurate but potentially slower parsing.",
    )

    # ─────────────── TimeObject Flags ───────────────
    ap_true(
        "-t",
        "--time-process",
        help="Print how long the parsing operation takes (wall time in seconds).",
    )
    ap_true(
        "-w",
        "--warn-after",
        help="Print a warning if parsing exceeds this number of seconds.",
    )
    ap_true(
        "-i",
        "--warn-interval",
        help="Set interval (in seconds) to repeatedly warn if parsing is taking too long.",
    )
    ap_true(
        "-o",
        "--timeout",
        help="Abort parsing entirely if it takes longer than the specified timeout (in seconds).",
    )

    # ─────────────── Main Parsing Flag ───────────────
    arg_parser.add_argument(
        "-x",
        type=str,
        default=SSHConfigParser.home_ssh_config,
        required=False,
        metavar="FILE_OR_TEXT",
        nargs="*",
        help=(
            "One or more SSH configuration sources to parse. Accepted input types:\n"
            "  - File path: Direct path to a config file (e.g., ~/.ssh/config)\n"
            "  - Glob pattern: Wildcard-based paths (e.g., /etc/ssh/*config, ~/configs/*.conf)\n"
            "  - Raw string: Inline config block (e.g., 'Host x\\n  HostName 1.2.3.4')\n"
            "  - Include directive: Lines starting with 'Include' to resolve recursively\n\n"
            "  - Raw string + raw string: Inline multiple raw strings together (e.g., 'Host x\\n  HostName 1.2.3.4' 'Include *config')\n"
            "  - Raw string + raw string + Paths: Inline multiple raw strings together (e.g., 'Host x\\n  HostName 1.2.3.4' 'Include *config' '~/.ssh/*config')\n"
            "Usage Notes:\n"
            "  - Whitespace-containing or multiline values must be quoted\n"
            "  - Glob inputs should be quoted to avoid shell expansion errors\n"
            "  - You can mix files, globs, raw strings, and Include lines freely\n\n"
            "Examples:\n"
            "  -x '~/.ssh/config'\n"
            "  -x '/etc/ssh/config*'\n"
            "  -x '$(cat ~/.ssh/config)'\n"
            "  -x 'Host proxy\\n  HostName proxy.local'\n"
            "  -x 'Host proxy\\n  HostName proxy.local' '[Include?] proxy/*'\n"
            "  -x /ssh/configs/* /etc/ssh/*.conf /ssh/configs/extra_config\n"
            "  -x Include /etc/ssh/config Include ~/.ssh/extra_config\n"
            "  -x 'Host proxy\\n  HostName proxy.local' \"proxy/*\" ~/.ssh/config\n"
        ),
    )

    # ─────────────── Main Analyzing Flag ───────────────
    ap_true(
        "--analyze",
        required=False,
        help=(
            "This command provides a comprehensive analysis of SSH configuration files, "
            "including nested directives and summary statistics. It can handle both file paths "
            "and inline configuration strings. "
            "The analysis includes detailed information such as:\n"
            "  - Memory address of the parsed object\n"
            "  - Time taken to parse the configuration\n"
            "  - Total number of empty lines and parsed lines\n"
            "  - Count of all main hosts and configurations\n"
            "  - List of all main hosts and configurations\n"
            "  - Global configurations and directives\n"
            "  - Conversion of the parsed configuration to a dictionary\n"
            "  - Visualization of proxyjump relationships as a graph\n"
            "Usage:\n"
            "  - Use with the `-x` flag to specify the SSH configuration source(s)\n"
            "  - Can be combined with other flags like `--summary`, `--directives`, etc.\n"
            "  - `sshm_py --analyze --summary -x ~/.ssh/config`\n"
            "  - `sshm_py --analyze --directives -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --analyze --to-dict -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --analyze --draw-proxyjump-graph -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --analyze --memory-address --parsed-time -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --analyze --total-empty --total-parsed -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --analyze --count --all-main-hosts --all-configs -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --analyze --global-configurations -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
            "  - `sshm_py --find-value \"HostMachine\" main_key=::@19a754d --count --memory -x 'Host proxy\\n  HostName proxy.local' 'Include /etc/ssh/config'`\n"
        ),
    )

    # ─────────────── SSHConfigParser Property Methods (no-arg/kwargs) Methods ───────────────
    # The following flags will only work if 'analyze' is set to True
    ap_true("--memory-address")
    ap_true("--parsed-time")
    ap_true("--total-empty")
    ap_true("--total-parsed")
    ap_true("--count")
    ap_true("--all-main-hosts")
    ap_true("--all-match-blocks")
    ap_true("--all-configs")
    ap_true("--global-configurations")
    ap_true("--to-dict")
    ap_true("--draw-proxyjump-graph")

    # ────────────── SSHConfigParser Functions (requires args/kwargs) ───────────────
    arg_parser.add_argument(
        "--config-viewer",
        metavar="FORMAT_TYPE",
        choices=["config", "ini", "yaml", "yml"],
        help=(
            "View the full SSH configuration in the specified format.\n"
            "Choices:\n"
            "  config - original OpenSSH format\n"
            "  ini    - INI-style config layout\n"
            "  yaml   - YAML-style representation\n"
        ),
    )
    arg_parser.add_argument(
        "--query-match-block",
        metavar=("MATCHBLOCK_HOST", "INCLUDE_HOSTBLOCK=BOOL"),
        nargs=2,
        help="Query a single SSH Match block host by its name or alias.\n",
    )
    arg_parser.add_argument(
        "--query-match-blocks",
        metavar=("MATCHBLOCK_HOSTS", "INCLUDE_HOSTBLOCK=BOOL"),
        nargs="+",
        help="Query multiple SSH Matcb block hosts by name or alias.\n",
    )
    arg_parser.add_argument(
        "--query-host",
        metavar=("HOST", "INCLUDE_HOSTBLOCK=BOOL"),
        nargs=2,
        help="Query a single SSH host by its name or alias.\n",
    )
    arg_parser.add_argument(
        "--query-hosts",
        metavar=("HOSTS", "INCLUDE_HOSTBLOCK=BOOL"),
        nargs="+",
        help="Query multiple SSH hosts by name or alias.\n",
    )
    arg_parser.add_argument(
        "--query-hostblock",
        metavar=("KEY=STR", "VALUE=STR", "INCLUDE_HOSTBLOCK=BOOL"),
        nargs=3,
        help="Query configuration data for a host block by a specific key and/or value.\n",
    )
    arg_parser.add_argument(
        "--query-hostblocks",
        metavar=("HOSTBLOCK_KEYS_AND_VALUES", "INCLUDE_HOSTBLOCK=BOOL"),
        nargs="+",
        help="Query multiple host blocks by key or directive values.\n",
    )
    arg_parser.add_argument("--get-key", metavar="KEY", nargs=1)
    arg_parser.add_argument("--get", metavar="KEY", nargs=1)
    arg_parser.add_argument("--find-key", metavar=("KEY", "CHECK_ONLY=BOOL"), nargs="+")
    arg_parser.add_argument("--find-value", metavar=("HOSTBLOCK_HOST", "KEY"), nargs=2)
    arg_parser.add_argument("--has-configuration", metavar="KEY", nargs=1)
    arg_parser.add_argument("--has-configurations", metavar="KEYS", nargs="+")
    arg_parser.add_argument("--has-directives", metavar="KEY", nargs=1)
    arg_parser.add_argument("--analyze-key", metavar=("KEY", "ATTR"), nargs=2)

    # ────────────────────────Begin Parsing ──────────────────────────────

    args = arg_parser.parse_args(default_args)

    if args.run_tests:
        _pytest = popen(["pytest", "-vs"])
        _pytest.communicate()

    no_args = not all((bool(len(args.x)), args.analyze))

    if no_args:
        args.x = arg_parser.get_default("x")

    if args.x[0] in ("-", "{}"):
        # E.g:
        #   - cat ~/.ssh/config < python3 sshm_py -x -
        #   - python3 sshm_py -x {} < ~/.ssh/config
        args.x = read_sys()

    if len(args.x) == 1 and is_config_file(args.x[0]):
        args.x = args.x[0]

    # ─────────────── Check for Metadata Flags ───────────────
    metadata_keys = all_metadata(keys_only=True)
    for m in metadata_keys:
        # Check if the flag is a metadata key
        if has_flag(args, m):
            md_file = project_root_file(m)
            if repr_results:
                print(md_file)
                return
            return md_file

    time_process = args.time_process
    show_summary = args.summary
    ssh_parser = SSHConfigParser(
        fp_or_text=args.x,
        repr_summary=show_summary,
        include_directives=args.directives,
        include_global_config=args.global_config,
        include_empty=args.empty,
        include_recursive=args.recursive,
        use_realtime_directives=args.use_realtime,
        time_process=time_process,
        timeout=args.timeout,
        warn_after=args.warn_after,
        warn_interval=args.warn_interval,
    )

    analyze_results = {}
    if args.analyze:
        # If the 'analyze' flag is set, we will analyze the parsed data
        # and return the result based on the provided arguments.
        v_args = vars(args)
        l_keys = list(v_args.keys())
        anaylyze_args = l_keys[l_keys.index("analyze") + 1 :]

        for k in anaylyze_args:
            if all((bool(v_args[k]), has_flag(ssh_parser, k))):
                # Check if the flag is a property method or function of SSHConfigParser
                arg_result = getattr(ssh_parser, k)
                if callable(arg_result):
                    # If it's a function, we need to pass the arguments
                    func_args, func_kwargs = get_kwargs_from_args(v_args[k])
                    func_call = arg_result(*func_args, **func_kwargs)

                    if not is_list(func_call):
                        # If the function call returns a single value
                        # we need to wrap it in a list
                        # E.g, if the function returns a single string or number
                        func_call = [func_call]

                    zip_excluders = "analyze_key"

                    # Add the result of the function call
                    # E.g, {flag: result}
                    if all(
                        (
                            len(func_args) > 1,
                            not k.startswith("query"),
                            k not in zip_excluders,
                        )
                    ):
                        # Zip each arg with its corresponding value
                        analyze_results[k] = list(zip(func_args, func_call))
                    else:
                        analyze_results[k] = func_call
                else:
                    # If it's a property, just add the analyze_results
                    func_call = arg_result
                    analyze_results[k] = func_call

        if len(analyze_results) == 1:
            # Only one result was retrieved
            analyze_results = analyze_results.popitem()[1]

    if time_process:
        from ..utils.colors import color_string

        time_msg = color_string(
            "Successfully completed in {:.3f} seconds".format(ssh_parser.parsed_time),
            color="green",
        )
        print(time_msg)

    if not analyze_results and no_args:
        if show_summary and repr_results:
            # If no args are provided, return the parser object.
            # By default, it will print the summary
            print(ssh_parser)
            return
        return ssh_parser

    # ─────────────── Repr Analyzed Results ───────────────
    if repr_results:
        from pprint import pprint

        pprint(
            analyze_results,
            width=terminal_size(),
        )
        return

    return analyze_results


__all__ = ("cli_parser",)
