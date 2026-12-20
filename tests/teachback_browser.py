"""Optional offline smoke test. Run python tests/teachback_browser.py with Playwright
and Chromium installed. Set STANLEY_TEST_CHROMIUM to use a local executable.
"""
import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright


PAGE = Path(__file__).resolve().parents[1] / 'avatar' / 'teachback.html'
URL = 'http://localhost:7788/teachback.html'


def exercise(page, folder, url=URL):
    def click(name):
        page.get_by_role('button', name=name, exact=True).click()

    def download(button):
        with page.expect_download() as event:
            click(button)
        file = event.value
        path = folder / file.suggested_filename
        assert not path.exists()
        file.save_as(path)
        return path

    def load(paths, instant):
        page.clock.set_fixed_time(instant)
        page.reload()
        page.get_by_text('Review saved exercises').click()
        page.get_by_label('Load exercise file').set_input_files(paths)

    page.clock.set_fixed_time('2026-01-01T02:00:00Z')
    page.goto(url)
    text = page.locator('textarea')
    source = 'Revenue fell 12% in June. The cause is unknown.'
    text.first.fill(source)
    text.last.fill('Summer report')
    click('Hide passage and explain')
    expect(page.locator('body')).not_to_contain_text(source)
    text.fill('Revenue fell 18%.')
    click('Show follow-up question')
    expect(page.get_by_text(source, exact=True)).to_be_visible()
    expect(page.locator('p').filter(has_text='18%')).to_have_count(1)
    text.first.fill('Revenue declined 12% for unknown reasons.')
    text.last.fill('What changed in June?')
    click('Compare explanations')
    first = download('Download exercise')

    # Leaving the answer visible overnight cannot earn an unassisted attempt.
    page.clock.set_fixed_time('2026-01-02T02:00:00Z')
    expect(page.get_by_text(source, exact=True)).to_be_visible()
    click('Practice after reading')
    expect(page.get_by_text('Assisted practice.', exact=False)).to_be_visible()
    expect(page.locator('body')).not_to_contain_text('Ready for a 24-hour review')
    expect(page.get_by_label('Include my draft')).to_have_count(0)
    text.fill('Revenue declined.')
    click('Submit and compare')
    expect(page.get_by_text('24-hour attempts without hints: 0')).to_be_visible()
    expect(page.get_by_text('24-hour attempts with hints: 1', exact=False)).to_be_visible()

    load([first], '2026-01-02T02:00:00Z')
    notes = page.get_by_label('I reread the passage')
    expect(notes).not_to_be_checked()
    notes.check()
    text.fill('I looked up the figures.')
    click('Submit and compare')
    expect(page.get_by_text('24-hour attempts without hints: 0')).to_be_visible()
    follow = 'What could explain the June decline?'
    page.get_by_label('Question for next time', exact=False).fill(follow)
    assisted = download('Download updated exercise')
    assert assisted.name.startswith('Stanley-L01-v4-')
    assert json.loads(assisted.read_text())['format'] == 'stanley-l01-v4'
    assert json.loads(assisted.read_text())['question'] == 'What changed in June?'
    load([assisted], '2026-01-03T02:00:00Z')
    expect(notes).not_to_be_checked()
    expect(page.locator('body')).not_to_contain_text('I looked up the figures.')
    expect(page.locator('body')).not_to_contain_text(follow)
    text.fill('Sales fell.')
    click('Submit and compare')
    expect(page.get_by_text(follow, exact=True).first).to_be_visible()
    expect(page.get_by_text('24-hour attempts without hints: 1')).to_be_visible()
    expect(page.get_by_text('24-hour attempts with hints: 1', exact=False)).to_be_visible()
    page.get_by_text('Earlier attempts (1)').click()
    expect(page.get_by_text('Reread passage or checked notes', exact=False)).to_be_visible()

    # Make a second, untitled card due one second later.
    other = json.loads(first.read_text())
    other.update(title='', started='2026-01-01T02:00:01.000Z', source='Orders rose 8%.',
                 first='More orders.', revision='Orders grew by 8%.', question='How much?')
    second = folder / 'other.json'
    second.write_text(json.dumps(other))
    load([second, first], '2026-01-02T01:59:59Z')
    expect(page.get_by_text('Ready: 0 · Upcoming: 2')).to_be_visible()
    page.clock.set_fixed_time('2026-01-02T02:00:00Z')
    click('Check again')
    expect(page.get_by_text('Ready: 1 · Upcoming: 1')).to_be_visible()
    click('Review next')
    expect(page.get_by_label('Include my draft')).not_to_be_checked()
    expect(page.locator('body')).not_to_contain_text('Summer report')
    text.fill('Sales fell.')
    page.get_by_label('Include my draft').check()
    click('Show title as hint')
    text.fill('Sales fell in June.')
    click('Show review question')
    text.fill('The campaign caused revenue to fall in June.')
    click('Submit and compare')
    expect(page.get_by_text('24-hour attempts without hints: 0')).to_be_visible()
    expect(page.get_by_text('Check the causal claim')).to_be_visible()
    expect(page.get_by_text('The passage says "The cause is unknown".', exact=False)).to_be_visible()
    page.clock.set_fixed_time('2026-01-02T02:00:01Z')
    one = download('Download and return to queue')
    expect(page.get_by_text('Queue recap')).to_have_count(0)
    attempt = json.loads(one.read_text())['attempts'][0]
    assert attempt['beforeHint'] == 'Sales fell.' and attempt['hint'] is True
    assert attempt['answer'] == 'The campaign caused revenue to fall in June.'
    click('Review next')
    expect(page.get_by_label('Include my draft')).not_to_be_checked()
    expect(page.locator('body')).not_to_contain_text('Orders')
    text.fill('Orders grew.')
    click('Submit and compare')
    expect(page.get_by_text('24-hour attempts without hints: 1')).to_be_visible()
    for criterion in ('Specific evidence', 'Accurate conclusion', 'Limits explained'):
        click(criterion + ' Yes')
    expect(page.get_by_text('All three rated Yes: 1 · At least one No: 0 · Incomplete: 0')).to_be_visible()
    two = download('Download and return to queue')
    expect(page.get_by_text('Queue recap')).to_be_visible()
    expect(page.get_by_text('24-hour attempts with hints: 1', exact=False)).to_be_visible()
    expect(page.get_by_text('Specific evidence: 1 yes, 0 no, 0 unrated')).to_be_visible()
    expect(page.locator('body')).not_to_contain_text('Summer report')
    expect(page.locator('body')).not_to_contain_text('Orders grew.')
    assert json.loads(two.read_text())['format'] == 'stanley-l01-v3'
    attempt = json.loads(two.read_text())['attempts'][0]
    assert 'beforeHint' not in attempt and attempt['hint'] is False
    # Selecting the original and its update must not schedule a second review.
    load([one, first, two], '2026-01-02T02:01:00Z')
    expect(page.get_by_text('Ready: 0 · Upcoming: 2')).to_be_visible()
    expect(page.get_by_text('Queue recap')).to_have_count(0)
    conflict = json.loads(one.read_text())
    conflict['attempts'][0]['answer'] = 'A competing recollection'
    alternate = folder / 'alternate.json'
    alternate.write_text(json.dumps(conflict))
    load([first, alternate, one], '2026-01-02T02:02:00Z')
    expect(page.get_by_role('alert')).to_contain_text('different histories')
    expect(page.locator('body')).not_to_contain_text('A competing recollection')
    mixed = [alternate, one, first, two]
    page.once('dialog', lambda dialog: dialog.dismiss())
    load(mixed, '2026-01-03T02:00:00Z')
    expect(page.get_by_label('Load exercise file')).to_have_value('')
    page.once('dialog', lambda dialog: dialog.accept())
    page.get_by_label('Load exercise file').set_input_files(mixed)
    expect(page.get_by_label('Your answer from memory')).to_be_visible()
    text.fill('Another independent answer')
    click('Submit and compare')
    clean = download('Download updated exercise')
    assert json.loads(clean.read_text())['source'] == other['source']
    assert 'A competing recollection' not in clean.read_text()
    assert json.loads(alternate.read_text()) == conflict
    load([first, one], '2026-01-03T02:01:00Z')
    expect(page.locator('body')).not_to_contain_text('Sales fell.')
    text.fill('Private draft')
    click('Show review question')
    text.fill('Final answer')
    click('Submit and compare')
    updated = download('Download updated exercise')
    assert 'Private draft' not in updated.read_text()
    assert json.loads(updated.read_text())['attempts'][0]['beforeHint'] == 'Sales fell.'


    load([two], '2026-01-03T03:00:00Z')
    page.once('dialog', lambda dialog: dialog.dismiss())
    click("I can't recall")
    expect(page.locator('body')).not_to_contain_text('Orders rose')
    page.once('dialog', lambda dialog: dialog.accept())
    click("I can't recall")
    expect(page.get_by_text('Of these, no recall: 1')).to_be_visible()
    expect(page.get_by_text('Specific evidence: 1 yes, 0 no, 0 unrated')).to_be_visible()
    expect(page.get_by_text('All three rated Yes: 1 · At least one No: 0 · Incomplete: 0')).to_be_visible()
    missed = download('Download updated exercise')
    assert json.loads(missed.read_text())['attempts'][-1]['noRecall'] is True
    load([missed], '2026-01-03T03:01:00Z')
    expect(page.get_by_text('Practice only.', exact=False)).to_be_visible()

    # A Singapore export opened in New York while the local date is still Jan 1.
    if page.evaluate("Intl.DateTimeFormat().resolvedOptions().timeZone") == 'America/New_York':
        travel = json.loads(first.read_text())
        travel.update(date='2026-01-02', started='2026-01-01T16:30:00.000Z')
        saved = folder / 'singapore.json'
        saved.write_text(json.dumps(travel))
        load([saved], '2026-01-01T17:30:00Z')
        expect(page.get_by_role('heading', level=1)).to_have_text('Recall across time zones')
        text.fill('Practice after one hour')
        click('Submit and compare')
        expect(page.get_by_text('24-hour attempts without hints: 0')).to_be_visible()
        copy = download('Download updated exercise')
        assert json.loads(copy.read_text())['attempts'][0]['date'] == '2026-01-01'
        load([copy], '2026-01-02T17:30:00Z')
        text.fill('Independent recall a day later')
        click('Submit and compare')
        expect(page.get_by_text('24-hour attempts without hints: 1')).to_be_visible()


if __name__ == '__main__':
    with sync_playwright() as playwright, TemporaryDirectory() as tmp:
        browser = playwright.chromium.launch(executable_path=os.getenv('STANLEY_TEST_CHROMIUM'))
        page = browser.new_page(offline=True, accept_downloads=True, service_workers='block',
                                timezone_id=os.getenv('TZ', 'Asia/Singapore'))
        page.set_default_timeout(5000)
        # Fulfill from disk. Never contact a running Stanley instance.
        page.route('**/*', lambda r: r.fulfill(path=PAGE, content_type='text/html')
                   if r.request.url == URL else r.abort())
        exercise(page, Path(tmp))
        print('PASS: offline Chromium', browser.version, 'recall and download round trip')
        trial = Path(tmp) / 'offline trial.html'
        subprocess.run([sys.executable, str(PAGE.parents[1] / 'scripts/export_teachback.py'),
                        str(trial)], check=True)
        page = browser.new_page(offline=True, accept_downloads=True, service_workers='block',
                                timezone_id=os.getenv('TZ', 'Asia/Singapore'))
        page.set_default_timeout(5000)
        page.route('http://**/*', lambda r: r.fulfill(path=trial, content_type='text/html'))
        for port in (7788, 7789):
            page.goto(f'http://localhost:{port}/teachback.html')
            expect(page.locator('body')).to_contain_text('Download this file')
            expect(page.locator('textarea')).to_have_count(0)
        page.unroute_all()
        requests = []
        page.on('request', lambda request: requests.append(request.url))
        folder = Path(tmp) / 'standalone'
        folder.mkdir()
        exercise(page, folder, trial.as_uri())
        assert all(url.startswith(('file:', 'blob:')) for url in requests)
        print('PASS: file-only trial, HTTP rejection and offline review')
        browser.close()
