"""What Windows itself knows: where Documents is, and which programs are installed. Elsewhere there is no registry, and nothing here is called."""
import os

try:
    import winreg
except ImportError:
    winreg = None

UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
SHELL_FOLDERS = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"


def documents():
    """The Documents folder Windows uses, which OneDrive may have moved."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SHELL_FOLDERS) as key:
            return os.path.expandvars(winreg.QueryValueEx(key, "Personal")[0])
    except OSError:
        return os.path.join(os.path.expanduser("~"), "Documents")


def programs():
    """The names in Windows' own list of installed programs."""
    out = []
    for hive, view in ((winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY), (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY),
                       (winreg.HKEY_CURRENT_USER, 0)):
        try:
            top = winreg.OpenKey(hive, UNINSTALL, 0, winreg.KEY_READ | view)
        except OSError:
            continue
        with top:
            for i in range(winreg.QueryInfoKey(top)[0]):
                try:
                    with winreg.OpenKey(top, winreg.EnumKey(top, i)) as key:
                        out.append(str(winreg.QueryValueEx(key, "DisplayName")[0]))
                except OSError:
                    continue
    return out
