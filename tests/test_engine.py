import unittest
from royal_ai.cards import STARTER_DECK
from royal_ai.engine import BattleEngine
from royal_ai.models import Action,BattleState,PlayerState,Unit
from royal_ai.match import simulate
from royal_ai.agent import StrategyAgent

class Tests(unittest.TestCase):
 def make(self):
  return BattleState(players={s:PlayerState(5,STARTER_DECK[:4].copy(),STARTER_DECK[4:].copy()) for s in ("blue","red")})

 def test_valid_play(self):
  s=self.make()
  self.assertTrue(BattleEngine().apply(s,"blue",Action("play","knight","left")))
  self.assertEqual(s.players["blue"].elixir,2)
  self.assertEqual(len(s.units),1)

 def test_not_in_hand(self):
  self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","wizard","left")))

 def test_unaffordable(self):
  s=self.make();s.players["blue"].elixir=0
  self.assertFalse(BattleEngine().apply(s,"blue",Action("play","giant","left")))

 def test_invalid_placement(self):
  self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","knight","left","invalid")))

 def test_win_condition_placed_behind(self):
  s=BattleState(players={"blue":PlayerState(5,["giant"],[]),"red":PlayerState()})
  action=StrategyAgent().choose(s,"blue")
  self.assertEqual(action.card,"giant")
  self.assertEqual(action.placement,"back")

 def test_spell_not_wasted_on_small_single_target(self):
  s=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  s.units.append(Unit("Skeletons","red","left",100,100,25,1.5,1,"swarm",progress=.1))
  self.assertEqual(StrategyAgent().choose(s,"blue").kind,"wait")

 def test_defend_lane_under_pressure(self):
  s=BattleState(players={"blue":PlayerState(5,["mini_pekka"],[]),"red":PlayerState()})
  s.units.append(Unit("Giant","red","right",1500,1500,150,0.6,1,"win_condition",progress=.7))
  action=StrategyAgent().choose(s,"blue")
  self.assertEqual(action.lane,"right")
  self.assertEqual(action.placement,"defensive")

 def test_match(self):
  self.assertLessEqual(simulate(20).time_left,180)

if __name__=="__main__":
 unittest.main()
