import json, tempfile, unittest
from pathlib import Path
from tracker.app import parse_response, Store

class TrackerTests(unittest.TestCase):
    def test_parse_events_and_latest(self):
        p=json.loads(Path('fixtures/sample_response.json').read_text())
        s=parse_response(p,'LT148565168SG')
        self.assertEqual(s.current_status,'In Transit')
        self.assertEqual(len(s.events),2)
        self.assertEqual(s.events[-1].location,'Giza')
    def test_malformed(self):
        with self.assertRaises(ValueError): parse_response('not json','X')
    def test_state_and_duplicate_event(self):
        with tempfile.TemporaryDirectory() as d:
            st=Store(str(Path(d)/'t.db'))
            p={'Status':'In Transit','Events':[{'Description':'Arrived','Date':'2026-01-01'}]}
            s=parse_response(p,'X'); self.assertEqual(st.apply(s,True),[])
            self.assertEqual(st.apply(s),[])
            st.queue('X','initial',{'x':1}); st.queue('X','initial',{'x':1})
            self.assertEqual(len(st.pending()),1)
    def test_status_change(self):
        with tempfile.TemporaryDirectory() as d:
            st=Store(str(Path(d)/'t.db'))
            st.apply(parse_response({'Status':'A','Events':[]},'X'),True)
            changes=st.apply(parse_response({'Status':'B','Events':[]},'X'))
            self.assertEqual(changes[0][0],'status')

if __name__=='__main__': unittest.main()
