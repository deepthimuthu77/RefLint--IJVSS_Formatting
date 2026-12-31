from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import editor_setup


class EditorStartupTests(TestCase):
    def test_register_is_idempotent_and_protects_existing_entry(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'Startup' / 'RefLint editor.cmd'
            path.parent.mkdir()
            root = Path(tmp) / 'RefLint Editor'
            python = root / '.venv/Scripts/python.exe'
            with patch.object(editor_setup, 'ROOT', root), patch.object(editor_setup, 'startup_file', return_value=path):
                editor_setup.register(python)
                editor_setup.register(python)
                self.assertIn(f'"{python}" "{root / "editor_setup.py"}" run', path.read_text())
                path.write_text('Other application')
                with self.assertRaises(RuntimeError):
                    editor_setup.register(python)
                self.assertEqual(path.read_text(), 'Other application')

    def test_starts_both_models_and_waits_for_deep(self):
        with patch.object(editor_setup.shutil, 'which', return_value='docker'), \
                patch.object(editor_setup, 'docker', return_value=True) as docker, \
                patch.object(editor_setup, 'available', side_effect=[True, False, True, True]) as probe, \
                patch.object(editor_setup.time, 'sleep'):
            editor_setup.prepare_models()
            docker.assert_called_with('compose', 'up', '-d', 'crf', 'deep', timeout=1800)
            self.assertEqual(probe.call_count, 4)
