"""Windows Shell recycling. No permanent-delete fallback."""
import ctypes
import os
from pathlib import Path
import stat
from uuid import UUID


def is_link(path):
    info = path.lstat()
    return path.is_symlink() or bool(getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def can_recycle(path):
    """Only fixed Windows volumes can participate in automatic removal."""
    if os.name != 'nt':
        return False
    return ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(Path(path).anchor)) == 3


def recycle_files(paths):
    paths = tuple(Path(path) for path in paths)
    if not paths:
        return
    if any(not path.is_file() or is_link(path) or not can_recycle(path) for path in paths):
        raise ValueError('Recycle Bin requires regular files on a local Windows drive')

    from ctypes import byref, c_int, c_long, c_uint, c_void_p, c_wchar_p, cast, POINTER, WINFUNCTYPE

    def guid(value):
        return (ctypes.c_byte * 16).from_buffer_copy(UUID(value).bytes_le)

    def checked(result):
        if result < 0:
            raise OSError(f'Windows Recycle Bin error 0x{result & 0xffffffff:08x}')

    def method(obj, index, result, *types):
        table = cast(obj, POINTER(POINTER(c_void_p))).contents
        return WINFUNCTYPE(result, c_void_p, *types)(table[index])

    ole = ctypes.windll.ole32
    shell = ctypes.windll.shell32
    checked(ole.CoInitializeEx(None, 2))
    operation = c_void_p()
    try:
        clsid = guid('3ad05575-8857-4850-9277-11b85bdb8e09')
        iid = guid('947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8')
        item_iid = guid('43826d1e-e718-42ee-bc55-a1e261c37bfe')
        checked(ole.CoCreateInstance(byref(clsid), None, 1, byref(iid), byref(operation)))
        # FOFX_RECYCLEONDELETE | FOF_NOERRORUI | FOF_SILENT | FOFX_EARLYFAILURE.
        checked(method(operation, 5, c_long, c_uint)(operation, 0x00080000 | 0x0010_0000 | 0x0404))
        for path in paths:
            item = c_void_p()
            checked(shell.SHCreateItemFromParsingName(c_wchar_p(str(path)), None, byref(item_iid), byref(item)))
            try:
                checked(method(operation, 18, c_long, c_void_p, c_void_p)(operation, item, None))
            finally:
                method(item, 2, c_uint)(item)
        checked(method(operation, 21, c_long)(operation))
        aborted = c_int()
        checked(method(operation, 22, c_long, POINTER(c_int))(operation, byref(aborted)))
        if aborted.value or any(path.exists() for path in paths):
            raise OSError('Windows could not recycle all removed board files')
    finally:
        if operation:
            method(operation, 2, c_uint)(operation)
        ole.CoUninitialize()
