"""Windows transport for arabic-storybook. Use the profile's Playwright venv."""
import argparse
import os
from pathlib import Path
import sys
from playwright.sync_api import sync_playwright, Error
import render_book as book
from render_book import chrome_path as upstream_chrome_path


def find_browser(explicit=None):
    if explicit or os.getenv('ARABIC_STORYBOOK_CHROME'):
        return upstream_chrome_path(explicit)
    for rel in ('Google/Chrome/Application/chrome.exe', 'Microsoft/Edge/Application/msedge.exe'):
        for base in (os.getenv('PROGRAMFILES'), os.getenv('PROGRAMFILES(X86)'), os.getenv('LOCALAPPDATA')):
            if base and (Path(base)/rel).is_file():
                return str(Path(base)/rel)
    raise ValueError('Install Chrome/Edge or specify --chrome')


class WindowsChrome(book.Chrome):
    # Reuse upstream js() and all checks, changing only the transport.
    def __init__(self, exe, job):
        self.pw = sync_playwright().start()
        self.browser = None
        try:
            safe_env = {k:os.getenv(k) for k in ('SYSTEMROOT','WINDIR','TEMP','TMP','PATH','USERPROFILE','LOCALAPPDATA','APPDATA','PROGRAMFILES','PROGRAMFILES(X86)') if os.getenv(k)}
            self.browser = self.pw.chromium.launch(executable_path=exe, headless=True,
                chromium_sandbox=True, env=safe_env, args=['--disable-background-networking',
                '--disable-sync','--host-resolver-rules=MAP * ~NOTFOUND'])
            context = self.browser.new_context(offline=True, service_workers='block')
            self.cdp = context.new_cdp_session(context.new_page())
        except BaseException:
            self.close()
            raise

    def page(self, method, params=None, timeout=45):
        return self.cdp.send(method, params or {})

    def close(self):
        try:
            if self.browser:
                self.browser.close()
        finally:
            self.pw.stop()


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--doctor', action='store_true')
    parser.add_argument('--chrome')
    args, _ = parser.parse_known_args()
    try:
        if args.doctor:
            exe = find_browser(args.chrome)
            chrome = WindowsChrome(exe, None)
            try:
                print(exe, chrome.page('Browser.getVersion')['product'])
            finally:
                chrome.close()
            return 0
        book.chrome_path = find_browser
        book.Chrome = WindowsChrome
        return book.main()
    except (Error, OSError, ValueError) as exc:
        print(f'arabic-storybook (Windows): {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
