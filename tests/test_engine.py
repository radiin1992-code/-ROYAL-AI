import unittest
from royal_ai.cards import STARTER_DECK
from royal_ai.engine import BattleEngine
from royal_ai.models import Action,BattleState,PlayerState
from royal_ai.match import simulate
class Tests(unittest.TestCase):
 def make(self):return BattleState(players={s:PlayerState(5,STARTER_DECK[:4].copy(),STARTER_DECK[4:].copy()) for s in ("blue","red")})
 def test_valid_play(self):
  s=self.make();self.assertTrue(BattleEngine().apply(s,"blue",Action("play","knight","left")));self.assertEqual(s.players["blue"].elixir,2);self.assertEqual(len(s.units),1)
 def test_not_in_hand(self):self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","wizard","left")))
 def test_unaffordable(self):
  s=self.make();s.players["blue"].elixir=0;self.assertFalse(BattleEngine().apply(s,"blue",Action("play","giant","left")))
 def test_match(self):self.assertLessEqual(simulate(20).time_left,180)
if __name__=="__main__":unittest.main()
