import ctypes
import sys


def set_app_user_model_id(app_id):
    if sys.platform != "win32":
        return

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    set_app_id = shell32.SetCurrentProcessExplicitAppUserModelID
    set_app_id.argtypes = (ctypes.c_wchar_p,)
    set_app_id.restype = ctypes.c_long
    result = set_app_id(app_id)
    if result < 0:
        raise OSError(
            f"Could not set the Windows taskbar app ID (HRESULT 0x{result & 0xFFFFFFFF:08X})."
        )
