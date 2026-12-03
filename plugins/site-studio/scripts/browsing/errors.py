"""browsing.errors: the one error class of the Chrome layer (moved out of browser.py unchanged; `browser.BrowserError` is the same object)."""


class BrowserError(RuntimeError):
    """Every refusal or failure of this layer; the message is for the person."""
