import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import project as p


class StudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.game = self.home/'game'
        self.game.mkdir()
        (self.game/'TerraInvicta.exe').touch()
        self.src = self.home/'generated'
        p.write(self.src/'ModInfo.json', {'Title': p.TITLE})
        (self.src/'test').write_text('new')

    def test_mapping_and_optional_channels(self):
        r = p.mapping({'bones':['Head','首','UpperArm.L','上半身２'], 'morphs':['まばたき']})
        self.assertEqual([r[k] for k in ('head','neck','arm_l','chest','blink','smile')],
                         ['Head','首','UpperArm.L','上半身２','まばたき',''])

    def test_recheck_keeps_edits_and_invalidates_preview(self):
        e = p.new_entry(Path('model.pmx'))
        e['mapping'] = dict(head='Custom', neck='', eyes='obsolete')
        data = dict(bones=['Custom','頭','首','両目'], morphs=[])
        key = p.fingerprint(e)
        with patch.object(p, 'run_blender', return_value=data):
            p.scan({}, e, self.home)
        self.assertEqual([e['mapping'][k] for k in ('head','neck','eyes')], ['Custom','','両目'])
        self.assertNotEqual(key, p.fingerprint(e))

    def test_slots_must_be_valid_and_unique(self):
        e = p.new_entry(Path('test.pmd'))
        e['slots'] = ['one']
        with self.assertRaises(ValueError):
            p.validate([e], {'one'})
        e['mapping']['head'] = '頭'
        self.assertEqual(p.validate([e], {'one'}), [e])
        with self.assertRaises(ValueError):
            p.validate([e,e], {'one'})
        with self.assertRaises(ValueError):
            p.validate([e], {'two'})

    def test_zip_preserves_model_tree_and_skips_executables(self):
        src = self.home/'models.zip'
        with zipfile.ZipFile(src, 'w') as z:
            for name in ['角色/a.pmx','角色/b.PMD','角色/tex/髪.png','start.exe']:
                z.writestr(name, b'bytes')
        dst = self.home/'in'
        self.assertEqual(len(p.unpack(src, dst)), 2)
        self.assertTrue((dst/'角色/tex/髪.png').is_file())
        self.assertFalse((dst/'start.exe').exists())

    def test_zip_refuses_external_paths(self):
        for name in ['../bad.pmx','C:/bad.pmd','folder/../bad.pmd','NUL.pmx','file:stream.png']:
            with self.subTest(name=name):
                src = self.home/'models.zip'
                with zipfile.ZipFile(src, 'w') as z:
                    z.writestr(name, b'bytes')
                with self.assertRaises(ValueError):
                    p.unpack(src, self.home/'in')

    def test_backup_on_second_install(self):
        target = p.deploy(self.src, self.game)
        (target/'test').write_text('old')
        p.deploy(self.src, self.game)
        backup = next((self.game/'Mods/GensokyoOrbitStudioBackups').iterdir())
        self.assertEqual((backup/'test').read_text(), 'old')
        self.assertEqual((target/'test').read_text(), 'new')

    def test_unknown_mod_is_preserved(self):
        target = self.game/'Mods/Enabled'/p.MOD
        p.write(target/'ModInfo.json', {'Title':'another mod'})
        with self.assertRaises(ValueError):
            p.deploy(self.src, self.game)
        self.assertEqual(p.read(target/'ModInfo.json')['Title'], 'another mod')

    def test_rename_failure_restores_previous_install(self):
        target = p.deploy(self.src, self.game)
        (target/'test').write_text('old')
        rename = Path.rename
        def fail_on_stage(path, dest):
            if path.name.startswith('pending-'):
                raise PermissionError('test')
            return rename(path, dest)
        with patch.object(Path, 'rename', fail_on_stage), self.assertRaises(PermissionError):
            p.deploy(self.src, self.game)
        self.assertEqual((target/'test').read_text(), 'old')

    def test_public_catalog(self):
        names = p.read(p.BASE/'mod/characters.json')
        self.assertEqual((len(names),len(set(names.values()))), (159,75))
        rows = p.read(p.BASE/'mod/templates'/p.TEMPLATE)
        self.assertEqual(len({r['dataName'] for r in rows}), 515)
        for r in rows:
            self.assertIn(r['portraitYoung'].split('portrait_')[-1], names)
            for key in ('portrait','icon','idleVideo'):
                self.assertEqual(r[key+'Young'], r[key+'Old'])
