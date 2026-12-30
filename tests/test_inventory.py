from pathlib import Path
from tempfile import TemporaryDirectory
import importlib.util
import unittest

root=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('course_index',root/'skills/final-weeks-jarvis/scripts/course_index.py')
ci=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ci)

class CourseInventory(unittest.TestCase):
    def test_lecture_order_does_not_include_homework_or_year(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name in ('CE225_Lecture20_2026.pdf','Lecture3.pdf','第10讲.pptx','HW9.pdf','HW9_Solutions.pdf','Midterm_FormulaSheet_2026.pdf','往年真题.pdf','Discussion 2.pdf'):
                (p/name).write_text(name,encoding='utf-8')
            study=ci.inventory([p])
            self.assertEqual([r['lecture_hint'] for r in study['files'] if r['folder']==ci.FOLDERS[1]], [3,10,20])
            self.assertEqual([study['counts'][k] for k in ci.FOLDERS[:6]],[1,3,1,1,1,1])
            self.assertFalse(study['issues'])
            self.assertTrue(all(not Path(x['file']).is_absolute() for x in study['files']))

    def test_name_conflicts_and_identical_content_are_different(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for d,data in [('one',b'abc'),('two',b'def')]:
                (p/d).mkdir()
                (p/d/'Lecture2.pdf').write_bytes(data)
            (p/'Lecture2-copy.pdf').write_bytes(b'abc')
            before={q:q.read_bytes() for q in p.rglob('*.pdf')}
            items=ci.inventory([p])['files']
            self.assertEqual(sum('duplicate_of' in x for x in items),1)
            self.assertEqual(sum('review' in x for x in items),2)
            self.assertEqual({q:q.read_bytes() for q in p.rglob('*.pdf')},before)

    def test_unknown_private_and_broken_files_are_not_silently_assigned(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name in ('成绩单.pdf','IMG_0123.png','lecture_4.pdf','.hidden.txt','notes.zip'):
                (p/name).write_bytes(b'' if 'lecture' in name else b'data')
            state=ci.inventory([p,p/'missing.pdf'])
            self.assertEqual(len(state['issues']),2)
            self.assertEqual(len(state['files']),3)
            self.assertTrue(all('review' in x for x in state['files']))

    def test_answer_folder_and_course_parent(self):
        self.assertEqual(ci.categorize('HW/solutions/HW3.pdf')[0],3)
        self.assertEqual(ci.categorize('Lecture 9/配图.jpg')[:2],(1,9))
        self.assertEqual(ci.categorize('作业/HW-2/题解.pdf')[0],3)
        self.assertEqual(ci.categorize('期末复习/笔记/第十二周.docx')[0],1)
        self.assertEqual(ci.categorize('CE225/lecture_09_HW_02.pdf')[0],2)

if __name__=='__main__':
    unittest.main()
