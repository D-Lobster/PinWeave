"""Offline checks for the native bridge. No desktop or customer data."""
from contextlib import redirect_stdout, redirect_stderr
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'skills/pinweave-easyeda/scripts'))
import editor as e


class EditorTests(unittest.TestCase):
    def test_page_identity(self):
        data = io.BytesIO()
        with e.zipfile.ZipFile(data,'w') as z:
            z.writestr('sch_1-测量_x.png',b'wrong')
            z.writestr('sch_2-测量_x.png',b'right')
        key = dict(index=2,name='测量')
        self.assertEqual(e.page_png(data.getvalue(),key),b'right')
        self.assertEqual(e.page_png(b'raw',None),b'raw')
        for bad in [None, dict(index=3,name='测量'),dict(index=2,name='other')]:
            with self.assertRaises(ValueError):
                e.page_png(data.getvalue(),bad)
        with e.zipfile.ZipFile(data,'a') as z:
            z.writestr('sch_2-测量_y.png',b'duplicate')
        with self.assertRaises(ValueError):
            e.page_png(data.getvalue(),key)

    def test_transport(self):
        expected = {'after':{'text':'测量 µF 🔋'}}
        with patch.object(e.subprocess,'run') as call:
            call.return_value.returncode = 0
            call.return_value.stdout = e.json.dumps({'ok':True,'value':e.json.dumps(expected)})
            self.assertEqual(e.invoke('cli','demo',{'options':{}}),expected)
            self.assertIn('JSON.stringify(value)',call.call_args.kwargs['input'])

    def test_empty_wire_lock_scan(self):
        raw = '{"type":"LINE","id":"x"}|||'
        self.assertEqual(e.locked_ids(raw + '\n{"id":"y"}||{"locked":true}|'), {'y'})
        with self.assertRaises(ValueError):
            e.locked_ids(raw.replace("LINE","COMPONENT"))

    def test_wire_receipt(self):
        requested = [1,2,3,2,3,6,7,6]
        actual = [3,6,7,6,3,2,1,2,3,2,3,6]
        self.assertEqual(e.segments(requested),e.segments(actual,native=True))
        self.assertNotEqual(e.segments(requested),e.segments(actual[:-4],native=True))

    def test_duplicate_fields(self):
        for text in ['{"a":1,"a":2}','[{"op":"move","id":"a","id":"b"}]','[NaN]']:
            with self.assertRaises(ValueError):
                e.load(text)

    def test_validate_whole_plan(self):
        valid = dict(op='wire',line=[2,3,3,3],net='P')
        e.validate([valid,dict(op='text',text='Demo',x=1,y=2)],{},'')
        for bad in [dict(op='exec'),dict(valid,line=[1,0,2,1]),dict(valid,line=[1,0,1,0]),
                    dict(valid,line=[1,0,True,0]),dict(valid,extra='foo'),dict(op='text')]:
            with self.assertRaises(ValueError):
                e.validate([valid,bad],{},'')

    def test_move_target(self):
        baseline = {'texts':[{'id':'x'}]}
        move = dict(op='move',kind='text',id='x',x=25,y=12)
        e.validate([move],baseline,'')
        for plan, raw in [([move,move],''),([dict(move,id='y')],''),
                          ([move],'{"id":"x"}||{"locked":true}|')]:
            with self.assertRaises(ValueError):
                e.validate(plan,baseline,raw)

    def test_bad_image(self):
        for raw in (b'',b'Not PNG',b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR'):
            with self.assertRaises(ValueError):
                e.validate_png(raw)

    def test_reopen_failure_not_verifiable(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'trial'
            args=['editor.py','--session','s','--out',str(out),'--baseline','base','--save-reopen']
            with (patch.object(sys,'argv',args), patch.object(e.shutil,'which',return_value='cli'),
                  patch.object(e,'baseline',return_value=({},dict(capture='a',parts=[]))),
                  patch.object(e,'invoke',return_value={}),patch.object(e,'persist',return_value={'parts':[1]}),
                  redirect_stderr(io.StringIO()),redirect_stdout(io.StringIO())):
                self.assertEqual(e.main(),2)
            self.assertFalse((out/'snapshot.json').exists())
            self.assertTrue((out/'intent.json').exists())

    def test_output_never_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            args=['editor.py','--session','s','--out',tmp]
            with (patch.object(sys,'argv',args),patch.object(e.shutil,'which',return_value='cli'),
                  patch.object(e,'invoke') as called,redirect_stderr(io.StringIO())):
                self.assertEqual(e.main(),2)
                called.assert_not_called()


if __name__=='__main__':
    unittest.main()
