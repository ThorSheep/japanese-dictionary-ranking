"""Behavior checks for the frozen fourth ranking; no dictionary download needed."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'hw3-kana'))
from experiment_yu_yo import is_yu_yo_confusion,rankings
from experiment import editset


class FourthRankingTests(unittest.TestCase):
    def test_only_one_small_yu_yo_swap_anywhere(self):
        for query,candidate in [('しょうぐ','しゅうぐ'),('きゅう','きょう'),('ゅあ','ょあ'),('あゅ','あょ'),('ゅょ','ょょ')]:
            self.assertTrue(is_yu_yo_confusion(query,candidate),(query,candidate))
        for query,candidate in [('きょう','きょう'),('きょう','きよう'),('きょう','きゅ'),('きょう','きょあ'),('ゅょ','ょゅ'),('ゆ','よ')]:
            self.assertFalse(is_yu_yo_confusion(query,candidate),(query,candidate))

    def test_exact_match_beats_common_confusion(self):
        dictionary={'きゅう':False,'きょう':True,'きゅ':True}
        result=rankings('きゅう',dictionary,'きゅょう')
        self.assertEqual(result['exact_confusion_common'][0],'きゅう')
        self.assertEqual(result['common_first'][0],'きゅ')

    def test_uncommon_confusion_beats_other_common_candidates(self):
        dictionary={'しゅうぐ':False,'しょう':True,'しょうぐん':True}
        result=rankings('しょうぐ',dictionary,'しゅょうぐん')
        self.assertEqual(result['exact_confusion_common'][0],'しゅうぐ')
        self.assertNotEqual(result['exact_first'][0],'しゅうぐ')

    def test_commonness_and_unicode_resolve_same_priority(self):
        dictionary={'ょゅ':False,'ゅょ':True,'あゅ':True,'ゅあ':False}
        result=rankings('ゅゅ',dictionary,'あゅょ')
        self.assertEqual(result['exact_confusion_common'],['ゅょ','ょゅ','あゅ','ゅあ'])

    def test_all_methods_share_unchanged_candidates(self):
        dictionary={'しょう':True,'しゅう':False,'しよう':False,'しょうぐ':True}
        query='しょう';alphabet='しゅょようぐ'
        expected=editset(query,alphabet,dictionary)|{query}
        result=rankings(query,dictionary,alphabet)
        for words in result.values():
            self.assertEqual(set(words),expected)
        self.assertEqual(result['distance_lexical'],sorted(expected,key=lambda word:(word!=query,word)))
        self.assertEqual(result['exact_first'],sorted(expected,key=lambda word:(word!=query,not dictionary[word],word)))
        self.assertEqual(result['common_first'],sorted(expected,key=lambda word:(not dictionary[word],word!=query,word)))


if __name__=='__main__':
    unittest.main()
