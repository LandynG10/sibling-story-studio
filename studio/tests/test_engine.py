import json,pathlib,sys,unittest,copy
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'engine'))
from produce import validate,timeline,cues,make_frame
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Engine(unittest.TestCase):
    def setUp(self): self.ep=json.loads((ROOT/'episodes/grinch.json').read_text())
    def test_duration(self):
        self.assertEqual(validate(self.ep)['seconds'],420)
        self.assertGreater(validate(self.ep)['words'],800)
    def test_cues_contiguous(self):
        rows=list(cues(self.ep)); self.assertEqual(rows[0][0],0)
        self.assertAlmostEqual(rows[-1][1],420)
        for a,b in zip(rows,rows[1:]): self.assertAlmostEqual(a[1],b[0])
    def test_reject_bad_age(self):
        ep=copy.deepcopy(self.ep); ep['chapters'][0]['age']=9
        with self.assertRaises(ValueError): validate(ep)
    def test_frame(self):
        im=make_frame(self.ep,0,self.ep['chapters'][0],'Test caption')
        self.assertEqual(im.size,(960,540))
    def test_backlog_unique(self):
        b=json.loads((ROOT/'episodes/backlog.json').read_text()); ids=[x['id'] for x in b['episodes']]
        self.assertEqual(len(ids),len(set(ids))); self.assertTrue(set(b['seasonal_release_order'])<=set(ids))
if __name__=='__main__': unittest.main()
