import pytest

from ..models import ArgAnalyzer, HostBlock, HostBlockKey, Paths
from ..utils.common import hexdigest, search_separator
from ..utils.exceptions import ArgException, HostBlockException
from ..utils.os_modules import osjoin
from .core import (
    TEST_EMPTY_FILE,
    TEST_MAIN_FOLDER,
    TEST_MATCHBLOCKS_FILE,
    TEST_NORMAL_FILE,
)


# region Paths
@pytest.fixture(params=[(TEST_EMPTY_FILE, TEST_NORMAL_FILE)])
def test_paths_args(request):
    return request.param


def test_paths_model(test_paths_args):
    p1, p2 = test_paths_args

    path_1 = Paths(p1)
    assert not Paths.is_paths(p1)
    assert not Paths.is_paths(p2)
    assert Paths.is_paths(path_1)

    assert path_1.__eq__(p1)
    assert path_1 == p1
    assert Paths.is_equal(*(path_1, p1))

    assert path_1.__ne__(p2)
    assert path_1 != p2
    assert not Paths.is_equal(*test_paths_args)

    assert Paths(None).path == ""

    with pytest.raises(ArgException):
        Paths({"Invalid Type"})
        Paths.is_equal(None)
        Paths.is_equal(*(path_1, p1, test_paths_args))


# region HBKey
@pytest.fixture(params=[(TEST_EMPTY_FILE, TEST_NORMAL_FILE, TEST_MATCHBLOCKS_FILE)])
def test_hostblockkey_args(request):
    return request.param


def test_hostblockkey_model(test_hostblockkey_args):
    file_1, file_2, file_3 = test_hostblockkey_args

    assert not all(map(search_separator, test_hostblockkey_args))

    def validate_hb_key(f, is_empty=False):
        hbk = HostBlockKey(f)

        if is_empty:
            assert not all(list(hbk.asdict.values()))
        else:
            assert hbk.path == f
            assert hbk.__len__() == len(f)
            assert hbk.id == hexdigest(f, full_value=True)
            assert hash(hbk.id) == hbk.__hash__()
            assert search_separator(hbk.key_name)
            assert HostBlockKey.create_identifier(f).encode("utf-8") == hbk.__bytes__()

    def compare_hb_keys(k1, k2):
        hbk_1 = HostBlockKey(k1)
        hbk_2 = HostBlockKey(k2)

        assert hbk_1.__eq__(k1)
        assert hbk_2.__eq__(k2)

        assert hbk_1.__ne__(k2)
        assert hbk_2.__ne__(k1)
        assert hbk_1.path != hbk_2.path
        assert hbk_1.id != hbk_2.id

    validate_hb_key("", is_empty=True)
    validate_hb_key(file_1)
    validate_hb_key(file_2)
    validate_hb_key(file_3)

    compare_hb_keys(file_1, file_2)
    compare_hb_keys(file_1, file_3)
    compare_hb_keys(file_2, file_3)


# region HostBlock
@pytest.fixture(
    params=[({"Host": "*", "HostName": "test"}, {"Match": "host *-dev"}, {})]
)
def test_hostblock_params(request):
    return request.param


def test_hostblock_model(test_hostblock_params):
    kwarg_1, kwarg_2, kwarg_3 = test_hostblock_params

    def validate_hostblock(
        raw_hostblock, main_host=None, profile_key=None, will_fail=False
    ):
        if will_fail:
            with pytest.raises(HostBlockException):
                HostBlock(raw_hostblock)
        else:
            hb = HostBlock(raw_hostblock)
            assert hb.main_host
            assert hb.main_host == main_host

            new_host = "host-dev"
            assert new_host not in hb.host

            hb.add_alias(new_host)
            assert new_host in hb.host

            if profile_key:
                assert profile_key in hb.profile
            else:
                assert not hb.profile

    validate_hostblock(kwarg_1, main_host="*", profile_key="HostName")
    validate_hostblock(kwarg_2, main_host="host *-dev")
    validate_hostblock(kwarg_3, will_fail=True)

    def validate_hb_len(hb1, hb2):
        hb1 = HostBlock(hb1)
        hb2 = HostBlock(hb2)

        assert hb1 > hb2
        assert hb2 < hb1

    validate_hb_len(kwarg_1, kwarg_2)


# region ArgAnalyzer
@pytest.fixture(
    params=[
        (
            TEST_EMPTY_FILE,
            [TEST_NORMAL_FILE, TEST_MATCHBLOCKS_FILE],
            osjoin(TEST_MAIN_FOLDER, "*test"),
        )
    ]
)
def test_arganalyzer_params(request):
    return request.param


def test_arganalyzer_model(test_arganalyzer_params):
    config_file_1, list_file_2, wildcard_file = test_arganalyzer_params

    with pytest.raises(ArgException):
        ArgAnalyzer(None)

    config = ArgAnalyzer(config_file_1)
    assert config.is_config()
    assert config.is_str_type()
    assert not config.is_list_type()
    assert not config.is_wildcard_type()

    lst_file = ArgAnalyzer(list_file_2)
    assert lst_file.is_list_type()
    assert not lst_file.is_config()
    assert not lst_file.is_str_type()
    assert not lst_file.is_wildcard_type()

    wc_file = ArgAnalyzer(wildcard_file)
    assert wc_file.is_config()
    assert wc_file.is_str_type()
    assert wc_file.is_wildcard_type()
    assert not wc_file.is_list_type()
