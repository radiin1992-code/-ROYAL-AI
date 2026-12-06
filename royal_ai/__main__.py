from .match import run_policy_tournament


def main():
    print("ROYAL AI — LOCAL POLICY TOURNAMENT")
    results = run_policy_tournament(rounds=2)
    for result in results:
        print(
            f"{result['archetype']:12} winner={result['winner']:9} "
            f"seconds={result['seconds_played']:3} "
            f"tower_hp={result['blue_tower_hp']:.0f}:{result['red_tower_hp']:.0f} "
            f"plays={result['plays']:3} invalid={result['invalid_actions']}"
        )
    wins = sum(item["winner"] == "blue" for item in results)
    draws = sum(item["winner"] == "draw" for item in results)
    losses = sum(item["winner"] == "red" for item in results)
    print(f"Policy score: {wins} wins / {draws} draws / {losses} losses in {len(results)} sandbox matches")
    if any(item["invalid_actions"] for item in results):
        raise SystemExit("Tournament failed: invalid actions detected")


if __name__ == "__main__":
    main()
