"""Run twice with the same synthetic JSON path, at least 24 hours apart.

Use Python with Playwright and Chromium. No clock overrides or running app needed.
An early check exits without submitting or changing the fixture.
"""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright

SOURCE = 'Orchard output rose 12% in July. The cause is unknown.'
FIRST = 'Rain caused higher output.'
REVISION = 'The orchard produced 12% more in July. We cannot establish why.'
QUESTION = 'What evidence would distinguish rain from other causes?'
ANSWER = 'July output rose by 12% for unknown reasons.'


def check(page, path):
    def click(name):
        page.get_by_role('button', name=name, exact=True).click()

    def download(name):
        with page.expect_download() as event:
            click(name)
        return event.value.path().read_bytes()

    if not path.exists():
        text = page.locator('textarea')
        text.first.fill(SOURCE)
        click('Hide passage and explain')
        text.fill(FIRST)
        click('Show follow-up question')
        expect(page.get_by_text('The cause is unknown', exact=False).first).to_be_visible()
        text.first.fill(REVISION)
        text.last.fill(QUESTION)
        click('Compare explanations')
        raw = download('Download exercise')
        with path.open('xb') as output:
            output.write(raw)
        page.reload()

    raw = path.read_bytes()
    card = json.loads(raw)
    if (card.get('source'), card.get('first'), card.get('revision'),
            card.get('question'), card.get('attempts')) != (SOURCE, FIRST, REVISION, QUESTION, []):
        raise ValueError('Expected an untouched synthetic elapsed-review fixture')
    due = datetime.fromisoformat(card['started'].replace('Z', '+00:00')) + timedelta(days=1)
    page.get_by_text('Review saved exercises').click()
    before = datetime.now(timezone.utc)
    page.get_by_label('Load exercise file').set_input_files(
        {'name': 'exercise.json', 'mimeType': 'application/json', 'buffer': raw})
    expect(page.get_by_label('Your answer from memory')).to_be_visible()
    for hidden in (SOURCE, FIRST, REVISION, QUESTION):
        expect(page.locator('body')).not_to_contain_text(hidden)
    if before < due:
        if datetime.now(timezone.utc) < due:
            expect(page.get_by_text('Practice only.', exact=False)).to_be_visible()
        print('PENDING: reopen at or after', due.isoformat())
        return

    expect(page.get_by_text('Ready for a 24-hour review.', exact=False)).to_be_visible()
    page.get_by_label('Your answer from memory').fill(ANSWER)
    click('Submit and compare')
    expect(page.get_by_text('24-hour attempts without hints: 1')).to_be_visible()
    expect(page.get_by_text(QUESTION, exact=True)).to_be_visible()
    saved = json.loads(download('Download updated exercise'))
    attempt, = saved['attempts']
    assert attempt['hint'] is False and attempt['answer'] == ANSWER
    assert datetime.fromisoformat(attempt['openedAt'].replace('Z', '+00:00')) >= due
    assert path.read_bytes() == raw
    print('PASS: delayed synthetic review with the system clock')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as tmp, sync_playwright() as playwright:
        trial = Path(tmp) / 'trial.html'
        exporter = Path(__file__).resolve().parents[1] / 'scripts/export_teachback.py'
        subprocess.run([sys.executable, str(exporter), str(trial)], check=True)
        browser = playwright.chromium.launch(executable_path=os.getenv('STANLEY_TEST_CHROMIUM'))
        tab = browser.new_page(offline=True, service_workers='block', timezone_id='Asia/Singapore')
        tab.set_default_timeout(5000)
        tab.goto(trial.as_uri())
        check(tab, args.fixture)
        browser.close()
