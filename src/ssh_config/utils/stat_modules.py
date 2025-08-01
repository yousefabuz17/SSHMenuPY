import stat

from ..utils.os_modules import (
    READ_ACCESS,
    WRITE_ACCESS,
    chmod,
    get_permissions,
    os_access,
)

OWNER_WRITE = stat.S_IWUSR
OWNER_WRITE_GROUP = stat.S_IWGRP
OWNER_WRITE_OTHERS = stat.S_IWOTH
OWNER_READ = stat.S_IREAD
OWNER_READ_GROUP = stat.S_IRGRP
OWNER_READ_OTHERS = stat.S_IROTH


def has_write_permissions(fp):
    return os_access(fp, mode=WRITE_ACCESS)


def has_read_permissions(fp):
    return os_access(fp, mode=READ_ACCESS)


def add_permissions(fp, access_type="read", all_permissions=True):
    if access_type == "read":
        permissions_method = has_read_permissions
        flags = OWNER_READ
        remaining_flags = OWNER_READ_GROUP | OWNER_READ_OTHERS
    else:
        permissions_method = has_write_permissions
        flags = OWNER_WRITE
        remaining_flags = OWNER_WRITE_GROUP | OWNER_WRITE_OTHERS

    if all_permissions:
        flags |= remaining_flags

    if permissions_method(fp):
        return fp

    current_permissions = get_permissions(fp)
    # flags = OWNER_WRITE

    # if all_permissions:
    #     flags |= OWNER_WRITE_GROUP | OWNER_WRITE_OTHERS

    # current_permissions = stat(fp).st_mode
    chmod(fp, current_permissions | flags)


def add_write_permissions(fp, all_permissions=True):
    return add_permissions(fp, access_type="write", all_permissions=all_permissions)
    # if has_write_permissions(fp):
    #     return fp

    # current_permissions = get_permissions(fp)
    # flags = OWNER_WRITE

    # if all_permissions:
    #     flags |= OWNER_WRITE_GROUP | OWNER_WRITE_OTHERS

    # current_permissions = stat(fp).st_mode
    # chmod(fp, current_permissions | flags)


def add_read_permissions(fp, all_permissions=True):
    return add_permissions(fp, all_permissions=all_permissions)
