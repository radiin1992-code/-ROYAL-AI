from .cards import STARTER_DECK
from .models import BattleState,PlayerState
from .engine import BattleEngine
from .agent import StrategyAgent
def new_match():
 players={s:PlayerState(5,STARTER_DECK[:4].copy(),STARTER_DECK[4:].copy()) for s in ("blue","red")}
 return BattleState(players=players)
def simulate(max_seconds=180):
 state=new_match();engine=BattleEngine();agents={s:StrategyAgent() for s in ("blue","red")}
 for _ in range(max_seconds):
  for side in ("blue","red"):engine.apply(state,side,agents[side].choose(state,side))
  engine.tick(state)
  if state.winner:break
 return state
