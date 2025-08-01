from ..utils.os_modules import dirname, osjoin


def get_test_source(path="", test_folder=None):
    global TEST_MAIN_FOLDER
    TEST_MAIN_FOLDER = osjoin(dirname(__file__), "test_ssh_files")
    test_folders = (
        "analyzer",
        "directive",
        "permission",
        "proxyjump",
        "recursive",
    )

    if test_folder in test_folders:
        test_folder_prefix = test_folders[test_folders.index(test_folder)]
        test_folder = "{}_files".format(test_folder_prefix)
        path = osjoin(test_folder, path)
    return osjoin(TEST_MAIN_FOLDER, path)


TEST_FOUND_DIRECTIVES_FILE = get_test_source("test_found_directives")
TEST_NORMAL_FILE = get_test_source("test_normal_file")
TEST_EMPTY_FILE = get_test_source("test_empty_file")
TEST_ANALYZER_FOLDER = get_test_source(test_folder="analyzer")
TEST_DIRECTIVE_FOLDER = get_test_source(test_folder="directive")
TEST_MATCHBLOCKS_FILE = get_test_source("test_match_blocks")
TEST_PROXYJUMP_FOLDER = get_test_source(test_folder="proxyjump")
TEST_RECURSIVE_FOLDER = get_test_source(test_folder="recursive")
TEST_PERMISSIONS_FOLDER = get_test_source(test_folder="permission")
