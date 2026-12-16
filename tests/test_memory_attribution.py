import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import reading as R
import stanley as S


class Attribution(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.note = root / 'Test.md'
        self.note.write_text('# Test\n')
        self.now = dt.datetime(2026, 12, 16, 12)
        for m in [patch.object(S, 'READING', root), patch.object(R, 'SOURCES', root / 'imports'),
                  patch.object(S, 'reading', return_value={'title':'Test'}),
                  patch.object(S, 'reading_note', return_value=self.note),
                  patch.object(S, 'append_entry'), patch.object(S, 'emit'),
                  patch.object(S, 'out_lang', return_value='English')]:
            m.start()
            self.addCleanup(m.stop)

    def test_questions_survive_model_omission(self):
        self.note.write_text('- **2026-12-15 10:01** · 我的问题：有人付费吗？ ([[2026-12-15]])\n')
        S.append_thought("I prefer the local version. Why?", self.now, typed=True)
        with patch.object(S, 'llm', return_value='## Still to verify\n- Check cost') as model:
            file, out = R.finish()
            self.assertIn('有人付费吗？', model.call_args.args[0])
        self.assertIn('judgments: 1', file.read_text())
        self.assertIn('有人付费吗？', out)
        self.assertIn('Why?', out.split('## Still to verify')[-1])
        self.assertNotIn('[[2026-12-15]]', out)
        self.assertEqual(R.judgments(self.note.read_text()), ['I prefer the local version.'])

    def test_question_only(self):
        S.add_judgment('Test', '谁买单？', self.now, 'My question')
        with patch.object(S, 'llm', side_effect=AssertionError('No material to summarize')):
            file, out = R.finish()
        self.assertIn('judgments: 0', file.read_text())
        self.assertIn('谁买单？', out)
        self.assertEqual(sum(line.startswith('## ') for line in out.splitlines()), 4)

    def test_translated_headings(self):
        S.add_judgment('Test', '有风险。', self.now)
        S.add_judgment('Test', '谁负责？', self.now, 'My question')
        with patch.object(S, 'llm', return_value='## 变化\n## 影响\n## 实验\n## 待确认的事项'):
            _, out = R.finish()
        self.assertEqual(sum(line.startswith('## ') for line in out.splitlines()), 4)
        self.assertIn('谁负责？', out.split('## 待确认的事项')[-1])

    def test_failed_classifier(self):
        with patch.object(S, 'llm', side_effect=TimeoutError):
            R.log_spoken('This needs checking.', self.now, 'Test')
        self.assertIn('Needs review: This needs checking.', self.note.read_text())
        self.assertEqual(R.judgments(self.note.read_text()), [])

    def test_label_conflict(self):
        with patch.object(S, 'llm', return_value='1|SOURCE\n1|TAKE\n2|TAKEx\n3|QUESTION'):
            labels = R.classify(['First sentence. Second sentence. 为什么？'])[0]
        self.assertEqual([lab for _, lab in labels], ['UNKNOWN', 'UNKNOWN', 'QUESTION'])

    def test_source_match(self):
        R.SOURCES.mkdir()
        R.source_file('Test').write_text('We recommend waiting for more evidence.')
        with patch.object(S, 'llm', return_value='1|TAKE\n2|TAKE'):
            R.log_spoken('We recommend waiting for more evidence. I disagree.', self.now, 'Test')
        self.assertEqual(R.judgments(self.note.read_text()), ['I disagree.'])

    def test_duplicate_across_roles(self):
        self.note.write_text('- **2026-12-15 10:01** · Panel · Capital: Who pays?\n')
        self.assertTrue(S.add_judgment('Test', 'Who pays?', self.now, 'My question'))
        self.assertFalse(S.add_judgment('Test', 'Who pays?', self.now, 'My question'))
