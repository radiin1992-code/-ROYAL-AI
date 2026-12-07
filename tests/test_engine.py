import unittest
from royal_ai.cards import STARTER_DECK, CARDS
from royal_ai.engine import BattleEngine
from royal_ai.models import Action,BattleState,PlayerState,Unit
from royal_ai.match import simulate, run_policy_tournament, new_match, CycleOpponent, PassiveOpponent
from royal_ai.agent import StrategyAgent
from royal_ai.opponent import OpponentCycle
from royal_ai.planner import target_for_action
from royal_ai.observer import ScreenshotObserver, Observation, Detection
from royal_ai.advisor import ScreenshotAdvisor
import numpy as np

class Tests(unittest.TestCase):
 def make(self):
  return BattleState(players={s:PlayerState(5,STARTER_DECK[:4].copy(),STARTER_DECK[4:].copy()) for s in ("blue","red")})
 def test_catalogue_fallback_units_have_nonzero_sandbox_stats(self):
  for name,card in CARDS.items():
   if card.role not in ("spell","unsupported_spell"):
    with self.subTest(card=name):
     self.assertGreater(card.hp,0)
     if card.role != "building": self.assertGreater(card.damage,0)
 def test_valid_play(self):
  s=self.make();self.assertTrue(BattleEngine().apply(s,"blue",Action("play","knight","left")));self.assertEqual(s.players["blue"].elixir,2);self.assertEqual(len(s.units),1)
 def test_not_in_hand(self):self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","wizard","left")))
 def test_later_attacker_does_not_waste_hit_on_already_defeated_troop(self):
  state=BattleState()
  first_attacker=Unit("Mini P.E.K.K.A","blue","left",600,600,100,0,10,"tank_killer",progress=.5)
  second_attacker=Unit("Musketeer","blue","left",600,600,100,0,10,"ranged",progress=.5)
  weak=Unit("Skeletons","red","left",50,50,10,0,1,"swarm",progress=.5)
  strong=Unit("Giant","red","left",500,500,10,0,1,"win_condition",progress=.5)
  state.units.extend([first_attacker,second_attacker,weak,strong])
  BattleEngine().tick(state,1)
  self.assertEqual(strong.hp,400)
  self.assertFalse(any(unit.name == "Skeletons" for unit in state.units))

 def test_splash_attacks_multiple_targets_instead_of_multiplying_one_hit(self):
  state=BattleState()
  attacker=Unit("Wizard","blue","left",500,500,100,0,10,"splash",splash=True,progress=.5)
  first=Unit("Skeletons","red","left",300,300,10,0,1,"swarm",progress=.5)
  second=Unit("Goblins","red","left",300,300,10,0,1,"swarm",progress=.55)
  state.units.extend([attacker,first,second])
  BattleEngine().tick(state,1)
  self.assertEqual(first.hp,200)
  self.assertEqual(second.hp,200)
 def test_spell_does_not_hit_distant_troops_in_the_same_lane(self):
  state=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  first=Unit("Archers","red","left",500,500,50,1,3,"ranged",screen_x=.20,screen_y=.25)
  second=Unit("Musketeer","red","left",500,500,80,1,3,"ranged",screen_x=.80,screen_y=.75)
  state.units.extend([first,second])
  self.assertTrue(BattleEngine().apply(state,"blue",Action("play","fireball","left","spell_cluster")))
  self.assertEqual(first.hp,500)
  self.assertEqual(second.hp,500)
 def test_sandbox_spell_uses_lane_progress_when_screen_positions_are_absent(self):
  state=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  first=Unit("Archers","red","left",500,500,50,1,3,"ranged",progress=.48)
  second=Unit("Musketeer","red","left",500,500,80,1,3,"ranged",progress=.54)
  state.units.extend([first,second])
  self.assertTrue(BattleEngine().apply(state,"blue",Action("play","fireball","left","spell_cluster")))
  self.assertEqual(first.hp,240)
  self.assertEqual(second.hp,240)
 def test_sandbox_spell_does_not_cluster_far_apart_progress(self):
  state=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  first=Unit("Archers","red","left",500,500,50,1,3,"ranged",progress=.20)
  second=Unit("Musketeer","red","left",500,500,80,1,3,"ranged",progress=.80)
  state.units.extend([first,second])
  self.assertTrue(BattleEngine().apply(state,"blue",Action("play","fireball","left","spell_cluster")))
  self.assertEqual(first.hp,500)
  self.assertEqual(second.hp,500)

 def test_spell_hits_each_member_of_the_selected_cluster(self):
  state=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  first=Unit("Archers","red","left",500,500,50,1,3,"ranged",screen_x=.40,screen_y=.38)
  second=Unit("Musketeer","red","left",500,500,80,1,3,"ranged",screen_x=.46,screen_y=.42)
  state.units.extend([first,second])
  self.assertTrue(BattleEngine().apply(state,"blue",Action("play","fireball","left","spell_cluster")))
  self.assertEqual(first.hp,240)
  self.assertEqual(second.hp,240)
 def test_four_card_hand_cycles_after_each_play(self):
  state=self.make();engine=BattleEngine();player=state.players["blue"]
  for _ in range(12):
   affordable=next((card for card in player.hand if CARDS[card].cost<=player.elixir),None)
   if affordable is None:
    engine.tick(state,10)
    affordable=next(card for card in player.hand if CARDS[card].cost<=player.elixir)
   self.assertTrue(engine.apply(state,"blue",Action("play",affordable,"left","back")))
   self.assertEqual(len(player.hand),4)
   self.assertEqual(len(player.draw_pile),4)
  self.assertEqual(player.played,12)
 def test_unaffordable(self):
  s=self.make();s.players["blue"].elixir=0;self.assertFalse(BattleEngine().apply(s,"blue",Action("play","giant","left")))
 def test_invalid_placement(self):self.assertFalse(BattleEngine().apply(self.make(),"blue",Action("play","knight","left","invalid")))
 def test_win_condition_placed_behind(self):
  s=BattleState(players={"blue":PlayerState(5,["giant"],[]),"red":PlayerState()});a=StrategyAgent().choose(s,"blue");self.assertEqual(a.card,"giant");self.assertEqual(a.placement,"back")
 def test_spell_not_wasted_on_small_single_target(self):
  s=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()});s.units.append(Unit("Skeletons","red","left",100,100,25,1.5,1,"swarm",progress=.1));self.assertEqual(StrategyAgent().choose(s,"blue").kind,"wait")
 def test_spell_targets_a_real_screen_space_cluster(self):
  state=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  state.units.append(Unit("archers","red","left",300,300,50,1,3,"ranged",progress=.6,screen_x=.40,screen_y=.38))
  state.units.append(Unit("musketeer","red","left",400,400,80,1,3,"ranged",progress=.62,screen_x=.46,screen_y=.42))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.card,"fireball")
  self.assertEqual(action.placement,"spell_cluster")
 def test_spell_is_not_wasted_on_spread_troops_in_the_same_lane(self):
  state=BattleState(players={"blue":PlayerState(5,["fireball"],[]),"red":PlayerState()})
  state.units.append(Unit("archers","red","left",300,300,50,1,3,"ranged",progress=.6,screen_x=.20,screen_y=.25))
  state.units.append(Unit("musketeer","red","left",400,400,80,1,3,"ranged",progress=.62,screen_x=.80,screen_y=.75))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.kind,"wait")
 def test_defend_lane_under_pressure(self):
  s=BattleState(players={"blue":PlayerState(5,["mini_pekka"],[]),"red":PlayerState()});s.units.append(Unit("Giant","red","right",1500,1500,150,0.6,1,"win_condition",progress=.7));a=StrategyAgent().choose(s,"blue");self.assertEqual(a.lane,"right");self.assertEqual(a.placement,"defensive")
 def test_live_enemy_velocity_prioritizes_the_lane_advancing_toward_tower(self):
  state=BattleState(players={"blue":PlayerState(10,["mini_pekka"],[]),"red":PlayerState()})
  state.units.append(Unit("Giant","red","left",1500,1500,150,.6,1,"win_condition",progress=.60,velocity_y=.22))
  state.units.append(Unit("Giant","red","right",1500,1500,150,.6,1,"win_condition",progress=.60,velocity_y=-.22))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.lane,"left")
  self.assertEqual(action.placement,"defensive")
 def test_match(self):self.assertLessEqual(simulate(20).time_left,180)
 def test_tournament_runs_all_archetypes_without_invalid_actions(self):
  results=run_policy_tournament(rounds=1)
  self.assertEqual({r["archetype"] for r in results},{"passive_control","beatdown","cycle","air","bridge_spam","bait"})
  self.assertEqual(len(results),6)
  for result in results:
   self.assertEqual(result["invalid_actions"],0)
   self.assertGreater(result["seconds_played"],0)
   self.assertIn(result["winner"],("blue","red","draw","time_limit"))
 def test_strategy_can_damage_an_undefended_tower(self):
  state=simulate(180,blue_agent=StrategyAgent(),red_agent=PassiveOpponent())
  red_tower_hp=sum(t.hp for (side,_),t in state.towers.items() if side=="red")
  self.assertLess(red_tower_hp,3600)
  self.assertFalse(any(line.startswith("INVALID_ACTION:") for line in state.log))
 def test_match_accepts_different_valid_decks(self):
  blue=["hog_rider","cannon","musketeer","fireball","skeletons","ice_spirit","the_log","ice_golem"]
  red=["golem","baby_dragon","night_witch","tornado","lightning","barbarian_barrel","mega_minion","tombstone"]
  state=simulate(15,blue,red,StrategyAgent(),CycleOpponent())
  self.assertLessEqual(state.time_left,180)
  self.assertFalse(any(line.startswith("INVALID_ACTION:") for line in state.log))
 def test_explicit_empty_deck_is_rejected(self):
  with self.assertRaises(ValueError):
   new_match(blue_deck=[])
 def test_duplicate_cards_in_deck_are_rejected(self):
  duplicate=["knight","knight","giant","fireball","skeletons","musketeer","mini_pekka","zap"]
  with self.assertRaises(ValueError):
   new_match(blue_deck=duplicate)

 def test_elixir_regeneration_uses_normal_and_double_rates(self):
  state=new_match()
  engine=BattleEngine()
  state.time_left=62
  before=state.players["blue"].elixir
  engine.tick(state,1)
  normal=state.players["blue"].elixir-before
  state.time_left=61
  before=state.players["blue"].elixir
  engine.tick(state,1)
  double=state.players["blue"].elixir-before
  self.assertAlmostEqual(normal,1/2.8,places=5)
  self.assertAlmostEqual(double,1/1.4,places=5)
 def test_ground_only_hand_waits_against_air_threat(self):
  state=BattleState(players={"blue":PlayerState(10,["mini_pekka","skeletons","giant","cannon"],[]),"red":PlayerState()})
  state.units.append(Unit("Balloon","red","left",1200,1200,180,.7,1,"win_condition",air=True,progress=.72))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.kind,"wait")
 def test_ground_threat_is_defended_even_when_other_lane_has_air_threat(self):
  state=BattleState(players={"blue":PlayerState(10,["mini_pekka","musketeer","fireball","giant"],[]),"red":PlayerState()})
  state.units.append(Unit("Balloon","red","left",1200,1200,180,.7,1,"win_condition",air=True,progress=.72))
  state.units.append(Unit("Giant","red","right",1800,1800,200,.6,1,"win_condition",progress=.72))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.card,"mini_pekka")
  self.assertEqual(action.lane,"right")
 def test_ground_counter_is_allowed_when_ally_covers_air_threat(self):
  state=BattleState(players={"blue":PlayerState(10,["mini_pekka","musketeer","fireball","giant"],[]),"red":PlayerState()})
  state.units.append(Unit("Balloon","red","left",1200,1200,180,.7,1,"win_condition",air=True,progress=.72))
  state.units.append(Unit("Giant","red","left",1800,1800,200,.6,1,"win_condition",progress=.68))
  state.units.append(Unit("musketeer","blue","left",360,360,82,1,3.5,"ranged",air=True,progress=.55))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.card,"mini_pekka")
  self.assertEqual(action.lane,"left")
 def test_agent_defends_balloon_with_air_targeting_counter(self):
  state=BattleState(players={"blue":PlayerState(5,["musketeer","skeletons","zap","giant"],[]),"red":PlayerState()})
  state.units.append(Unit("Balloon","red","right",1200,1200,180,.7,1,"win_condition",air=True,progress=.72))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.card,"musketeer")
  self.assertEqual(action.lane,"right")
 def test_agent_uses_mini_pekka_against_mega_knight(self):
  state=BattleState(players={"blue":PlayerState(5,["mini_pekka","skeletons","zap","giant"],[]),"red":PlayerState()})
  state.units.append(Unit("mega_knight","red","left",2000,2000,220,.7,1,"win_condition",progress=.68))
  action=StrategyAgent().choose(state,"blue")
  self.assertEqual(action.card,"mini_pekka")
  self.assertEqual(action.lane,"left")
 def test_opponent_cycle_is_history_not_fake_hand(self):
  tracker=OpponentCycle();tracker.record_play("Hog Rider");data=tracker.estimate();self.assertEqual(data["recently_played"],["hog rider"]);self.assertEqual(data["confidence"],"observed-history-only")
 def test_observer_returns_structured_landscape_observation(self):
  image=np.zeros((576,1024,3),dtype=np.uint8)
  observation=ScreenshotObserver(template_dir="missing_templates").observe(image)
  self.assertEqual(observation.width,1024)
  self.assertEqual(observation.height,576)
  self.assertIsNotNone(observation.elixir)
  self.assertTrue(observation.warnings)
 def test_screenshot_advisor_connects_perception_to_action(self):
  class FakeObserver:
   layout=type("Layout",(),{"arena":(0.04,0.12,0.96,0.82)})()
   def observe(self, _):
    return Observation(width=1024,height=576,elixir=5,own_hand=["giant"],
      visible_units=[Detection("hog_rider",0.95,(250,180,300,230))])
  advice=ScreenshotAdvisor(observer=FakeObserver()).analyze("frame")
  self.assertEqual(advice.action.card,"giant")
  self.assertEqual(advice.action.kind,"play")
  self.assertIsNotNone(advice.target)
 def test_screen_target(self):
  target=target_for_action(Action("play","giant","right","back"));self.assertEqual(target.lane,"right");self.assertEqual(target.x,.73);self.assertEqual(target.y,.82)
if __name__=="__main__":unittest.main()
