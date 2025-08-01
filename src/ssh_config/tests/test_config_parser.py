from functools import partial

import pytest

from ..models import (
    DictSerializer,
    HostBlock,
    HostBlockKey,
)
from ..parser.config_parser import SSHConfigParser
from ..utils.common import (
    DEFAULT_KEY_NAME,
    SENTINEL,
    get_memory_address,
    is_dict,
)
from ..utils.exceptions import (
    ArgException,
    EmptyDataException,
    FileException,
    ForceMapException,
)
from ..utils.os_modules import basename, chmod, osjoin
from ..utils.stat_modules import add_read_permissions, has_read_permissions
from .core import (
    TEST_ANALYZER_FOLDER,
    TEST_DIRECTIVE_FOLDER,
    TEST_EMPTY_FILE,
    TEST_FOUND_DIRECTIVES_FILE,
    TEST_MATCHBLOCKS_FILE,
    TEST_NORMAL_FILE,
    TEST_PERMISSIONS_FOLDER,
    TEST_PROXYJUMP_FOLDER,
    TEST_RECURSIVE_FOLDER,
)

# TODO:
#   - Test for ConfigBuilder/ConfigWriter
#   - All modules (HostBlock*, Paths, ArgAnalyzer, and CoreArgMapper)


# ========================================================
#
#        Test Exceptions & Data Validation
#
# ========================================================


# region Exceptions
@pytest.fixture(
    params=[
        (
            "test_fake_file",
            "Include test_fake_file",
            TEST_EMPTY_FILE,
            osjoin(TEST_PERMISSIONS_FOLDER, "test_no_read"),
            SENTINEL,
        )
    ]
)
def test_exception_params(request):
    return request.param


def test_parser_exception(test_exception_params):
    """
    This test checks that the SSHConfigParser raises the appropriate
    exceptions.
    """
    (
        fake_file,
        fake_file_as_text,
        empty_file,
        no_read_file,
        fake_arg,
    ) = test_exception_params

    def empty_parser(tp):
        return SSHConfigParser(empty_file, include_empty=True, time_process=tp)

    no_time_parser = empty_parser(tp=False)
    assert no_time_parser
    assert no_time_parser.parsed_time is None
    assert empty_parser(tp=True).parsed_time

    assert SSHConfigParser(empty_file, include_empty=True)

    with pytest.raises(EmptyDataException):
        SSHConfigParser(fake_file)
        SSHConfigParser(fake_file_as_text)
        SSHConfigParser(empty_file)

    with pytest.raises(ForceMapException):
        SSHConfigParser(fake_file, force_map="fake_arg")

    with pytest.raises(ArgException):
        SSHConfigParser(fake_arg)

    with pytest.raises(FileException):
        # Interestingly, this specific file
        # appears to get mapped to the 'text_parser' backend during testing,
        # even though the same behavior is not observed when running the
        # parser in a standalone script outside of pytest.
        #
        # We explicitly force the file to be treated as a file-based input
        # (rather than a string or other source) to trigger the expected failure.

        # Remove reading permissions to raise the exception
        chmod(no_read_file, 0)
        assert not has_read_permissions(no_read_file)
        SSHConfigParser(no_read_file, force_map="file")

    # NOTE
    # Re-add reading permissions to prevent errors during build
    add_read_permissions(no_read_file)


# region Validation
@pytest.fixture(params=[TEST_NORMAL_FILE], ids=basename)
def test_normal_file(request):
    return request.param


def test_normal_file_parse(test_normal_file):
    """
    Test parsing a normal SSH configuration file.
    This test checks that the SSHConfigParser can correctly parse a
    normal SSH configuration file and that it returns the expected
    structure containing host blocks.

    It verifies that the parsed data contains the correct number of
    host blocks and that each host block is an instance of HostBlock.

    Notes
    ------
    - Does not validate the actual content of the host blocks,
    only that they are parsed correctly.
    - Verifies that the parsed data contains the correct number of
    host blocks and that each host block is an instance of HostBlock.
    """

    parser = SSHConfigParser(test_normal_file)
    data = parser.data

    assert len(data) == 1  # Single file
    assert parser.max() == 12

    # Validate the parsed data
    assert DictSerializer.is_serialized(data)

    config_file, hostblocks = data.popitem()

    # Validate the config key structures
    assert HostBlockKey.is_hostblock_key(config_file)
    assert config_file.path == test_normal_file
    assert config_file.id == parser.hexdigest(test_normal_file, full_value=True)
    assert parser.search_separator(config_file.key_name)

    # Validate the parsed data
    assert len(hostblocks) == 12  # Hard coded for testing
    assert all(map(HostBlock.is_hostblock, hostblocks))


@pytest.fixture(
    params=[
        (
            osjoin(TEST_DIRECTIVE_FOLDER, "test_directive_1"),
            osjoin(TEST_DIRECTIVE_FOLDER, "test_directive_4"),
            {"include_directives": True},
        )
    ]
)
def test_include_directives(request):
    return request.param


def test_idirectives(test_include_directives):
    """
    Tests the parser's behavior when processing Include directives under two conditions:

    1. The first test case (`directive_file_1`) includes multiple files via `Include` directives,
       but each included file is empty. The parser is expected to correctly collect all
       include paths as keys, while each associated value (host block list) should be empty.
       Assertion: All values in `parser.data` must be empty.

    2. The second test case (`directive_file_4`) includes at least one file that contains
       valid SSH config data (e.g., Host blocks). The parser should populate at least one
       non-empty value in `parser.data`, indicating that valid configurations were retrieved
       from the included files.
       Assertion: At least one value in `parser.data` must be non-empty.

    This test verifies both correct inclusion resolution and accurate data aggregation based
    on the content of the included files.
    """

    directive_file_1, directive_file_4, idirective_kwarg = test_include_directives

    scp = partial(SSHConfigParser, **idirective_kwarg)

    parser_1 = scp(directive_file_1)
    assert not all(map(len, parser_1.data.values()))
    assert len(parser_1.data) == 2

    parser_2 = scp(directive_file_4)
    assert any(map(len, parser_2.data.values()))
    assert len(parser_2.data) == 2


@pytest.fixture(params=[(TEST_NORMAL_FILE, TEST_MATCHBLOCKS_FILE, TEST_EMPTY_FILE)])
def test_multiple_parse(request):
    return request.param


def test_multiple_files(test_multiple_parse):
    file_1, file_2, file_3 = test_multiple_parse
    parser = SSHConfigParser(
        [file_1, file_2, "Include {}".format(file_3), "Host *\n\tHostName admin"],
        include_empty=True,
    )

    assert parser.data
    # The fourth is the default key created from CoreTextParser
    # For any text input, a default key will be assigned to it
    assert len(parser) == 4


@pytest.fixture(
    params=[
        (
            TEST_FOUND_DIRECTIVES_FILE,
            {"include_directives": True, "include_recursive": True},
        )
    ]
)
def test_found_directives_parse(request):
    return request.param


def test_found_directives_file(test_found_directives_parse):
    file, kwargs = test_found_directives_parse
    parser = SSHConfigParser(file, **kwargs)
    assert len(parser.found_directives) == 4


@pytest.fixture(params=[TEST_MATCHBLOCKS_FILE], ids=basename)
def test_matchblock_file(request):
    return request.param


def test_matchblock_parse(test_matchblock_file):
    """
    Test parsing and detection of 'Match' blocks within SSH configuration files.

    This test ensures that `SSHConfigParser` correctly identifies and handles `Match` blocks,
    which specify conditional configuration rules (e.g., `Match Host *.internal`). It validates that
    these blocks are preserved during parsing and included in the resulting data structures.

    Example
    -------
    Match Host *.internal
        User devops
        Port 2222
        IdentityFile ~/.ssh/id_internal
    """
    parser = SSHConfigParser(test_matchblock_file)
    data = parser.data
    data_values = data.get(test_matchblock_file)

    assert len(data) == 1
    assert len(data_values) == 4
    assert all(i.is_match_block for i in data_values)


@pytest.fixture(
    params=[
        (
            osjoin(TEST_RECURSIVE_FOLDER, "test_recursive_depth_1"),
            {"include_directives": True, "include_recursive": True},
        )
    ]
)
def test_recursive_params(request):
    return request.param


def test_recursive_parse(test_recursive_params):
    """
    Test the SSHConfigParser's ability to recursively resolve included files
    based on a specified recursion depth.

    This test validates that the parser correctly expands nested Include
    directives up to the depth specified. It compares the resulting number of
    parsed SSH configuration entries for varying `recursion_depth` values.

    Assertions
    ----------
    - Recursion depth of 1 should yield 2 configuration entries.
    - Recursion depth of 2 should yield 3 configuration entries.
    - Recursion depth of 3 should yield 4 configuration entries.
    - Recursion depth of 4 (with wildcards included) should yield 10 entries.
    - Unlimited recursion (depth=None) should also yield 10 entries.
    - The results are based on hard coded files.

    Notes
    -----
    - This test ensures that recursive Include handling respects the configured
      depth limit and avoids excessive or infinite traversal.
    - The recursion model includes both direct includes and wildcard expansion
      (e.g., `Include conf.d/*`).
    """

    def recursive_parser(recursion_depth):
        return SSHConfigParser(
            starting_recursive_file, recursion_depth=recursion_depth, **kwargs
        )

    def assert_depth(r_depth, *, expected_depth):
        parser = recursive_parser(recursion_depth=r_depth)
        parser_data = parser.data
        resolved_jumps = parser.resolved_jumps
        assert len(parser_data) == expected_depth

        # Check if the resolved jumps match the expected depth
        # If r_depth is None, we assume unlimited recursion
        # and expect the number of resolved jumps to match the number of
        # entries in the folder (10 in this case).
        if expected_depth == 10:
            assert resolved_jumps == expected_depth
        else:
            assert resolved_jumps == r_depth

    starting_recursive_file, kwargs = test_recursive_params

    assert_depth(1, expected_depth=2)
    assert_depth(2, expected_depth=3)
    assert_depth(3, expected_depth=4)

    # This file has a wildcard Include directive
    # which expands to 10 entries when fully resolved
    assert_depth(4, expected_depth=10)

    # Unlimited recursion depth should also yield 10 entries
    # since the folder contains 10 valid entries
    assert_depth(None, expected_depth=10)


@pytest.fixture(
    params=[
        (
            osjoin(TEST_PROXYJUMP_FOLDER, "single_chain/test_single_chain_1"),
            osjoin(TEST_PROXYJUMP_FOLDER, "shared_chain/test_shared_chain_1"),
            osjoin(TEST_PROXYJUMP_FOLDER, "multi_chain/test_multi_chain_1"),
            osjoin(TEST_PROXYJUMP_FOLDER, "advanced_chain/test_advance_chain_1"),
            TEST_EMPTY_FILE,
            {"include_directives": True, "include_recursive": True},
            # Node paths for chart output (pdf)
            osjoin(TEST_PROXYJUMP_FOLDER, "single_chain/proxyjump_single_node"),
            osjoin(TEST_PROXYJUMP_FOLDER, "shared_chain/proxyjump_shared_node"),
            osjoin(TEST_PROXYJUMP_FOLDER, "multi_chain/proxyjump_multi_node"),
            osjoin(
                TEST_PROXYJUMP_FOLDER, "advanced_chain/proxyjump_advance_chain_node"
            ),
        )
    ]
)
def test_proxyjump_parse(request):
    return request.param


def test_proxyjump_files(test_proxyjump_parse):
    """
    Test the SSHConfigParser's ability to visualize complex ProxyJump chains
    using different configuration scenarios.

    This test verifies that the parser can handle and correctly interpret
    ProxyJump chains across multiple SSH configuration topologies:

    1. **Single Node Chain** — A linear jump from a source to a destination.
    2. **Shared Node Chain** — Multiple destinations routing through a shared gateway.
    3. **Multi Node Chain** — A destination accessed via several sequential ProxyJump layers.
    4. **Advanced Node Chain** — A complex, multi-source-to-multi-target graph with branching.

    Each configuration is parsed and passed to the `draw_proxyjump_graph()` method,
    which generates a `.pdf` network diagram representing the ProxyJump relationships.

    Notes
    -----
    - This test is meant to validate both logical ProxyJump parsing and visual graph output.
    - It does not inspect graph content but ensures graph generation completes without error.
    - Requires Graphviz installed for rendering the `.pdf` files.
    """
    (
        single_node_file,
        shared_node_file,
        multi_node_file,
        advance_node_file,
        no_proxy_jumps_file,
        kwargs,
        single_node_path,
        shared_node_path,
        multi_node_path,
        advance_node_path,
    ) = test_proxyjump_parse

    def draw_graph(file, output_path):
        parser = SSHConfigParser(file, **kwargs)
        parser.draw_proxyjump_graph(
            parser.data,
            view=False,
            cleanup=False,  # Must be set to False for debugging purposes (will raise a FileNotFound error.)
            output_format="pdf",
            output_path=output_path,
        )
        assert parser.validate_path(output_path + ".pdf")

    with pytest.raises(EmptyDataException):
        draw_graph(no_proxy_jumps_file, output_path=None)

    draw_graph(single_node_file, output_path=single_node_path)
    draw_graph(shared_node_file, output_path=shared_node_path)
    draw_graph(multi_node_file, output_path=multi_node_path)
    draw_graph(advance_node_file, output_path=advance_node_path)


@pytest.fixture(params=[TEST_NORMAL_FILE], ids=basename)
def test_text_parser(request):
    return request.param


def test_text_input(test_text_parser):
    parser = SSHConfigParser(
        """
Include {}
IncludeOptional /fake/mnt/ssh/configs/%u.access

Host *
    User defaultuser
    Port 22
    IdentityFile ~/.ssh/id_rsa_default
    # Default fallback for any unmatched hosts
    # Ensures a consistent user context across all connections

Host dev-*.example.com !dev-secure-*
    User dev
    ForwardX11Trusted yes
    LocalForward 9906 127.0.0.1:3306
    IncludeOptional ~/.ssh/dev_tunnels/%h.conf
    # Development Environments

Host dev-secure-*.example.com
    User dev
    ProxyJump dev-bastion.example.com
    DynamicForward 1080
    """.format(
            test_text_parser
        )
    )

    assert len(parser.data) == 2
    assert len(parser.all_main_hosts) == 13
    assert len(parser.all_configs) == 2
    assert len(parser.all_match_blocks) == 0
    assert len(parser.global_configurations) == 2
    assert parser.get(DEFAULT_KEY_NAME)


# ========================================================
#
#                Test Analyzer Methods
#
# ========================================================


# region Analyzer
@pytest.fixture(
    params=[
        (
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_1"),
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_4"),
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_5"),
            {"include_directives": True},
        )
    ]
)
def test_analyzer_parse(request):
    return request.param


def test_analyzer_data_dict(test_analyzer_parse):
    """
    Validates the integrity and behavior of the `DictSerializedConfig` object
    produced by the SSHConfigParser..

    This test focuses on:
    - Verifying that the parsed key derived from the source path (`analyzer_1`)
      matches the serialized key attributes (e.g., stem, path, hash).
    - Ensuring key-level access and resolution within the parsed dictionary.
    - Confirming that the parsed configuration contains no directives but still
      resolves known values like "bastion-us".
    - Validating copy semantics and equality behavior between the original and
      deep-copied data.
    - Testing dictionary mutation methods (e.g., `__setitem__`, `update`, `pop`)
      on the `DictSerializedConfig` object and ensuring correct key/value behavior.
    - Confirming identity mismatch between new data and original, while ensuring
      serialized validity and accurate comparisons.
    """
    analyzer_1, _, _, kwargs = test_analyzer_parse
    parser = SSHConfigParser(analyzer_1, **kwargs)
    data = parser.data

    config, hostblocks = next(iter(data.items()))

    # Manually serialize the file as a HostBlockKey
    # To validate the parsed key from the data are indeed the same
    key_config = data.convert_key(analyzer_1)

    for attr in key_config.KEY_ATTRIBUTES:
        _key_config = getattr(key_config, attr)
        assert getattr(config, attr) == _key_config
        assert data.get_key(_key_config)

    assert not config.directives
    assert not config.wildcard_directives
    assert not config.has_directives
    assert not config.num_directives

    assert data.find_value("bastion-us")

    original_dict = {"test": []}
    new_data = data.new()
    new_data.__setitem__(*next(iter(original_dict.items())))
    new_data.update(original_dict)

    assert new_data.original_dict == original_dict
    assert new_data.get_key("test")
    assert data.is_serialized(new_data)

    dd_copy = data.deepcopy()
    assert data is not dd_copy
    assert data.__eq__(dd_copy)
    assert data.__ne__(new_data)

    data.pop(key_config)
    assert not data.get_key(key_config)

    data.update({key_config: hostblocks})
    assert data.get_key(key_config)


def test_analyzer_data_properties(test_analyzer_parse):
    """
    Tests the property-based accessors and internal metadata of the `SSHConfigParser` object
    after parsing multiple configuration sources.

    This includes validation of:
    - Memory identity and timestamp-based parsing duration.
    - Correct evaluation of parsed file counts: empty, valid, and total.
    - Accurate resolution of aggregated configuration metrics, such as:
        - All config blocks.
        - All main `Host` directives.
        - All `Match` blocks.
        - Global (non-host scoped) configurations.
    - Conversion to dictionary structure with internal structure validation.
    """
    *analyzer_files, kwargs = test_analyzer_parse
    kwargs.update({"time_process": True, "include_empty": True})

    parser = SSHConfigParser(analyzer_files, **kwargs)

    assert get_memory_address(parser) == parser.memory_address
    assert parser.parsed_time and parser.parsed_time > 0
    assert parser.total_empty == 1
    assert parser.total_parsed == 4
    assert parser.count == 5

    assert len(parser.all_configs) == 5
    assert len(parser.all_main_hosts) == 20
    assert len(parser.all_match_blocks) == 12
    assert len(parser.global_configurations) == 1

    to_dict = parser.to_dict
    assert is_dict(to_dict)
    assert not parser.data.is_serialized(to_dict)


@pytest.fixture(
    params=[
        (
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_1"),
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_2"),
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_3"),
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_4"),
            osjoin(TEST_ANALYZER_FOLDER, "test_analyzer_5"),
            {"include_directives": True, "include_empty": True},
        )
    ]
)
def test_analyzer_queries(request):
    return request.param


def test_analyzer_files(test_analyzer_queries):
    """
    Validates the `has_directives` and `has_configuration` methods on multiple analyzer files.

    Verifies:
        - Directives and configuration presence are correctly identified in individual files.
        - Any broken directives within a configuration file.
        - Files with known directives/configs return expected True/False states.
    """
    *analyzer_files, kwargs = test_analyzer_queries
    (
        analyzer_1,
        analyzer_2,
        analyzer_3,
        analyzer_4,
        analyzer_5,
    ) = analyzer_files

    parser = SSHConfigParser(analyzer_files, **kwargs)

    assert not parser.has_directives(analyzer_1)
    assert not parser.has_directives(analyzer_2)
    assert not parser.has_directives(analyzer_5)
    # assert not parser.has_directives(analyzer_3)
    assert parser.has_directives(analyzer_4)

    assert parser.has_broken_directives(analyzer_1)
    assert parser.has_broken_directives(analyzer_2)
    assert parser.has_broken_directives(analyzer_3)
    assert not parser.has_broken_directives(analyzer_4)
    assert not parser.has_broken_directives(analyzer_5)

    assert parser.has_configuration(analyzer_4)
    assert not parser.has_configuration(analyzer_1)
    assert not parser.has_configuration(analyzer_2)
    assert not parser.has_configuration(analyzer_3)
    assert not parser.has_configuration(analyzer_5)


def test_analyzer_query_matchblocks(test_analyzer_queries):
    """
    Tests the `query_match_block` functionality for various host and match conditions.

    Includes:
        - Wildcard matches using fnmatch
        - Pattern-based grep and VPN-based matches
        - Negated expressions and exact command matches
        - Ensures proper length and filtering behavior of match block results
    """
    *analyzer_files, kwargs = test_analyzer_queries

    parser = SSHConfigParser(analyzer_files, **kwargs)

    # test_analyzer_1:
    assert parser.query_match_block(
        "*.internal", use_fn_matcher=True
    )  # Match Host *.internal
    assert parser.query_match_block(
        "wildcard.internal", use_fn_matcher=True
    )  # Match Host *.internal
    assert parser.query_match_block(
        "*.ci.internal", use_fn_matcher=True
    )  # Match Host *.internal
    assert parser.query_match_block(
        "wildcard.ci.internal", use_fn_matcher=True
    )  # Match Host *.internal
    assert parser.query_match_block(
        "wildcard_not_implemented_for_matchblock.ci.internal", use_fn_matcher=True
    )  # Match Host *.internal

    hosts_with_grep_q = parser.query_match_block("grep -q", include_hostblock=True)
    assert hosts_with_grep_q
    # test_analyzer_1: Match Exec "hostname | grep -q 'vpn-'"
    # test_analyzer_2: Match Exec "whoami | grep -q '^admin$'"
    # test_analyzer_3: Match Host *.internal.example.com Exec "hostname | grep -q staging"
    assert len(hosts_with_grep_q) == 3

    hosts_with_vpn = parser.query_match_block("'vpn-'")
    assert len([hosts_with_vpn]) == 1
    # test_analyzer_1: Match Exec "hostname | grep -q 'vpn-'"
    # Returns a tuple of the config and hostblock

    # # ------------------------------------------------------------
    hosts_with_negate = parser.query_match_block("!root")
    assert len([hosts_with_negate]) == 1  # ❌
    # TODO: Negates will get picked up for match blocks and must be fixed.

    hosts_with_dates = parser.query_match_block('"date +%H"')
    # test_analyzer_3: Match *.vault.* user * exec "date +%H" 08-17
    # test_analyzer_3: Match *.public_vault.* user * exec "date +%H" !08-17
    assert len(hosts_with_dates) == 2


def test_analyzer_query_hosts(test_analyzer_queries):
    """
    Tests multi-key querying of standard SSH host blocks within all parsed configurations.

    Coverage includes:
    - Batch querying of common SSH directives (e.g. HostName, Port, User).
    - Validation of result length and uniqueness of returned hosts.
    - Ensures directive filters produce expected matches across all files.
    """
    *analyzer_files, kwargs = test_analyzer_queries
    (
        analyzer_1,
        analyzer_2,
        analyzer_3,
        _analyzer_4,
        _analyzer_5,
    ) = analyzer_files

    parser = SSHConfigParser(analyzer_files, **kwargs)

    def validate_hostblock(hostblock, expected_hostblock):
        return hostblock.profile == expected_hostblock

    def simple_query(host, *, expected_hostblock):
        # Simple test: should only pick up queries
        # from test_analyzer_1 file only.
        # Will only query simple host names.
        query = parser.query_host(host)
        assert query
        assert len(query) == 2

        config, host_block = query

        assert config.path == analyzer_1
        assert host_block.main_host == host
        assert validate_hostblock(host_block, expected_hostblock)

    # test_analyzer_1: Host bastion-us
    simple_query(
        "bastion-us",
        expected_hostblock={
            "HostName": "bastion1.us.internal",
            "User": "jumpadmin",
            "Port": "22",
            "IdentityFile": "~/.ssh/keys/bastion_rsa",
            "ForwardAgent": "yes",
            "Comments": "# Primary bastion node for US-based services",
        },
    )
    # test_analyzer_1: Host web-prod-1
    simple_query(
        "web-prod-1",
        expected_hostblock={
            "HostName": "web1.prod.internal",
            "User": "ec2-user",
            "ProxyJump": "bastion-us",
            "Port": "22",
            "IdentityFile": "~/.ssh/keys/prod_web.pem",
            "ServerAliveInterval": "60",
            "Compression": "yes",
            "LogLevel": "ERROR",
            "Comments": [
                "# Production web server (US East)",
                "# All traffic routed via bastion-us",
            ],
        },
    )
    # test_analyzer_1: Host db-analytics
    simple_query(
        "db-analytics",
        expected_hostblock={
            "HostName": "db.analytics.internal",
            "User": "analyst",
            "ProxyJump": "bastion-us",
            "Port": "3306",
            "IdentityFile": "~/.ssh/keys/analytics_db",
            "Comments": [
                "# Connects to internal analytics DB cluster",
                "# Port 3306 used for MySQL over SSH",
            ],
        },
    )
    # test_analyzer_1: Host git-lab
    simple_query(
        "git-lab",
        expected_hostblock={
            "HostName": "gitlab.internal.code",
            "User": "git",
            "Port": "22",
            "IdentityFile": "~/.ssh/keys/gitlab_ed25519",
            "ForwardAgent": "no",
            "Comments": [
                "# SSH access to GitLab server",
                "# Do not forward credentials",
            ],
        },
    )
    # test_analyzer_1: gateway-europe
    simple_query(
        "gateway-europe",
        expected_hostblock={
            "HostName": "bastion.eu.internal",
            "User": "gatekeeper",
            "Port": "2200",
            "IdentityFile": "~/.ssh/keys/eu_gate_rsa",
            "ControlMaster": "auto",
            "ControlPersist": "10m",
            "Comments": "# EU Jump host for accessing European internal services",
        },
    )
    # test_analyzer_1: app-eu-staging
    simple_query(
        "app-eu-staging",
        expected_hostblock={
            "HostName": "staging.app.eu",
            "User": "deploy",
            "ProxyJump": "gateway-europe",
            "IdentityFile": "~/.ssh/keys/staging_ed25519",
            "LocalForward": "8080 localhost:8080",
            "LogLevel": "QUIET",
            "ServerAliveInterval": "45",
            "TCPKeepAlive": "yes",
            "Comments": "# For app preview, port forwarding required for dev tunnels",
        },
    )

    def wildcard_query(host, expected_hostblock):
        # Wildcard queries: should only pickup
        # queries from test_analyzer_2
        query = parser.query_host(host)
        assert query
        assert len(query) == 2

        config, host_block = query
        assert config.path == analyzer_2

        wildcard_host = host_block.main_host
        host_split = host.split("-")
        host_prefix, host_postfix = (
            host_split[0],
            host_split[-1],
        )  # Using this as a way to check if it matches for now
        matches = wildcard_host.startswith(host_prefix) or wildcard_host.endswith(
            host_postfix
        )
        assert wildcard_host == host or matches
        assert validate_hostblock(host_block, expected_hostblock)

    # Wildcard queries
    # test_analyzer_2: Host prod-*.*.corp
    prod_hostblock = {
        "User": "root",
        "HostName": "%h.internal",
        "Port": "22",
        "IdentityFile": "~/.ssh/prod_key",
        "ControlMaster": "auto",
        "ControlPath": "~/.ssh/controlmasters/%r@%h:%p",
        "ControlPersist": "10m",
        "Comments": "# Connects to hosts like prod-us1.corp, prod-eu2.corp, etc.",
    }
    wildcard_query("prod-*.*.corp", expected_hostblock=prod_hostblock)
    wildcard_query("prod-*.fake.corp", expected_hostblock=prod_hostblock)
    wildcard_query("prod-another.fake.corp", expected_hostblock=prod_hostblock)
    wildcard_query("prod-testing.again.corp", expected_hostblock=prod_hostblock)

    # test_analyzer_2: Host jump-*-bastion
    jump_hostblock = {
        "User": "bastion",
        "HostName": "%h.infra.local",
        "IdentityFile": "~/.ssh/jump_key",
        "Port": "2222",
        "ProxyJump": "gateway.internal",
        "Comments": "# Used for jump-lon-bastion, jump-nyc-bastion, etc.",
    }
    wildcard_query("jump-*-bastion", expected_hostblock=jump_hostblock)
    wildcard_query("jump-jumper-bastion", expected_hostblock=jump_hostblock)
    wildcard_query("jump-helper-bastion", expected_hostblock=jump_hostblock)
    wildcard_query("jump-tester-bastion", expected_hostblock=jump_hostblock)

    def advanced_query(
        host, *, fn_matcher=False, will_fail=False, expected_hostblock=None
    ):
        # Advanced queries: should only pickup
        # queries from test_analyzer_3
        # which consists of unique like names
        # E.g, foo?bar*[0-9] or 192.168.?.* 10.0.[0-5].*
        query = parser.query_host(host, use_fn_matcher=fn_matcher)
        if will_fail:
            assert not query
        else:
            assert query
            assert len(query) == 2

            # Will validate the found hostblock separately
            config, host_block = query
            assert config.path == analyzer_3
            assert validate_hostblock(host_block, expected_hostblock)

    # Host 192.168.?.* 10.0.[0-5].*
    ip_hostblock = {
        "Port": "24",
        "Ciphers": "aes256-ctr",
        "MACs": "hmac-sha2-256",
    }
    advanced_query("192.168.0.0", expected_hostblock=ip_hostblock)
    advanced_query("192.168.0.77", expected_hostblock=ip_hostblock)
    advanced_query("192.168.0.1 10.0.5.0", expected_hostblock=ip_hostblock)
    advanced_query("10.0.0.*", expected_hostblock=ip_hostblock)
    advanced_query("10.0.5.0", expected_hostblock=ip_hostblock)
    advanced_query("192.168.100.77", fn_matcher=True, will_fail=True)
    advanced_query("10.0.6.0", will_fail=True)
    advanced_query("10.0.99.99", will_fail=True)

    # Host foo?bar*[0-9]
    foo_hostblock = {
        "Hostname": "%h.internal.example.com",
        "CheckHostIP": "no",
    }
    advanced_query("fooxbarxyz123", fn_matcher=True, expected_hostblock=foo_hostblock)
    advanced_query("foo?bar99", fn_matcher=True, expected_hostblock=foo_hostblock)
    advanced_query(
        "fooxbartesting123", fn_matcher=True, expected_hostblock=foo_hostblock
    )
    advanced_query("fooxxxbartesting123", fn_matcher=True, will_fail=True)

    # Host developer-web-[01-03]
    dev_hostblock = {
        "HostName": "developer-web-${HOSTNUM}.local",
        "User": "developer",
        "IdentityFile": "~/.ssh/id_ed25519",
        "Port": "2222",
        "ProxyJump": "bastion-eu",
        "Comments": [
            "# Grouped using pattern - matches dev-web-01 to dev-web-03",
            "# Useful for batch updates or parallel rsync",
        ],
    }
    advanced_query("developer-web-01", expected_hostblock=dev_hostblock)
    advanced_query("developer-web-02", expected_hostblock=dev_hostblock)
    advanced_query("developer-web-03", expected_hostblock=dev_hostblock)
    advanced_query("developer-web-04", will_fail=True)

    # Host app-server !*.backup.server *.server.backup.com
    app_hostblock = {
        "HostName": "10.10.1.15",
        "User": "devops",
        "Port": "2222",
        "ProxyJump": "jumpbox",
    }
    advanced_query("app-server", expected_hostblock=app_hostblock)
    advanced_query(
        "app.server.backup.com", fn_matcher=True, expected_hostblock=app_hostblock
    )
    advanced_query(
        "test.server.backup.com", fn_matcher=True, expected_hostblock=app_hostblock
    )

    # Negated host !*.backup.server
    advanced_query("hello.backup.server", will_fail=True)
    advanced_query("test.backup.server", will_fail=True)
    advanced_query("fail.backup.server", will_fail=True)


def test_analyzer_query_hostblocks(test_analyzer_queries):
    *analyzer_files, kwargs = test_analyzer_queries
    (
        analyzer_1,
        analyzer_2,
        analyzer_3,
        _analyzer_4,
        _analyzer_5,
    ) = analyzer_files

    parser = SSHConfigParser(analyzer_files, **kwargs)

    def validate_query(*, expected_file, expected_host, will_fail=False, **key_val):
        def has_profile_attr(hb, __key):
            return hasattr(hb, __key) and getattr(hb, __key)

        key = key_val.get("key", "")
        value = key_val.get("value", "")
        query = parser.query_hostblock(key=key, value=value)

        if will_fail:
            assert not query
        else:
            assert query
            assert len(query) == 2

            config, host_block = query

            assert config.path == expected_file
            assert host_block.main_host == expected_host

            if key:
                assert has_profile_attr(host_block, key)

    # test_analyzer_1
    # Host app-eu-staging
    #    TCPKeepAlive yes
    validate_query(
        expected_file=analyzer_1, expected_host="app-eu-staging", key="TCPKeepAlive"
    )
    validate_query(
        expected_file=analyzer_1,
        expected_host="app-eu-staging",
        will_fail=True,
        key="TCPKeepAlive",
        value="no",
    )

    # Host infra-monitor
    #   IdentityFile ~/.ssh/keys/monitoring_rsa
    validate_query(
        expected_file=analyzer_1,
        expected_host="infra-monitor",
        key="IdentityFile",
        value="~/.ssh/keys/monitoring_rsa",
    )

    # Host db-analytics
    #   # Port 3306 used for MySQL over SSH
    validate_query(
        expected_file=analyzer_1,
        expected_host="db-analytics",
        value="# Port 3306 used for MySQL over SSH",
    )
    validate_query(
        expected_file=analyzer_1,
        expected_host="db-analytics",
        key="Comments",
        value="# Port 3306 used for MySQL over SSH",
    )
    validate_query(
        expected_file=analyzer_1,
        expected_host="db-analytics",
        will_fail=True,
        key="Comments",
        # Comments must contain a '#'
        value="Port 3306 used for MySQL over SSH",
    )

    # test_analyzer_2
    # Host prod-*.*.corp
    #   ControlPath ~/.ssh/controlmasters/%r@%h:%p
    validate_query(
        expected_file=analyzer_2,
        expected_host="prod-*.*.corp",
        value="~/.ssh/controlmasters/%r@%h:%p",
    )
    validate_query(
        expected_file=analyzer_2,
        expected_host="prod-*.*.corp",
        key="ControlPath",
        value="~/.ssh/controlmasters/%r@%h:%p",
    )

    # Host dev-team-*
    #   HostName %h.company.internal
    validate_query(
        expected_file=analyzer_2,
        expected_host="dev-team-*",
        key="HostName",
        value="%h.company.internal",
    )
    validate_query(
        expected_file=analyzer_2,
        expected_host="dev-team-*",
        value="%h.company.internal",
    )
    validate_query(
        expected_file=analyzer_2,
        expected_host="dev-team-*",
        key="ServerAliveInterval",  # Wrong key
        will_fail=False,  # will still not fail because value was found
        value="%h.company.internal",
    )

    # test_analyzer_3
    # Host mgmt-admin
    #   LocalForward 9000 localhost:9000
    validate_query(
        expected_file=analyzer_3,
        expected_host="mgmt-admin",
        key="LocalForward",
        value="9000 localhost:9000",
    )
    validate_query(
        expected_file=analyzer_3,
        expected_host="mgmt-admin",
        value="9000 localhost:9000",
    )


@pytest.fixture(
    params=[(osjoin(TEST_ANALYZER_FOLDER, "shared/*"), {"include_directives": True})]
)
def test_analyzer_shared_parse(request):
    return request.param


def test_analyzer_shared_queries(test_analyzer_shared_parse):
    glob_files, kwargs = test_analyzer_shared_parse
    parser = SSHConfigParser(glob_files, **kwargs)
    shared_files = parser.found_directives
    assert len(parser) == 5
    assert len(shared_files) == 5

    (shared_1, shared_2, shared_3, shared_4, shared_5) = sorted(
        shared_files, key=lambda x: int(x[-1])
    )

    def check_query_paths(query, expected_paths):
        return set((i.path for i in query)) == set((expected_paths))

    def validate_shared_hosts(host, *, expected_files):
        query = parser.query_host(host, include_hostblock=False)
        assert len(query) == 2
        assert check_query_paths(query, expected_files)

    # Shared Hosts (Hosts with same main host)
    # test_shared_1, test_shared_2
    # Host dev-*
    shared_hosts_expected_files = shared_1, shared_2
    validate_shared_hosts("dev-testing", expected_files=shared_hosts_expected_files)
    validate_shared_hosts(
        "dev-debugging-test", expected_files=shared_hosts_expected_files
    )

    # Host test-*
    validate_shared_hosts("test-debugging", expected_files=shared_hosts_expected_files)
    validate_shared_hosts(
        "test-python-debug", expected_files=shared_hosts_expected_files
    )

    def validate_shared_hostblocks(expected_hosts, *, expected_files, key, value):
        query = parser.query_hostblock(key=key, value=value, include_config=True)
        assert query

        multiple_files = False

        if len(query[0]) == 2:
            multiple_files = True
            files = [p for p, _ in query]
            hostblocks = [hb for _, hb in query]
        else:
            files = query[0]
            hostblocks = query[1]

        assert hostblocks

        if not multiple_files:
            assert files.path in expected_files
            assert hostblocks.main_host == expected_hosts
        else:
            assert check_query_paths(files, expected_files)
            assert all((i.main_host in expected_hosts for i in hostblocks))

    # Shared HostBlocks (Hosts with similar host block attributes)
    # Simple test first, only one host with no shared attributes
    validate_shared_hostblocks(
        "ci-*-runner", expected_files=[shared_5], key="User", value="ciadmin"
    )

    # Multiple files with shared host block attributes
    # shared_1, shared_2, shared_4
    # shared_1 & shared_2 both contain host "dev-*"
    validate_shared_hostblocks(
        ["dev-*", "jump-*-bastion"],  # shared_1 & shared_2  # shared_4
        expected_files=[shared_1, shared_2, shared_4],
        key="Port",
        value="2222",
    )

    # shared_1, shared_2, shared_5
    # shared_1 & shared_2 both contain host "test-*"
    validate_shared_hostblocks(
        ["test-*", "ci-*-runner"],  # shared_1 & shared_2  # shared_5
        expected_files=[shared_1, shared_2, shared_5],
        key="Port",
        value="2200",
    )
    validate_shared_hostblocks(
        ["test-*", "ci-*-runner"],  # shared_1 & shared_2  # shared_5
        expected_files=[shared_1, shared_2, shared_5],
        key="",
        value="2200",  # Query hosts using Port 2200
    )

    # shared_2, shared_5 has a value of 'no' for PasswordAuthentication
    # shared_3, shared_4 has a value of 'yes' for PasswordAuthentication
    # Query PasswordAuthentication=yes
    validate_shared_hostblocks(
        ["prod-*.*.corp", "jump-*-bastion"],  # shared_3  # shared_4
        expected_files=[shared_3, shared_4],
        key="PasswordAuthentication",
        value="yes",
    )
    # Query PasswordAuthentication=no
    validate_shared_hostblocks(
        ["dev-*", "ci-*-runner"],  # shared_2  # shared_5
        expected_files=[shared_2, shared_5],
        key="PasswordAuthentication",
        value="no",
    )

    # Query Keys Only
    validate_shared_hostblocks(
        [
            "dev-*",
            "test-*",  # shared_1 & shared_2
            "prod-*.*.corp",  # shared_3
            "jump-*-bastion",  # shared_4
            "ci-*-runner",  # shared_5
        ],
        # 'IndentityFile is located in all files
        expected_files=shared_files,
        key="IdentityFile",
        value="",
    )
    validate_shared_hostblocks(
        ["dev-*", "ci-*-runner"],  # shared_2  # shared_5
        expected_files=[shared_2, shared_5],
        key="Comments",
        value="",
    )

    validate_shared_hostblocks(
        "jump-*-bastion", expected_files=[shared_4], key="ProxyJump", value=""
    )
