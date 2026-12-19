import json,pathlib,sys,unittest,copy
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'engine'))
from produce import validate,timeline,cues,make_frame,GRINCH_BEATS,split_sentences,beat_for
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
    def test_grinch_every_sentence_has_acting_beat(self):
        total=0
        for i,c in enumerate(self.ep['chapters']):
            sentences=split_sentences(c['narration'])
            self.assertEqual(len(sentences),len(GRINCH_BEATS[i]),f'chapter {i}')
            total+=len(sentences)
            weights=[len(x.split()) for x in sentences]
            for j in range(len(sentences)):
                local=c['seconds']*(sum(weights[:j])+weights[j]/2)/sum(weights)
                beat=beat_for(self.ep,i,c,local)
                self.assertEqual(beat['sentence_index'],j)
                self.assertTrue(beat['boy_pose'] and beat['guest_pose'] and beat['prop'] and beat['label'])
        self.assertEqual(total,131)
    def test_acting_frames_change_with_line(self):
        c=self.ep['chapters'][0]
        a=make_frame(self.ep,2,c,'Parents happy',chapter_index=0,local_t=2)
        b=make_frame(self.ep,18,c,'Toy taken',chapter_index=0,local_t=18)
        self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_all_episodes_have_saved_acting_briefs(self):
        for name in ('future-episode','grinch','santa','elsa-anna'):
            text=(ROOT/'briefs'/f'{name}-acting-brief.md').read_text()
            self.assertIn('acting',text.lower())
            self.assertIn('static',text.lower())
    def test_narration_names_character_not_your_brother(self):
        for name in ('grinch','santa','elsa-anna'):
            ep=json.loads((ROOT/'episodes'/f'{name}.json').read_text())
            text=' '.join(c['narration'] for c in ep['chapters']).lower()
            self.assertNotIn('your brother',text,name)
            self.assertNotIn('your sister',text,name)
            self.assertNotIn('your sibling',text,name)
    def test_backlog_unique(self):
        b=json.loads((ROOT/'episodes/backlog.json').read_text()); ids=[x['id'] for x in b['episodes']]
        self.assertEqual(len(ids),len(set(ids))); self.assertTrue(set(b['seasonal_release_order'])<=set(ids))
if __name__=='__main__': unittest.main()
