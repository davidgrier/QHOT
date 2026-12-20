'''pytest configuration: the tests draw nowhere unless they are asked to.

The tests build real windows.  Unless ``QT_QPA_PLATFORM`` says otherwise,
they use Qt's ``offscreen`` platform, so that a run on a developer's
machine does not open windows on the screen (CI sets it too).  To watch
the windows, run ``QT_QPA_PLATFORM=cocoa python -m pytest`` (or ``xcb``).

This runs before a test module is imported, and so before Qt is.
'''
import os

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
