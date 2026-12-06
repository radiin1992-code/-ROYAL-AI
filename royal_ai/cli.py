from .agent import StrategyAgent
from .engine import BattleEngine
from .models import BattleState

def main():
    state = BattleState()
    engine, agent = BattleEngine(), StrategyAgent()
    print("ROYAL AI sandbox — illustrative simulation, not the official game")
    for _ in range(30):
        action = agent.choose(state, "blue")
        if action.kind == "play":
            engine.apply(state, "blue", action)
            print(f"AI plays {action.card} in {action.lane} lane")
        engine.tick(state, 1)
        if state.winner:
            break
    print(f"Time left: {state.time_left}s | blue elixir: {state.players['blue'].elixir:.1f}")
    print("Tower HP:", {f"{s}-{l}": round(t.hp, 1) for (s,l),t in state.towers.items()})
    print("Winner:", state.winner or "undecided")

if __name__ == "__main__":
    main()
