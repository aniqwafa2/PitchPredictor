import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent


class Config:
    def __init__(self) -> None:
        self.SPORTSCORE_SRC = os.getenv("SPORTSCORE_SRC", "pitchpredictor-cli")
        self.SYNC_HOUR = int(os.getenv("SYNC_HOUR", "6"))
        self.SYNC_MINUTE = int(os.getenv("SYNC_MINUTE", "0"))
        self.DATABASE_PATH = Path(os.getenv("DATABASE_PATH", ROOT_DIR / "data" / "database.sqlite"))
        self.WEIGHT_RECENT_FORM = float(os.getenv("WEIGHT_RECENT_FORM", "0.25"))
        self.WEIGHT_PERFORMANCE = float(os.getenv("WEIGHT_PERFORMANCE", "0.20"))
        self.WEIGHT_SENTIMENT = float(os.getenv("WEIGHT_SENTIMENT", "0.05"))
        self.WEIGHT_CONSISTENCY = float(os.getenv("WEIGHT_CONSISTENCY", "0.10"))
        self.WEIGHT_REPUTATION = float(os.getenv("WEIGHT_REPUTATION", "0.40"))

    def ensure_db_dir(self) -> None:
        self.DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)


config = Config()


TEAM_PRESTIGE: dict[str, float] = {
    "real-madrid": 1.0,
    "barcelona": 0.95,
    "fc-barcelona": 0.95,
    "manchester-city": 0.95,
    "man-city": 0.95,
    "bayern-munich": 0.95,
    "fc-bayern-munich": 0.95,
    "paris-saint-germain": 0.90,
    "psg": 0.90,
    "liverpool": 0.90,
    "manchester-united": 0.85,
    "man-united": 0.85,
    "man-utd": 0.85,
    "arsenal": 0.85,
    "chelsea": 0.85,
    "juventus": 0.85,
    "inter-milan": 0.85,
    "inter": 0.85,
    "ac-milan": 0.80,
    "milan": 0.80,
    "borussia-dortmund": 0.80,
    "dortmund": 0.80,
    "atletico-madrid": 0.80,
    "tottenham-hotspur": 0.75,
    "tottenham": 0.75,
    "napoli": 0.75,
    "ajax": 0.75,
    "bayer-leverkusen": 0.75,
    "leverkusen": 0.75,
    "benfica": 0.70,
    "porto": 0.70,
    "sporting-cp": 0.65,
    "sporting-lisbon": 0.65,
    "marseille": 0.70,
    "roma": 0.70,
    "as-roma": 0.70,
    "lazio": 0.65,
    "rb-leipzig": 0.70,
    "leipzig": 0.70,
    "newcastle-united": 0.70,
    "newcastle": 0.70,
    "aston-villa": 0.65,
    "sevilla": 0.70,
    "villarreal": 0.65,
    "atalanta": 0.65,
    "monaco": 0.65,
    "lyon": 0.65,
    "olympique-lyon": 0.65,
    "nice": 0.55,
    "lille": 0.55,
    "rennes": 0.50,
    "west-ham-united": 0.60,
    "west-ham": 0.60,
    "eintracht-frankfurt": 0.60,
    "frankfurt": 0.60,
    "stuttgart": 0.55,
    "wolfsburg": 0.55,
    "fiorentina": 0.55,
    "bologna": 0.50,
    "real-betis": 0.55,
    "athletic-bilbao": 0.60,
    "valencia": 0.60,
    "feyenoord": 0.60,
    "psv-eindhoven": 0.60,
    "psv": 0.60,
    "celtic": 0.55,
    "rangers": 0.50,
    "galatasaray": 0.55,
    "fenerbahce": 0.50,
    "flamengo": 0.65,
    "palmeiras": 0.60,
    "river-plate": 0.55,
    "boca-juniors": 0.55,
    "al-hilal": 0.50,
    "al-nassr": 0.45,
    "club-brugge": 0.45,
    "shakhtar-donetsk": 0.50,
    "dinamo-zagreb": 0.45,
    "red-star-belgrade": 0.45,
    "olympiacos": 0.45,
    "copenhagen": 0.45,
    "fc-copenhagen": 0.45,
    "salzburg": 0.50,
    "red-bull-salzburg": 0.50,
    "slavia-prague": 0.40,
    "sao-paulo": 0.55,
    "corinthians": 0.50,
    "gremio": 0.45,
    "internacional": 0.45,
    "cruzeiro": 0.40,
    "santos": 0.45,
    "monterrey": 0.40,
    "america": 0.40,
}

LEAGUE_STRENGTH: dict[str, float] = {
    "premier-league": 1.0,
    "english-premier-league": 1.0,
    "epl": 1.0,
    "la-liga": 0.95,
    "laliga": 0.95,
    "laliga-santander": 0.95,
    "bundesliga": 0.90,
    "serie-a": 0.90,
    "ligue-1": 0.85,
    "ligue-1-uber-eats": 0.85,
    "primeira-liga": 0.75,
    "portuguese-liga": 0.75,
    "eredivisie": 0.70,
    "champions-league": 1.0,
    "uefa-champions-league": 1.0,
    "europa-league": 0.70,
    "uefa-europa-league": 0.70,
    "conference-league": 0.50,
    "uefa-conference-league": 0.50,
    "premier-league-2": 0.30,
    "belgian-pro-league": 0.55,
    "jupiler-pro-league": 0.55,
    "super-lig": 0.55,
    "turkish-super-lig": 0.55,
    "scottish-premiership": 0.50,
    "swiss-super-league": 0.45,
    "austrian-bundesliga": 0.45,
    "brasileirao": 0.65,
    "campeonato-brasileiro": 0.65,
    "argentine-primera": 0.55,
    "primera-division": 0.55,
    "mls": 0.50,
    "major-league-soccer": 0.50,
    "saudi-pro-league": 0.45,
    "chinese-super-league": 0.40,
    "j-league": 0.45,
    "j1-league": 0.45,
    "k-league": 0.35,
    "liga-mx": 0.50,
    "a-league": 0.35,
    "superliga": 0.30,
    "allsvenskan": 0.35,
    "eliteserien": 0.35,
    "super-league": 0.35,
    "championship": 0.60,
    "efl-championship": 0.60,
    "fa-cup": 0.60,
    "copa-del-rey": 0.55,
    "dfb-pokal": 0.55,
    "coppa-italia": 0.55,
    "coupe-de-france": 0.50,
}


def _normalize_name(name: str) -> str:
    return (
        name.lower().strip().replace(" ", "-").replace("'", "-").replace(".", "").replace("_", "-")
    )


def lookup_team_prestige(team_name: str | None) -> float:
    if not team_name:
        return 0.5
    return TEAM_PRESTIGE.get(_normalize_name(team_name), 0.5)


def lookup_league_strength(league_name: str | None) -> float:
    if not league_name:
        return 0.5
    return LEAGUE_STRENGTH.get(_normalize_name(league_name), 0.5)
