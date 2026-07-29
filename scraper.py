import os
import sys
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup

CONFIG_CSV = "teams.csv"

MONTH_MAP = {
    'janvier': '01', 'février': '02', 'fevrier': '02', 'mars': '03',
    'avril': '04', 'mai': '05', 'juin': '06', 'juillet': '07',
    'août': '08', 'aout': '08', 'septembre': '09', 'octobre': '10',
    'novembre': '11', 'décembre': '12', 'decembre': '12'
}


def load_teams_config(csv_path=CONFIG_CSV):
    """Loads key, URL, and team identifier from a 3-column CSV file."""
    if not os.path.exists(csv_path):
        default_data = [
            ["senior-1", "https://scorenco.com/football/clubs/fc-franchevillois-2th2/1-2w0f", "SENIOR 1"],
            ["senior-2", "https://scorenco.com/football/clubs/fc-franchevillois-2th2/2-2w59", "SENIOR 2"],
            ["u20-1", "https://scorenco.com/football/clubs/fc-franchevillois-2th2/1-u20-amaw", "U20 1"],
            ["u20-2", "https://scorenco.com/football/clubs/fc-franchevillois-2th2/u20-2-cg87", "U20 2"]
        ]
        df_default = pd.DataFrame(default_data)
        df_default.to_csv(csv_path, index=False, header=False, encoding="utf-8")
        print(f"Fichier de configuration '{csv_path}' créé avec les valeurs par défaut.")

    try:
        df_teams = pd.read_csv(csv_path, header=None, names=["key", "url", "team_identifier"])
    except Exception as e:
        print(f"Erreur lors de la lecture du fichier {csv_path}: {e}")
        sys.exit(1)

    teams_dict = {}
    for _, row in df_teams.iterrows():
        key = str(row["key"]).strip().lower()
        url = str(row["url"]).strip()
        team_identifier = str(row["team_identifier"]).strip()
        teams_dict[key] = {
            "url": url,
            "team_identifier": team_identifier
        }

    return teams_dict


def parse_numeric_date(date_str):
    """Converts a French date string (e.g. 'dimanche 31 mai') to numeric format '31/05'."""
    if not isinstance(date_str, str) or date_str == "N/A":
        return date_str

    parts = date_str.lower().split()
    day = ""
    month = ""
    for part in parts:
        if part.isdigit():
            day = part.zfill(2)
        elif part in MONTH_MAP:
            month = MONTH_MAP[part]

    if day and month:
        return f"{day}/{month}"
    return date_str


def format_opponent_name(name):
    """Shortens opponent names to prevent overly long labels on the chart."""
    if not isinstance(name, str):
        return name
    
    replacements = [
        ("Football Club ", ""),
        ("Éveil Sportif ", ""),
        (" AS ", " "),
        (" Football", ""),
    ]
    short_name = name
    for old, new in replacements:
        short_name = short_name.replace(old, new)
        
    return short_name.strip()


def get_global_stats(df):
    """Calculates global statistics metrics."""
    goals_for_col = "Goals For" if "Goals For" in df.columns else "Buts Marqués"
    goals_against_col = "Goals Against" if "Goals Against" in df.columns else "Buts Subis"
    result_col = "Result" if "Result" in df.columns else "Résultat"

    total_matches = len(df)
    total_goals_for = df[goals_for_col].sum()
    total_goals_against = df[goals_against_col].sum()
    goal_diff = total_goals_for - total_goals_against

    wins = (df[result_col].isin(["Win", "Victoire"])).sum()
    draws = (df[result_col].isin(["Draw", "Match Nul"])).sum()
    losses = (df[result_col].isin(["Loss", "Défaite"])).sum()

    return {
        "total_matches": total_matches,
        "goals_for": total_goals_for,
        "goals_against": total_goals_against,
        "goal_diff": goal_diff,
        "wins": wins,
        "draws": draws,
        "losses": losses
    }


def is_our_team(team_str, team_identifier):
    """Checks if team_str matches our team using team_identifier or FC Franchevillois."""
    t_upper = team_str.upper()
    identifier_upper = team_identifier.upper()
    return identifier_upper in t_upper or "FC FRANCHEVILLOIS" in t_upper or "FRANCHEVILLOIS" in t_upper


def get_data(team_key, url, team_identifier, csv_file):
    """Scrapes match data using the precise team_identifier to differentiate our team from opponents."""
    print(f"Scraping data for '{team_key}' ({team_identifier}) from {url}...")
    rows = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(url, wait_until="networkidle")
        html = page.content()
        browser.close()

    soup = BeautifulSoup(html, "html.parser")
    match_blocks = soup.select("ul li ul")

    for block in match_blocks:
        date_tag = block.select_one(".css-g1z9ur")
        date_str = date_tag.text.strip() if date_tag else "N/A"

        match_card = block.select_one(".css-1ncikbz")
        if not match_card:
            continue

        teams = [t.text.strip() for t in match_card.select(".team-name")]
        scores = [s.text.strip() for s in match_card.select(".scores text")]

        if len(teams) >= 2 and len(scores) >= 2:
            home_team_raw, away_team_raw = teams[0], teams[1]
            home_score, away_score = int(scores[0]), int(scores[1])

            # Check if home team is our team based on team_identifier from 3rd column
            is_home_our_team = is_our_team(home_team_raw, team_identifier)
            is_away_our_team = is_our_team(away_team_raw, team_identifier)

            if is_home_our_team and not is_away_our_team:
                my_team = home_team_raw
                opponent = away_team_raw
                goals_for = home_score
                goals_against = away_score
                location = "Home"
            elif is_away_our_team and not is_home_our_team:
                my_team = away_team_raw
                opponent = home_team_raw
                goals_for = away_score
                goals_against = home_score
                location = "Away"
            else:
                # Fallback if both or neither match strictly
                if team_identifier.upper() in home_team_raw.upper():
                    my_team, opponent = home_team_raw, away_team_raw
                    goals_for, goals_against = home_score, away_score
                    location = "Home"
                else:
                    my_team, opponent = away_team_raw, home_team_raw
                    goals_for, goals_against = away_score, home_score
                    location = "Away"

            diff = goals_for - goals_against
            result = "Win" if diff > 0 else ("Loss" if diff < 0 else "Draw")

            rows.append({
                "Date": date_str,
                "Team": my_team,
                "Location": location,
                "Goals For": goals_for,
                "Goals Against": goals_against,
                "Difference": f"{diff:+d}",
                "Opponent": opponent,
                "Result": result
            })

    df = pd.DataFrame(rows)
    df.to_csv(csv_file, index=False, encoding="utf-8-sig")
    print(f"Fichier CSV généré avec succès : {csv_file}")
    return df


def show_data(team_key, url, team_identifier, csv_file):
    """Reads CSV, prints stats, and generates plot."""
    try:
        df = pd.read_csv(csv_file)
    except FileNotFoundError:
        print(f"Fichier {csv_file} non trouvé. Lancement du scraping...")
        df = get_data(team_key, url, team_identifier, csv_file)

    if df.empty:
        print(f"Aucune donnée trouvée pour l'équipe '{team_key}'.")
        return

    stats = get_global_stats(df)

    print("\n========================================")
    print(f"    STATISTIQUES : {team_identifier.upper()}")
    print("========================================")
    print(f"Total Matches Joués  : {stats['total_matches']}")
    print(f"Buts Marqués        : {stats['goals_for']}")
    print(f"Buts Subis          : {stats['goals_against']}")
    print(f"Différence de buts  : {stats['goal_diff']:+d}")
    print(f"Victoires           : {stats['wins']}")
    print(f"Matchs Nuls         : {stats['draws']}")
    print(f"Défaites            : {stats['losses']}")
    print("========================================\n")

    print(df.to_string(index=False))

    df_plot = df.iloc[::-1].reset_index(drop=True)
    df_plot["Numeric Date"] = df_plot["Date"].apply(parse_numeric_date)
    df_plot["Short Opponent"] = df_plot["Opponent"].apply(format_opponent_name)
    df_plot["Match Label"] = df_plot["Numeric Date"] + "\n" + df_plot["Short Opponent"]

    goals_for_col = "Goals For" if "Goals For" in df_plot.columns else "Buts Marqués"
    goals_against_col = "Goals Against" if "Goals Against" in df_plot.columns else "Buts Subis"
    result_col = "Result" if "Result" in df_plot.columns else "Résultat"

    sns.set_theme(style="whitegrid")

    fig, ax = plt.subplots(figsize=(10, 5.5))

    stats_banner = (
        f"[{team_identifier.upper()}] Matches: {stats['total_matches']} | Marqués: {stats['goals_for']} | "
        f"Subis: {stats['goals_against']} | Diff: {stats['goal_diff']:+d} | "
        f"V: {stats['wins']} | N: {stats['draws']} | D: {stats['losses']}"
    )
    fig.suptitle(
        stats_banner, fontsize=10, fontweight='bold', color='#2c3e50',
        bbox=dict(boxstyle="round,pad=0.5", facecolor="#ecf0f1", edgecolor="#bdc3c7", lw=1.2)
    )

    ax.plot(df_plot["Match Label"], df_plot[goals_for_col], marker='o', color='#2ecc71', linewidth=2.5, label="Goals Scored")
    ax.plot(df_plot["Match Label"], df_plot[goals_against_col], marker='s', color='#e74c3c', linewidth=2.5, label="Goals Conceded")

    color_map = {
        "Win": ("#d4edda", "#155724"),
        "Victoire": ("#d4edda", "#155724"),
        "Draw": ("#fff3cd", "#856404"),
        "Match Nul": ("#fff3cd", "#856404"),
        "Loss": ("#f8d7da", "#721c24"),
        "Défaite": ("#f8d7da", "#721c24")
    }

    max_goals = max(df_plot[goals_for_col].max(), df_plot[goals_against_col].max())
    for i, row in df_plot.iterrows():
        res = row[result_col]
        bg_col, txt_col = color_map.get(res, ("#ffffff", "#000000"))
        
        ax.axvspan(i - 0.4, i + 0.4, color=bg_col, alpha=0.5, zorder=0)
        
        peak = max(row[goals_for_col], row[goals_against_col])
        ax.text(i, peak + 0.3, str(res).upper(), ha='center', va='bottom', fontsize=8.5, fontweight='bold', color=txt_col)

    ax.set_ylim(0, max_goals + 1.2)
    ax.set_title(f"Buts Marqués & Subis par Match - {team_identifier}", fontsize=11, fontweight='bold', pad=10)
    ax.set_ylabel("Buts")
    ax.set_xlabel("Date & Adversaire", fontsize=10, labelpad=10)
    ax.legend(loc="upper left")

    ax.tick_params(axis='x', rotation=25, labelsize=9)
    plt.setp(ax.get_xticklabels(), ha="right", rotation_mode="anchor")

    plt.tight_layout()
    plt.show()


def main():
    teams_dict = load_teams_config(CONFIG_CSV)
    args = sys.argv[1:]

    # Selecting the team key
    if len(args) == 0:
        team_key = list(teams_dict.keys())[0]
        command = "all"
    else:
        requested_key = args[0].lower().strip()
        if requested_key in teams_dict:
            team_key = requested_key
            command = args[1].lower() if len(args) > 1 else "all"
        elif requested_key in ["get", "show"]:
            team_key = list(teams_dict.keys())[0]
            command = requested_key
        else:
            print(f"Erreur : L'équipe '{args[0]}' n'est pas présente dans {CONFIG_CSV}.")
            print(f"Clés disponibles dans {CONFIG_CSV} : {', '.join(teams_dict.keys())}")
            sys.exit(1)

    team_info = teams_dict[team_key]
    url = team_info["url"]
    team_identifier = team_info["team_identifier"]
    csv_file = f"resultats_{team_key.replace('-', '_')}.csv"

    if command == "all":
        get_data(team_key, url, team_identifier, csv_file)
        show_data(team_key, url, team_identifier, csv_file)
    elif command == "get":
        get_data(team_key, url, team_identifier, csv_file)
    elif command == "show":
        show_data(team_key, url, team_identifier, csv_file)
    else:
        print(f"Commande inconnue '{command}'. Utilisez 'get', 'show' ou laissez vide.")


if __name__ == "__main__":
    main()