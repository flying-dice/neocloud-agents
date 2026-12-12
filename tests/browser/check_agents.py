"""Exercise the release frontend with a loopback, metadata-only registry."""

import argparse
from pathlib import Path
import re

from playwright.sync_api import expect, sync_playwright

from fixture import (
    ENDPOINT, LEGACY_ENDPOINT, PROVIDERS, SECRET_FRAGMENT, SUMMARY, UNICODE_ENDPOINT,
    CapableRegistry, Registry, serve,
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
        # The card's divider, 283 of 1032, in proportion at every width and orientation, with no cap (13 December ruling).
        expected_width = width * 283 / 1032
        assert abs(sidebar.bounding_box()['width'] - expected_width) <= 1
        assert abs(detail.bounding_box()['x'] - expected_width) <= 1
        empty = control(page, 'empty')
        expect(empty).to_have_attribute('image', 'bubble.left.and.bubble.right')
        expect(empty).to_have_attribute('heading-level', '2')
        expect(empty).to_have_attribute('text', 'No Chat Open')
        expect(control(page, 'composer')).to_have_count(0)
        # Desktop follows the iPad card: a 60 pt bar over the large title on both panes, 48 pt agent rows.
        sidebar_toolbar = control(page, 'sidebar-toolbar')
        expect(sidebar_toolbar).to_be_visible()
        header = control(page, 'title').locator('..').bounding_box()
        assert header['y'] == sidebar_toolbar.bounding_box()['height'] == 60, header
        assert control(page, 'row-1').bounding_box()['height'] == 48
        expect(control(page, 'no-chats')).to_have_css('text-align', 'center')
        toolbar = control(page, 'empty-toolbar').bounding_box()
        assert toolbar['height'] == 60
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


def open_card_chat(page, url):
    page.goto(url, wait_until='networkidle')
    chat = control(page, 'chat-1')
    expect(chat).to_have_accessible_name('Review the release notes, Release reviewer, Now')
    chat.click()
    expect(control(page, 'permission')).to_be_visible()


# A control takes a tap 22 pt above and below its centre: a 44 pt hit area, however small it is drawn.
HIT_44 = '''(el) => { const r = el.getBoundingClientRect(); const x = r.x + r.width / 2, y = r.y + r.height / 2;
  return [y - 21.5, y + 21.5].every((at) => el.contains(document.elementFromPoint(x, at))); }'''


def chat_card(page, url, api, *, artifacts=None, label=''):
    """The approved card's state from a provider that offers chat: transcript, plan, request, Working… and Stop."""
    page.goto(url, wait_until='networkidle')
    expect(control(page, 'chat-2')).to_have_accessible_name('Summarize the handbook, Docs assistant, Yesterday')
    expect(control(page, 'chat-3')).to_have_accessible_name('Draft a project outline, Local helper, Monday')
    expect(control(page, 'row-1')).to_have_accessible_name('Release reviewer, Container')
    expect(control(page, 'row-2')).to_have_accessible_name('Docs assistant, Remote, wss://docs.example.test/acp')
    expect(control(page, 'row-3')).to_have_accessible_name('Local helper, Program')
    open_card_chat(page, url)
    expect(control(page, 'detail-title')).to_have_text('Review the release notes')
    expect(control(page, 'said')).to_have_text('You: Review the release notes before we share them.')
    expect(control(page, 'author')).to_have_text('Release reviewer')
    expect(control(page, 'reply')).to_contain_text('call out anything that needs a clearer explanation')
    plan = control(page, 'plan')
    expect(plan).to_have_accessible_name('Review plan')
    for index, state in enumerate(('done', 'active', 'todo')):
        expect(control(plan, f'step-{index}')).to_have_attribute('data-state', state)
    request = control(page, 'permission')
    expect(request).to_have_accessible_name('Permission request')
    expect(request).to_contain_text('Read the release notes draft')
    expect(request.get_by_role('region', name='Command')).to_have_text('docs/release-notes.md')
    expect(control(page, 'option-allow_once')).to_have_class(re.compile('ui-action-button--prominent'))
    expect(control(page, 'option-allow_always')).to_have_attribute('data-tone', 'gray')
    expect(control(page, 'option-reject')).to_have_class(re.compile('ui-action-button--plain'))
    # The card's sizes and colours: 13 pt steps, 15 pt card titles, 29 pt options with 13 pt labels on one row, each still
    # 44 pt to touch; the request on its pale orange with a hairline; the done check in the card's green, #34C759.
    expect(control(plan, 'step-0').locator('> span')).to_have_css('font-size', '13px')
    for card in (plan, request):
        expect(card.locator('h3')).to_have_css('font-size', '15px')
    options = [control(page, 'option-' + key) for key in ('allow_once', 'allow_always', 'reject')]
    boxes = [option.bounding_box() for option in options]
    assert all(box['height'] == 29 for box in boxes) and len({box['y'] for box in boxes}) == 1, boxes
    for option in options:
        expect(option).to_have_css('font-size', '13px')
        assert option.evaluate(HIT_44), option
    dark = page.evaluate("matchMedia('(prefers-color-scheme: dark)').matches")
    wash, rim, done = (('rgb(57, 49, 43)', 'rgb(87, 66, 38)', 'rgb(48, 209, 88)') if dark else
                       ('rgb(255, 245, 236)', 'rgb(255, 229, 206)', 'rgb(52, 199, 89)'))
    expect(request).to_have_css('background-color', wash)
    # Always Allow's gray capsule is mixed over the request's wash (the card's warm #E1D9D4), not over white.
    surface = control(page, 'option-allow_always').evaluate("e => getComputedStyle(e).getPropertyValue('--ui-list-surface').trim()")
    assert surface == request.evaluate("e => getComputedStyle(e).getPropertyValue('--ui-chat-card-wash').trim()"), surface
    expect(request).to_have_css('border-top-color', rim)
    expect(control(plan, 'step-0').locator('ui-image-view')).to_have_css('color', done)
    expect(control(page, 'working')).to_have_text('Working…')
    expect(control(page, 'stop')).to_have_accessible_name('Stop')
    message = control(page, 'message')
    expect(message).to_be_enabled()
    expect(message).to_have_attribute('placeholder', 'Message Release reviewer')
    expect(control(page, 'chat-unavailable')).to_have_count(0)
    if page.viewport_size['width'] < 700:
        expect(control(page, 'back')).to_be_visible()
        expect(control(page, 'sidebar')).to_be_hidden()
    else:
        expect(control(page, 'chat-1')).to_have_attribute('aria-current', 'true')
    assert_no_overflow(page)
    assert not any(method == 'POST' for method, *_ in api.requests)
    if artifacts:
        page.evaluate('document.activeElement.blur()')
        page.screenshot(path=artifacts / f'{label}.png')


def answer_request(page, url, api):
    """Allow Once replaces the buttons with the choice; the turn streams on to its end and Send returns."""
    open_card_chat(page, url)
    control(page, 'option-allow_once').click()
    expect(control(page, 'permission-answer')).to_have_text('You chose Allow Once.')
    expect(control(page, 'option-allow_once')).to_have_count(0)
    expect(control(page, 'tools')).to_have_text('Read docs/release-notes.md')
    expect(control(page, 'reply').last).to_have_text(SUMMARY, timeout=8000)
    expect(control(page, 'working')).to_have_count(0)
    expect(control(page, 'send')).to_have_accessible_name('Send')
    for index in range(3):
        expect(control(page, f'step-{index}')).to_have_attribute('data-state', 'done')
    assert ('POST', '/api/chats/1/permissions/r1', {'option': 'allow_once'}, None) in api.requests


def stop_request(page, url, api):
    """Stop while a request waits: the request is marked stopped, a note ends the transcript and Send returns."""
    open_card_chat(page, url)
    control(page, 'stop').click()
    expect(control(page, 'permission-answer')).to_have_text('Stopped before you answered.')
    expect(control(page, 'note')).to_have_text('You stopped the agent.')
    expect(control(page, 'working')).to_have_count(0)
    expect(control(page, 'send')).to_be_focused()
    expect(control(page, 'reply')).to_contain_text('call out anything')
    assert ('POST', '/api/chats/1/cancel', None, None) in api.requests


def stop_streaming(page, url, api):
    """A reply arrives as it is written; Stop keeps what the agent said and ends with a note."""
    page.goto(url, wait_until='networkidle')
    control(page, 'chat-2').click()
    expect(control(page, 'reply')).to_have_count(1)
    message = control(page, 'message')
    message.fill('Keep going through every chapter')
    message.press('Enter')
    expect(message).to_have_value('')
    expect(control(page, 'said').last).to_contain_text('Keep going through every chapter')
    expect(control(page, 'working')).to_be_visible()
    expect(control(page, 'reply').last).to_contain_text('The draft is missing')
    control(page, 'stop').click()
    expect(control(page, 'note')).to_have_text('You stopped the agent.')
    expect(control(page, 'working')).to_have_count(0)
    expect(control(page, 'send')).to_be_visible()
    kept = control(page, 'reply').last.text_content()
    assert kept.startswith('The draft is missing') and len(kept) < len(SUMMARY) * 20, kept
    assert ('POST', '/api/chats/2/cancel', None, None) in api.requests


def start_chat(page, url, api):
    """A tap opens a blank chat; a blank message is refused; the first message creates and names the chat."""
    page.goto(url, wait_until='networkidle')
    control(page, 'row-2').click()
    expect(control(page, 'detail-title')).to_have_text('New chat')
    expect(control(page, 'blank')).to_have_attribute('text', 'Start a Chat')
    expect(control(page, 'row-2')).to_have_attribute('aria-current', 'true')
    control(page, 'send').click()
    expect(control(page, 'composer-error')).to_have_text('Write something first.')
    assert not any(method == 'POST' for method, *_ in api.requests)
    message = control(page, 'message')
    message.fill('Outline the onboarding guide\nwith a section per team')
    message.press('Enter')
    expect(control(page, 'composer-error')).to_have_count(0)
    expect(control(page, 'chat-4')).to_have_accessible_name('Outline the onboarding guide, Docs assistant, Now')
    expect(control(page, 'chats').locator('button').first).to_have_id('chat-4')
    expect(control(page, 'chat-4')).to_have_attribute('aria-current', 'true')
    expect(control(page, 'detail-title')).to_have_text('Outline the onboarding guide')
    expect(control(page, 'reply')).to_have_text('Done. I’ve read it and noted two changes.')
    expect(control(page, 'send')).to_be_visible()
    assert api.chats[4]['agent'] == 2


# No "Loading …" words drawn while data loads: only the visually hidden status (1 x 1) may say it.
NO_LOADING_WORDS = '''() => [...document.querySelectorAll('body *')]
  .filter((el) => !el.children.length && /loading/i.test(el.textContent))
  .every((el) => { const r = el.getBoundingClientRect(); return r.width <= 1 && r.height <= 1; })'''


def hold(page, pattern):
    """Holds the requests matching pattern until release() lets them through (to the context's same-origin route)."""
    held, released = [], []
    page.route(pattern, lambda route: route.fallback() if released else held.append(route))

    def release():
        while not held:
            page.wait_for_timeout(20)
        released.append(True)
        for route in held:
            route.fallback()
    return release


def same_box(before, after, label):
    for key in ('x', 'y', 'width', 'height') if label.endswith('row') else ('y', 'height'):
        assert abs(before[key] - after[key]) <= 1, (label, key, before, after)


def skeleton_registry(page, url, api):
    """While the registry loads the sidebar draws its rows as placeholders; the agents and chats land in the same boxes."""
    release = hold(page, '**/api/agents')
    page.goto(url)
    loading = control(page, 'loading')
    expect(loading).to_be_visible()
    expect(loading).to_have_attribute('aria-busy', 'true')
    expect(loading.get_by_role('status')).to_have_text('Loading agents')
    expect(control(page, 'skeleton-row')).to_have_count(3)
    expect(control(page, 'skeleton-row').first.locator('..').locator('..')).to_have_attribute('aria-hidden', 'true')
    expect(control(page, 'add')).to_have_count(0)
    expect(page.get_by_role('alert')).to_have_count(0)
    assert page.evaluate(NO_LOADING_WORDS), 'A Loading line is drawn'
    wide = page.viewport_size['width'] >= 700
    if wide:
        expect(control(page, 'empty-toolbar')).to_be_visible()
        bar = control(page, 'empty-toolbar').bounding_box()
    placeholder = control(page, 'skeleton-row').first.bounding_box()
    add = loading.locator('.add-agent').bounding_box()
    heading = loading.locator('.chats .ui-section-header').bounding_box()
    chat = loading.locator('.chats .ui-list-row').first.bounding_box()
    release()
    expect(control(page, 'add')).to_be_visible()
    expect(loading).to_have_count(0)
    same_box(placeholder, control(page, 'row-1').bounding_box(), 'first agent row')
    same_box(add, control(page, 'add').bounding_box(), 'Add Agent')
    same_box(heading, page.locator('#chats-title').bounding_box(), 'Chats heading')
    same_box(chat, control(page, 'chat-1').bounding_box(), 'first chat row')
    if wide:
        same_box(bar, control(page, 'empty-toolbar').bounding_box(), 'detail bar')
    assert_no_overflow(page)


def skeleton_chat(page, url, api):
    """While a chat loads its title stands in the bar and the transcript is drawn as placeholders, then the chat lands."""
    page.goto(url, wait_until='networkidle')
    release = hold(page, '**/api/chats/1')
    control(page, 'chat-1').click()
    loading = control(page, 'chat-loading')
    expect(loading).to_be_visible()
    expect(loading).to_have_attribute('aria-busy', 'true')
    expect(loading.get_by_role('status')).to_have_text('Loading the chat')
    assert loading.aria_snapshot() == '- status: Loading the chat', loading.aria_snapshot()
    expect(control(page, 'detail-title')).to_have_text('Review the release notes')
    title = control(page, 'detail-title').bounding_box()
    composer = control(page, 'composer').bounding_box()
    assert page.evaluate(NO_LOADING_WORDS), 'A Loading line is drawn'
    release()
    expect(control(page, 'permission')).to_be_visible()
    expect(loading).to_have_count(0)
    same_box(title, control(page, 'detail-title').bounding_box(), 'detail title')
    same_box(composer, control(page, 'composer').bounding_box(), 'composer')
    assert_no_overflow(page)


def run(browser, public, artifacts):
    cases = [
        ('desktop-placement', (980, 680), 'light', False, inspect_workspace_geometry),
        ('square-placement', (900, 900), 'light', False, inspect_workspace_geometry),
        ('large-tablet-placement', (1032, 1376), 'light', True, inspect_workspace_geometry),
        ('tablet-placement', (834, 1194), 'dark', True, inspect_workspace_geometry),
        ('phone-placement', (393, 852), 'light', True, inspect_workspace_geometry),
        ('landscape-tablet-placement', (1376, 1032), 'light', True, inspect_workspace_geometry),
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
        ('chat-card-ipad', (1032, 1376), 'light', True, chat_card, CapableRegistry),
        ('chat-card-phone-dark', (393, 852), 'dark', True, chat_card, CapableRegistry),
        ('chat-card-minimum', (360, 740), 'light', True, chat_card, CapableRegistry),
        ('chat-permission', (1280, 800), 'light', False, answer_request, CapableRegistry),
        ('chat-stop-request', (834, 1194), 'light', True, stop_request, CapableRegistry),
        ('chat-stop-streaming', (980, 680), 'dark', False, stop_streaming, CapableRegistry),
        ('chat-start', (1032, 1376), 'light', False, start_chat, CapableRegistry),
        ('skeleton-desktop', (1280, 800), 'light', False, skeleton_registry, CapableRegistry),
        ('skeleton-tablet-dark', (834, 1194), 'dark', True, skeleton_registry, CapableRegistry),
        ('skeleton-phone', (393, 852), 'light', True, skeleton_registry, CapableRegistry),
        ('skeleton-chat-desktop', (1032, 1376), 'light', False, skeleton_chat, CapableRegistry),
        ('skeleton-chat-phone-dark', (393, 852), 'dark', True, skeleton_chat, CapableRegistry),
    ]
    failures = []
    for label, (width, height), theme, touch, check, *provider in cases:
        context = browser.new_context(viewport=dict(width=width, height=height), color_scheme=theme, has_touch=touch)
        context.set_default_timeout(4000)
        page = context.new_page()
        errors, failed_assets, foreign = [], [], []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.on('response', lambda response: failed_assets.append(response.url)
                if response.status >= 400 and '/api/' not in response.url else None)
        api = (provider or [Registry])[0]()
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
                elif check is chat_card:
                    check(page, url + '/', api, artifacts=artifacts, label=label)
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
