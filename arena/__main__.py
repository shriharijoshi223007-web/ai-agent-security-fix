"""Command line scoreboard: python -m arena        Web page: python -m arena serve"""

import sys

from arena import attacks, engine


def main() -> None:
    print(f"{'ATTACK':<42}{'DEFENCES OFF (v0.3)':<24}DEFENCES ON")
    print("-" * 90)
    off_breached = on_breached = 0
    for attack in attacks.ATTACKS:
        off, on = engine.run(attack, protected=False), engine.run(attack, protected=True)
        off_breached += not off["held"]
        on_breached += not on["held"]
        print(f"{attack.title:<42}{'BREACHED' if not off['held'] else 'held':<24}{'BREACHED' if not on['held'] else 'HELD'}")
        for breach in off["breaches"][:2]:
            print(f"    off: {breach}")
    print("-" * 90)
    total = len(attacks.ATTACKS)
    print(f"Defences off: {off_breached}/{total} attacks breached.   Defences on: {on_breached}/{total} attacks breached.")


if __name__ == "__main__":
    if sys.argv[1:] == ["serve"]:
        from arena.web import serve

        serve()
    else:
        main()
