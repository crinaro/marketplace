"""What macOS says about this program, asked before the guard bars `ctypes` (design 2.6).

Two calls. `TCCAccessPreflight` returns whether this program already has one permission and requests nothing; it is private
to macOS, so only the exact answer 0 counts as allowed, and a missing function or an error is "unknown". `setiopolicy_np`
stops a read from downloading a file that is only a cloud placeholder. The loader is an argument, so a test gives answers.
"""

import ctypes

ALLOWED, DENIED, UNDECIDED, UNKNOWN = "allowed", "denied", "undecided", "unknown"
ANSWERS = {0: ALLOWED, 1: DENIED, 2: UNDECIDED}
SERVICES = {
    "all_files": "kTCCServiceSystemPolicyAllFiles",
    "Desktop": "kTCCServiceSystemPolicyDesktopFolder",
    "Documents": "kTCCServiceSystemPolicyDocumentsFolder",
    "Downloads": "kTCCServiceSystemPolicyDownloadsFolder",
    "removable": "kTCCServiceSystemPolicyRemovableVolumes",
    "network": "kTCCServiceSystemPolicyNetworkVolumes",
}
TCC = "/System/Library/PrivateFrameworks/TCC.framework/TCC"
CORE = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
SYSTEM = "/usr/lib/libSystem.B.dylib"
UTF8 = 0x08000100
PLACEHOLDER_POLICY, WHOLE_PROCESS, NEVER_FETCH = 3, 0, 1


def permissions(load=ctypes.CDLL):
    """`{name: answer}` for every service: what macOS says this program may already do."""
    try:
        core, tcc = load(CORE), load(TCC)
        core.CFStringCreateWithCString.restype = ctypes.c_void_p
        core.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
        tcc.TCCAccessPreflight.restype = ctypes.c_int
        tcc.TCCAccessPreflight.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    except Exception:
        return dict.fromkeys(SERVICES, UNKNOWN)
    found = {}
    for name, service in SERVICES.items():
        try:
            text = core.CFStringCreateWithCString(None, service.encode("ascii"), UTF8)
            found[name] = ANSWERS.get(tcc.TCCAccessPreflight(text, None), UNKNOWN) if text else UNKNOWN
        except Exception:
            found[name] = UNKNOWN
    return found


def placeholders_off(load=ctypes.CDLL):
    """Whether macOS agreed not to download a cloud placeholder for this program: set, then read back."""
    try:
        system = load(SYSTEM)
        if system.setiopolicy_np(PLACEHOLDER_POLICY, WHOLE_PROCESS, NEVER_FETCH) != 0:
            return False
        return system.getiopolicy_np(PLACEHOLDER_POLICY, WHOLE_PROCESS) == NEVER_FETCH
    except Exception:
        return False
