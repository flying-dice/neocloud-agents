"""Exercise the release frontend with a loopback, metadata-only registry."""

import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from fixture import CODE, ENDPOINT, PROVIDERS, SECRET_FRAGMENT, WRONG_CODE, Registry, serve


def button(scope, name):
    return scope.get_by_role('button', name=name, exact=isinstance(name, str)).filter(visible=True).first


def text(page, content):
    return page.get_by_text(content, exact=True).filter(visible=True).first


def field(page, name):
    return page.get_by_label(name, exact=True)


def row(page, name):
    return button(page, re.compile(r'^' + re.escape(name) + r'\b'))


def assert_private(page, *, include_draft=False):
    assert CODE not in page.content(), 'Access code leaked into rendered HTML'
    if not include_draft:
        assert SECRET_FRAGMENT not in page.content(), 'Credential draft leaked into rendered HTML'
    assert page.evaluate('localStorage.length === 0 && sessionStorage.length === 0')
    assert not page.context.cookies()


def assert_no_overflow(page):
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    assert page.evaluate('visualViewport.scale === 1')
    viewport = page.locator('meta[name=viewport]').get_attribute('content')
    assert not re.search(r'user-scalable\s*=\s*no|maximum-scale\s*=\s*1(?:\D|$)', viewport, re.I)


def unlock(page, url, *, touch=False):
    page.goto(url, wait_until='networkidle')
    label = field(page, 'Application access code')
    expect(label).to_have_attribute('type', 'password')
    label.fill(CODE.upper())
    if touch:
        button(page, 'Unlock').tap()
    else:
        label.press('Enter')
    expect(button(page, 'Add Agent')).to_be_visible()
    expect(label).to_have_count(0)


def registration(page, *, touch=False):
    add = button(page, 'Add Agent')
    if touch:
        add.tap()
    else:
        add.focus()
        add.press('Enter')
    for kind in ('container', 'program'):
        expect(text(page, PROVIDERS[kind]['reason'])).to_be_visible()
    remote = button(page, re.compile(r'^Remote\b'))
    if touch:
        remote.tap()
    else:
        remote.press('Enter')
    expect(field(page, 'Name')).to_be_visible()


def unlock_lock(page, url, api):
    api.agents[1] = dict(id=1, name='Saved inventory', kind='remote', endpoint=ENDPOINT, folder='/')
    page.goto(url, wait_until='networkidle')
    access = field(page, 'Application access code')
    expect(access).to_be_visible()
    expect(row(page, 'Saved inventory')).to_have_count(0)
    access.fill(WRONG_CODE)
    access.press('Enter')
    expect(page.get_by_role('alert').filter(has_text='Enter the application access code.')).to_be_visible()
    expect(access).to_have_value('')
    access.fill(CODE)
    access.press('Enter')
    expect(row(page, 'Saved inventory')).to_be_visible()
    assert_private(page)
    button(page, 'Lock').click()
    expect(access).to_be_visible()
    expect(row(page, 'Saved inventory')).to_have_count(0)
    assert 'Saved inventory' not in page.content()
    expect(access).to_have_value('')
    before_reload = len(api.requests)
    page.reload(wait_until='networkidle')
    expect(access).to_be_visible()
    assert_private(page)
    assert any(call[-2] for call in api.requests)
    assert all(not call[-1] for call in api.requests[before_reload:]), 'Reload reused the bearer'


def manage(page, url, api):
    unlock(page, url)
    expect(text(page, 'No Chats')).to_be_visible()
    registration(page)
    name, address, folder = (field(page, label) for label in ('Name', 'Address', 'Work folder'))
    expect(folder).to_have_value('/')
    name.fill('Metadata registration')
    address.fill(ENDPOINT)
    folder.fill('/sandbox')
    assert_no_overflow(page)
    button(page, 'Save').click()
    expect(row(page, 'Metadata registration')).to_be_visible()
    assert api.agents[1]['endpoint'] == ENDPOINT
    button(page, 'Info for Metadata registration').click()
    button(page, 'Edit Agent').click()
    expect(address).to_have_value(ENDPOINT)
    expect(folder).to_have_value('/sandbox')
    name.fill('Updated registration')
    button(page, 'Save').click()
    expect(row(page, 'Updated registration')).to_be_visible()
    assert list(api.agents) == [1]
    assert api.agents[1]['name'] == 'Updated registration'
    unlock(page, url)
    expect(row(page, 'Updated registration')).to_be_visible()
    button(page, 'Info for Updated registration').click()
    button(page, 'Edit Agent').click()
    button(page, 'Remove Agent').click()
    expect(page.get_by_text(re.compile('Remove.*Updated registration')).filter(visible=True).last).to_be_visible()
    button(page.get_by_role('dialog').filter(visible=True).last, 'Cancel').click()
    assert 1 in api.agents
    button(page, 'Remove Agent').click()
    confirmation = page.get_by_role('dialog').filter(visible=True).last
    button(confirmation, re.compile(r'^(Remove(?: Agent)?|OK)$')).click()
    expect(row(page, 'Updated registration')).to_have_count(0)
    assert not api.agents
    expect(text(page, 'No Chats')).to_be_visible()
    assert_private(page)


def refused_draft(page, url, api):
    unlock(page, url)
    registration(page)
    name, address, folder = (field(page, label) for label in ('Name', 'Address', 'Work folder'))
    name.fill('Keep this draft')
    secret_address = f'wss://user:{SECRET_FRAGMENT}@example.invalid/acp'
    address.fill(secret_address)
    folder.fill('/draft')
    save = button(page, 'Save')
    if save.is_enabled():
        save.click()
    expect(page.get_by_role('alert').filter(has_text=re.compile(r'credentials|public endpoint', re.I))).to_be_visible()
    expect(name).to_have_value('Keep this draft')
    expect(address).to_have_value(secret_address)
    expect(folder).to_have_value('/draft')
    assert not api.agents
    assert_private(page, include_draft=True)
    assert not any(SECRET_FRAGMENT in str(call[2]) for call in api.requests), 'Credential URL left the browser'
    address.fill(ENDPOINT)
    api.refuse_next_save = True
    save.click()
    expect(page.get_by_role('alert').filter(has_text='The registry could not save this registration.')).to_be_visible()
    expect(address).to_have_value(ENDPOINT)
    expect(folder).to_have_value('/draft')
    page.keyboard.press('Escape')
    expect(button(page, 'Keep Editing')).to_be_visible()
    page.keyboard.press('Escape')
    expect(name).to_have_value('Keep this draft')
    expect(address).to_have_value(ENDPOINT)
    button(page, 'Cancel').click()
    button(page, 'Discard Changes').click()
    expect(name).not_to_be_visible()
    assert not api.agents
    assert_private(page)


def browse(page, url, api, *, wide, touch, artifacts, label):
    name = 'Synthetic metadata ' + 'W' * 61
    api.agents[1] = dict(id=1, name=name, kind='remote', endpoint=ENDPOINT, folder='/' + 'work' * 180)
    unlock(page, url, touch=touch)
    expect(text(page, 'No Chats')).to_be_visible()
    agent = row(page, name)
    expect(agent).to_have_accessible_name(re.compile(r'remote', re.I))
    if touch:
        agent.tap()
    else:
        agent.focus()
        page.keyboard.press('Enter')
    expect(text(page, 'Chat unavailable')).to_be_visible()
    expect(text(page, PROVIDERS['remote']['reason'])).to_be_visible()
    expect(page.get_by_role('textbox', name='Message unavailable')).to_be_disabled()
    expect(button(page, 'Send unavailable')).to_be_disabled()
    assert agent.is_visible() == wide
    assert_no_overflow(page)
    if artifacts:
        page.screenshot(path=artifacts / f'{label}.png')
    if not wide:
        button(page, re.compile(r'^(Agents|Back(?: to Agents)?)$')).tap()
        expect(agent).to_be_visible()
        expect(text(page, 'Chat unavailable')).not_to_be_visible()
        expect(agent).to_be_focused()
    assert all(method == 'GET' for method, *_ in api.requests)
    assert_private(page)


def run(browser, public, artifacts):
    cases = [
        ('unlock-lock', (1032, 1376), 'light', False, unlock_lock),
        ('metadata-crud', (1032, 1376), 'dark', False, manage),
        ('refused-draft', (820, 1180), 'light', False, refused_draft),
        ('ipad-light', (1032, 1376), 'light', True, browse),
        ('wide-keyboard-dark', (700, 840), 'dark', False, browse),
        ('phone-light', (402, 874), 'light', True, browse),
        ('phone-dark', (402, 874), 'dark', True, browse),
        ('minimum-dark', (360, 420), 'dark', True, browse),
    ]
    failures = []
    for label, (width, height), theme, touch, check in cases:
        context = browser.new_context(viewport=dict(width=width, height=height), color_scheme=theme, has_touch=touch)
        context.set_default_timeout(4000)
        page = context.new_page()
        errors, failed_assets, foreign = [], [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('response', lambda response: failed_assets.append(response.url)
                if response.status >= 400 and '/api/' not in response.url else None)
        api = Registry()
        try:
            with serve(public, api) as url:
                origin = url.split('/apps/agents')[0]

                def same_origin(route):
                    if route.request.url.startswith(origin + '/'):
                        route.continue_()
                    else:
                        foreign.append(route.request.url.split(':', 1)[0])
                        route.abort()

                def block_websocket(socket):
                    foreign.append('websocket')
                    socket.close()

                context.route('**/*', same_origin)
                context.route_web_socket('**/*', block_websocket)
                if check is browse:
                    check(page, url + '/', api, wide=width >= 700, touch=touch, artifacts=artifacts, label=label)
                else:
                    check(page, url if check is unlock_lock else url + '/', api)
            assert not (api.unexpected or errors or failed_assets or foreign), (
                api.unexpected, errors, failed_assets, foreign)
            print(f'PASS {label}')
        except Exception as failure:
            failures.append(f'{label}: {failure}\nAsset failures: {failed_assets}\nScript errors: {errors}')
        finally:
            context.close()
    if failures:
        raise AssertionError('\n\n'.join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--browser', choices=('chromium', 'webkit'), required=True)
    parser.add_argument('--public-dir', type=Path, required=True)
    parser.add_argument('--executable', type=Path)
    parser.add_argument('--artifacts', type=Path)
    options = parser.parse_args()
    if options.artifacts:
        options.artifacts.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = getattr(playwright, options.browser).launch(executable_path=options.executable)
        try:
            run(browser, options.public_dir, options.artifacts)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
