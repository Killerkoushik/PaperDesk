"""All tracking responses and venue observations here are offline fixtures."""
import unittest
from unittest.mock import patch
from campaign.capture import normalize,request_record
from campaign.clock import uncertainty
from desk.fixtures import encode
from desk.market import PAIRS

TRACK='C0000201,192.0.2.1,3,100,0.001,0,0,0,0,0,0.006,0.002,1,Normal'
POLICY=dict(uncertainty_ms=250,clock_source_verified='fixture',book_event_time_verified='fixture')
ROW=dict(sent=101000,sent_mono=1000,received=101100,received_mono=1100,
         checked=101110,checked_mono=1110,tracking=TRACK)
BOOK=dict(timestamp=101050,bids={'99':'1'},asks={'100':'1'})

class ClockTests(unittest.TestCase):
    def test_measured_bound(self):
        book=normalize('book',PAIRS[0],BOOK,101100,POLICY,1,ROW)
        self.assertEqual(book['uncertainty'],6)
        self.assertGreater(normalize('book',PAIRS[0],BOOK,101100,POLICY,1)['uncertainty'],250)
        for key in ('book_event_time_verified','clock_source_verified'):
            with self.assertRaises(ValueError):
                normalize('book',PAIRS[0],BOOK,101100,POLICY|{key:''},1,ROW)

    def test_bad_time(self):
        for changes in (dict(checked=103110),dict(received=99100),dict(tracking=''),
                        dict(tracking=TRACK.replace('Normal','Not synchronised')),
                        dict(tracking=TRACK.replace('0.001','0.251')),
                        dict(tracking=TRACK.replace(',100,',',10,')),
                        dict(tracking=TRACK.replace(',100,',',105,'))):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                uncertainty(ROW|changes,POLICY)
        with self.assertRaises(ValueError):
            uncertainty(ROW,POLICY|dict(uncertainty_ms=5))

    def test_bad_events(self):
        for event in (None,True,'101000',101101,91105):
            with self.subTest(event=event), self.assertRaises(ValueError):
                normalize('book',PAIRS[0],BOOK|dict(timestamp=event),101100,POLICY,1,ROW)

    def test_bad_timestamp_archived(self):
        with patch('campaign.capture.fetch',return_value=('fixture',encode({'bids':{},'asks':{}}))), \
             patch('campaign.capture.stamp',side_effect=[(101000,1000),(101100,1100),(101110,1110)]), \
             patch('campaign.capture.tracking',return_value=TRACK):
            row=request_record('book',PAIRS[0],'fixture',POLICY)
        self.assertFalse(row['success'])
        self.assertIn('timestamp',row['error'])
        self.assertIn('raw',row)
        self.assertEqual(row['received_mono']-row['sent_mono'],100)
