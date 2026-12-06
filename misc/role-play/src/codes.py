"""Team login codes, derived from TEAM_SEED and each team's name so nothing has to be generated or mounted.

python3 codes.py <TEAM_SEED>     # print the codes for the team sheets
"""

import hashlib
import hmac
import sys
from pathlib import Path

ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o, 1/l/i
TEAMS_FILE = Path(__file__).with_name("teams.txt")


def team_code(seed: str, team: str) -> str:
    digest = hmac.new(seed.encode(), f"team:{team}".encode(), hashlib.sha256).digest()
    chars = "".join(ALPHABET[b % len(ALPHABET)] for b in digest[:12])
    return f"{chars[:4]}-{chars[4:8]}-{chars[8:]}"


def load_teams(path: Path = TEAMS_FILE) -> list[str]:
    """Team names, one per line, as they appear on the CTFd scoreboard."""
    teams = [line.strip() for line in path.read_text().splitlines() if line.strip()]
    duplicates = sorted({t for t in teams if teams.count(t) > 1})
    if duplicates:
        raise ValueError(
            f"{path.name} lists a team more than once: {', '.join(duplicates)}"
        )
    return teams


def team_codes(seed: str, teams: list[str]) -> dict[str, str]:
    """Map each code to its team name."""
    codes = {team_code(seed, team): team for team in teams}
    if len(codes) != len(teams):
        raise ValueError("two teams got the same code; change TEAM_SEED")
    return codes


if __name__ == "__main__":
    codes = team_codes(sys.argv[1], load_teams())
    width = max(map(len, codes.values()))
    for code, team in codes.items():
        print(f"{team:<{width}}  {code}")
