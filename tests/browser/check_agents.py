"""Exercise the release frontend with a loopback, metadata-only registry."""

import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from fixture import (
    ENDPOINT, LEGACY_ENDPOINT, PROVIDERS, SECRET_FRAGMENT, UNICODE_ENDPOINT,
    Registry, serve,
)


def control(page, name):
    return page.get_by_test_id('agents-' + name)


def field(page, key, label):
    target = control(page, 'field-' + key)
    expect(target).to_have_accessible_name(label)
    return target


def assert_private(page, *, include_draft=False):
    if not include_draft:
        assert SECRET_FRAGMENT not in page.content(), 'Credential draft leaked into rendered HTML'
    assert page.evaluate('localStorage.length === 0 && sessionStorage.length === 0')
    assert not page.context.cookies()


def assert_no_overflow(page):
    assert page.evaluate('document.documentElement.scrollWidth === innerWidth')
    assert page.evaluate('visualViewport.scale === 1')
    viewport = page.locator('meta[name=viewport]').get_attribute('content')
    assert not re.search(r'user-scalable\s*=\s*no|maximum-scale\s*=\s*1(?:\D|$)', viewport, re.I)


def open_registry(page, url):
    page.goto(url, wait_until='networkidle')
    expect(control(page, 'add')).to_be_visible()
    expect(page.locator('input[type=password]')).to_have_count(0)
    expect(page.get_by_role('heading', name='Agents', exact=True)).not_to_be_focused()


def registration(page, *, touch=False):
    add = control(page, 'add')
    expect(add).to_have_accessible_name('Add Agent')
    if touch:
        add.tap()
    else:
        add.focus()
        add.press('Enter')
    for kind in ('container', 'program'):
        unavailable = control(page, 'kind-' + kind)
        expect(unavailable).to_be_disabled()
        expect(unavailable).to_contain_text(PROVIDERS[kind]['reason'])
    remote = control(page, 'kind-remote')
    if touch:
        remote.tap()
    else:
        remote.press('Enter')
    expect(field(page, 'name', 'Name')).to_be_visible()


def direct_registry(page, url, api):
    api.agents[1] = dict(id=1, name='Saved inventory', kind='remote', endpoint=ENDPOINT, folder='/')
    open_registry(page, url)
    expect(control(page, 'row-1')).to_contain_text('Saved inventory')
    # The macOS WebKit runner's Tab preference can skip buttons. Enter the same keyboard focus state directly.
    control(page, 'row-1').focus()
    expect(control(page, 'row-1')).to_have_css('outline-style', 'solid')
    page.reload(wait_until='networkidle')
    expect(control(page, 'row-1')).to_contain_text('Saved inventory')
    assert_private(page)


def retry_registry(page, url, api):
    api.unavailable = True
    page.goto(url)
    expect(control(page, 'retry')).to_be_visible()
    expect(page.get_by_role('alert')).to_contain_text('The registry is unavailable.')
    expect(page.locator('input[type=password]')).to_have_count(0)
    api.unavailable = False
    control(page, 'retry').focus()
    page.keyboard.press('Enter')
    expect(control(page, 'add')).to_be_visible()
    expect(control(page, 'add')).to_be_focused()


def cross_origin_writes(page, url, api):
    original = dict(id=1, name='Saved inventory', kind='remote', endpoint=ENDPOINT, folder='/')
    api.agents[1] = original.copy()
    open_registry(page, url)
    collection = url.rstrip('/') + '/api/agents'
    data = dict(kind='remote', name='Foreign change', endpoint=ENDPOINT, folder='/')
    for method, target in (('POST', collection), ('PUT', collection + '/1'), ('DELETE', collection + '/1')):
        for headers in ({}, {'X-Agents-Request': 'registry', 'Sec-Fetch-Site': 'cross-site'}):
            response = page.request.fetch(target, method=method, headers=headers, data=data)
            assert response.status == 403, (method, headers, response.status)
    assert api.agents == {1: original}


def manage(page, url, api):
    open_registry(page, url)
    expect(control(page, 'empty')).to_have_attribute('image', 'cube')
    expect(control(page, 'no-chats')).to_have_text('No Chats')
    registration(page)
    control(page, 'cancel').click()
    expect(control(page, 'field-name')).not_to_be_visible()
    expect(control(page, 'add')).to_be_focused()
    assert not api.agents
    registration(page)
    name = field(page, 'name', 'Name')
    address = field(page, 'endpoint', 'Address')
    folder = field(page, 'folder', 'Work folder')
    expect(folder).to_have_value('/')
    name.fill('Metadata registration')
    address.fill(ENDPOINT)
    folder.fill('/sandbox')
    assert_no_overflow(page)
    control(page, 'save').click()
    expect(control(page, 'row-1')).to_contain_text('Metadata registration')
    assert api.agents[1]['endpoint'] == ENDPOINT
    info = control(page, 'info-1')
    expect(info).to_have_accessible_name('Info for Metadata registration')
    info.press('Enter')
    information = page.get_by_test_id('agents-information')
    expect(information).to_be_visible()
    expect(information).to_contain_text('Metadata registration')
    expect(information).to_contain_text('/sandbox')
    edit = control(information, 'edit')
    expect(edit).to_have_accessible_name('Edit Agent')
    edit.press('Enter')
    expect(address).to_have_value(ENDPOINT)
    expect(folder).to_have_value('/sandbox')
    name.fill('Updated registration')
    control(page, 'save').click()
    expect(control(page, 'row-1')).to_contain_text('Updated registration')
    assert list(api.agents) == [1]
    assert api.agents[1]['name'] == 'Updated registration'
    open_registry(page, url)
    expect(control(page, 'row-1')).to_contain_text('Updated registration')
    control(page, 'info-1').click()
    control(page, 'edit').click()
    control(page, 'remove').click()
    expect(control(page, 'confirmation')).to_have_accessible_name(re.compile('Remove.*Updated registration'))
    expect(control(page, 'keep-editing')).to_have_accessible_name('Cancel')
    control(page, 'keep-editing').click()
    assert 1 in api.agents
    control(page, 'remove').click()
    expect(control(page, 'confirm-action')).to_have_accessible_name('Remove Agent')
    control(page, 'confirm-action').click()
    expect(control(page, 'row-1')).to_have_count(0)
    assert not api.agents
    expect(control(page, 'no-chats')).to_have_text('No Chats')
    assert_private(page)


def refused_draft(page, url, api):
    open_registry(page, url)
    registration(page)
    name = field(page, 'name', 'Name')
    address = field(page, 'endpoint', 'Address')
    folder = field(page, 'folder', 'Work folder')
    name.fill('Keep this draft')
    secret_address = f'wss://user:{SECRET_FRAGMENT}@example.invalid/acp'
    address.fill(secret_address)
    folder.fill('/draft')
    save = control(page, 'save')
    expect(save).to_be_disabled()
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
    expect(control(page, 'keep-editing')).to_have_accessible_name('Keep Editing')
    expect(control(page, 'keep-editing')).to_be_visible()
    page.keyboard.press('Escape')
    expect(name).to_have_value('Keep this draft')
    expect(address).to_have_value(ENDPOINT)
    control(page, 'cancel').click()
    expect(control(page, 'confirm-action')).to_have_accessible_name('Discard Changes')
    control(page, 'confirm-action').click()
    expect(name).not_to_be_visible()
    assert not api.agents
    assert_private(page)


def canonical_address_limit(page, url, api):
    assert len(UNICODE_ENDPOINT) < 2000 < len(LEGACY_ENDPOINT)
    api.agents[1] = dict(id=1, name='Legacy registration', kind='remote', endpoint=LEGACY_ENDPOINT, folder='/')
    api.next_id = 2
    open_registry(page, url)
    registration(page)
    field(page, 'name', 'Name').fill('Too long after normalization')
    address = field(page, 'endpoint', 'Address')
    address.fill(UNICODE_ENDPOINT)
    expect(page.get_by_role('alert').filter(has_text=re.compile(r'2,?000'))).to_be_visible()
    expect(control(page, 'save')).to_be_disabled()
    expect(address).to_have_value(UNICODE_ENDPOINT)
    assert not any(method == 'POST' for method, *_ in api.requests)
    assert list(api.agents) == [1]
    control(page, 'cancel').click()
    control(page, 'confirm-action').click()

    control(page, 'info-1').click()
    control(page, 'edit').click()
    expect(address).to_have_value(LEGACY_ENDPOINT)
    field(page, 'name', 'Name').fill('Updated legacy registration')
    field(page, 'folder', 'Work folder').fill('/updated')
    expect(control(page, 'save')).to_be_enabled()
    control(page, 'save').click()
    expect(control(page, 'row-1')).to_contain_text('Updated legacy registration')
    assert api.agents[1]['endpoint'] == LEGACY_ENDPOINT
    assert api.agents[1]['folder'] == '/updated'


def browse(page, url, api, *, wide, touch, artifacts, label):
    name = 'Synthetic metadata ' + 'W' * 61
    api.agents[1] = dict(id=1, name=name, kind='remote', endpoint=ENDPOINT, folder='/' + 'work' * 180)
    open_registry(page, url)
    expect(control(page, 'no-chats')).to_have_text('No Chats')
    agent = control(page, 'row-1')
    expect(agent).to_have_accessible_name(f'{name}, Remote, {ENDPOINT}')
    if touch:
        agent.tap()
    else:
        agent.focus()
        page.keyboard.press('Enter')
    expect(control(page, 'chat-unavailable')).to_have_accessible_name('Chat unavailable')
    expect(control(page, 'chat-unavailable')).to_contain_text(PROVIDERS['remote']['reason'])
    expect(control(page, 'message')).to_have_accessible_name('Message unavailable')
    expect(control(page, 'message')).to_be_disabled()
    expect(control(page, 'send')).to_have_accessible_name('Send unavailable')
    expect(control(page, 'send')).to_be_disabled()
    assert agent.is_visible() == wide
    assert_no_overflow(page)
    if artifacts:
        page.screenshot(path=artifacts / f'{label}.png')
    if not wide:
        expect(control(page, 'back')).to_have_accessible_name('Agents')
        control(page, 'back').tap()
        expect(agent).to_be_visible()
        expect(control(page, 'chat-unavailable')).not_to_be_visible()
        expect(agent).to_be_focused()
    if label == 'minimum-dark':
        registration(page, touch=True)
        expect(control(page, 'save')).to_be_disabled()
        field(page, 'name', 'Name').fill('New remote')
        field(page, 'endpoint', 'Address').fill(ENDPOINT)
        field(page, 'folder', 'Work folder').fill('/' + 'long-folder' * 90)
        expect(control(page, 'save')).to_be_enabled()
        assert_no_overflow(page)
        control(page, 'cancel').tap()
        expect(control(page, 'keep-editing')).to_have_accessible_name('Keep Editing')
        control(page, 'keep-editing').tap()
        expect(field(page, 'endpoint', 'Address')).to_have_value(ENDPOINT)
        control(page, 'cancel').tap()
        control(page, 'confirm-action').tap()
        expect(control(page, 'add')).to_be_focused()
    assert all(method == 'GET' for method, *_ in api.requests)
    assert_private(page)


def inspect_workspace_geometry(page, url, api):
    api.agents[1] = dict(id=1, name='Build Bot', kind='remote', endpoint=ENDPOINT, folder='/')
    open_registry(page, url)
    sidebar = control(page, 'sidebar')
    detail = control(page, 'detail')
    width = page.viewport_size['width']
    if width >= 700:
        portrait = width >= 900 and page.viewport_size['height'] >= width
        expected_width = min(320, max(238, width * .274)) if portrait else min(340, max(280, width * .34))
        assert abs(sidebar.bounding_box()['width'] - expected_width) <= 1
        assert abs(detail.bounding_box()['x'] - expected_width) <= 1
        empty = control(page, 'empty')
        expect(empty).to_have_attribute('image', 'chats')
        expect(empty).to_have_attribute('heading-level', '2')
        expect(empty).to_have_attribute('text', 'No Chat Open')
        expect(control(page, 'composer')).to_have_count(0)
        sidebar_toolbar = control(page, 'sidebar-toolbar')
        if width >= 900 and not portrait:
            expect(sidebar_toolbar).to_be_visible()
            header = control(page, 'title').bounding_box()
            assert header['y'] == sidebar_toolbar.bounding_box()['height'] == 50
            assert control(page, 'row-1').bounding_box()['height'] == 63
            expect(control(page, 'no-chats')).to_have_css('text-align', 'center')
        else:
            expect(sidebar_toolbar).to_be_hidden()
            expect(control(page, 'no-chats')).to_have_css('text-align', 'start')
        toolbar = control(page, 'empty-toolbar').bounding_box()
        assert toolbar['height'] == 50
        bounds = empty.bounding_box()
        detail_bounds = detail.bounding_box()
        for axis, size, start in (('x', 'width', toolbar['x']), ('y', 'height', toolbar['y'] + toolbar['height'])):
            center = (start + detail_bounds[axis] + detail_bounds[size]) / 2
            assert abs(bounds[axis] + bounds[size] / 2 - center) <= 1, (axis, bounds, center)
        control(page, 'row-1').click()
        expect(empty).to_have_count(0)
        expect(control(page, 'back')).to_be_hidden()
    else:
        expect(detail).to_be_hidden()
        control(page, 'row-1').click()
        expect(sidebar).to_be_hidden()
        back = control(page, 'back')
        expect(back).to_have_accessible_name('Agents')
        toolbar = control(page, 'detail-toolbar').bounding_box()
        glyph = back.locator('ui-image-view').bounding_box()
        assert abs(glyph['y'] + glyph['height'] / 2 - toolbar['y'] - toolbar['height'] / 2) <= 1
        assert back.bounding_box()['height'] >= 44
    assert_no_overflow(page)


def run(browser, public, artifacts):
    cases = [
        ('desktop-placement', (980, 680), 'light', False, inspect_workspace_geometry),
        ('square-placement', (900, 900), 'light', False, inspect_workspace_geometry),
        ('large-tablet-placement', (1032, 1376), 'light', True, inspect_workspace_geometry),
        ('tablet-placement', (834, 1194), 'dark', True, inspect_workspace_geometry),
        ('phone-placement', (393, 852), 'light', True, inspect_workspace_geometry),
        ('desktop-web', (980, 680), 'light', False, browse),
        ('direct-registry', (1032, 1376), 'light', False, direct_registry),
        ('retry-registry', (402, 874), 'dark', True, retry_registry),
        ('cross-origin-writes', (1032, 1376), 'light', False, cross_origin_writes),
        ('metadata-crud', (1032, 1376), 'dark', False, manage),
        ('canonical-address-limit', (1032, 840), 'light', False, canonical_address_limit),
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
                    check(page, url if check is direct_registry else url + '/', api)
            assert all(call[-1] is None for call in api.requests), 'Browser supplied an app credential'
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
