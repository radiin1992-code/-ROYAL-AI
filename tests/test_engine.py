import unittest
from royal_ai.cards import STARTER_DECK
from royal_ai.engine import BattleEngine
from royal_ai.models import Action,BattleState,PlayerState,Unit
from royal_ai.match import simulate
from royal_ai.agent import StrategyAgent
from royal_ai.opponent import OpponentCycle
from royal_ai.planner import target_for_action
from royal_ai.observer import ScreenshotObserver, Observation, Detection
from royal_ai.advisor import ScreenshotAdvisor
import numpy as np

class Tests(unittest.TestCase):
 def make(self):
  return BattleState(players={s:PlayerState(5,STARTER_DECK[:4].copy(),STARTER_DECK[4:].copy()) for s in ("blue","red")})
 def test_valid_play(self):
  s=self.make();self.assertTrue(BattleEngine().apply(s,"blue",Action("play","knight","left")));self.assertEqual(s.players["blue"].elixir,2);self.assertEqual(len(s.units),1)
 def test_not_in_hand(self):self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","wizard","left")))
 def test_unaffordable(self):
  s=self.make();s.players["blue"].elixir=0;self.assertFalse(BattleEngine().apply(s,"blue",Action("play","giant","left")))
 def test_invalid_placement(self):self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","knight","left","invalid")))
 def test_win_condition_placed_behind(self):
  s=BattleState(players={"blue":PlayerState(5,["giant"],[]),"red":PlayerState()});a=StrategyAgent().choose(s,"blue");self.assertEqual(a.card,"giant");self.assertEqual(a.placement,"back")
 def test_spell_not_wasted_on_small_single_target(self):
  s=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()});s.units.append(Unit("Skeletons","red","left",100,100,25,1.5,1,"swarm",progress=.1));self.assertEqual(StrategyAgent().choose(s,"blue").kind,"wait")
 def test_defend_lane_under_pressure(self):
  s=BattleState(players={"blue":PlayerState(5,["mini_pekka"],[]),"red":PlayerState()});s.units.append(Unit("Giant","red","right",1500,1500,150,0.6,1,"win_condition",progress=.7));a=StrategyAgent().choose(s,"blue");self.assertEqual(a.lane,"right");self.assertEqual(a.placement,"defensive")
 def test_match(self):self.assertLessEqual(simulate(20).time_left,180)
 def test_opponent_cycle_is_history_not_fake_hand(self):
  tracker=OpponentCycle();tracker.record_play("Hog Rider");data=tracker.estimate();self.assertEqual(data["recently_played"],["hog rider"]);self.assertEqual(data["confidence"],"observed-history-only")
 def test_observer_returns_structured_portrait_observation(self):
  image=np.zeros((1024,576,3),dtype=np.uint8)
  observation=ScreenshotObserver(template_dir="missing_templates").observe(image)
  self.assertEqual(observation.width,576)
  self.assertEqual(observation.height,1024)
  self.assertIsNotNone(observation.elixir)
  self.assertTrue(observation.warnings)
 def test_screenshot_advisor_connects_perception_to_action(self):
  class FakeObserver:
   layout=type("Layout",(),{"arena":(0.04,0.12,0.96,0.82)})()
   def observe(self, _):
    return Observation(width=576,height=1024,elixir=5,own_hand=["giant"],
      visible_units=[Detection("hog_rider",0.95,(250,180,300,230))])
  advice=ScreenshotAdvisor(observer=FakeObserver()).analyze("frame")
  self.assertEqual(advice.action.card,"giant")
  self.assertEqual(advice.action.kind,"play")
  self.assertIsNotNone(advice.target)
 def test_screen_target(self):
  target=target_for_action(Action("play","giant","right","back"));self.assertEqual(target.lane,"right");self.assertEqual(target.x,.73);self.assertEqual(target.y,.82)
if __name__=="__main__":unittest.main()
