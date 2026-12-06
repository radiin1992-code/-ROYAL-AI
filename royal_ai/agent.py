from .cards import CARDS
from .models import Action
class StrategyAgent:
 """Explainable heuristic policy for sandbox matches."""
 def choose(self,state,side="blue"):
  p=state.players[side];threat={l:[u for u in state.units if u.side!=side and u.lane==l] for l in ("left","right")}
  lane=max(threat,key=lambda l:sum(u.hp+u.damage*2 for u in threat[l]))
  choices=[]
  for name in p.hand:
   c=CARDS.get(name)
   if not c or c.cost>p.elixir:continue
   pressure=sum(u.hp+2*u.damage for u in threat[lane]);score=(min(80,pressure*.035) if threat[lane] and c.role in ("splash","tank_killer","ranged","spell") else 0)
   if not threat[lane] and c.role=="win_condition":score+=25
   if c.role=="spell":score+=max(0,len(threat[lane])-1)*8
   score+=(5-c.cost)*1.5;choices.append((score,name))
  return Action("play",max(choices)[1],lane) if choices else Action("wait")
