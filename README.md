# Description

Scrap the score'n'co site to get your favorite team data of wins, looses and their goals.


It creates a csv of the matchs with the data and then create an image that you could save or not


# Instruction

> uv sync
install libraries


> uv run python3 scraper.py senior-2 get
get data from senior 2


> uv run python3 scraper.py senior-2 show
display data from senior 2


> uv run python3 scraper.py senior-2
get and show data at the same time


# teams.csv

```csv
senior-1,https://scorenco.com/football/clubs/fc-franchevillois-2th2/1-2w0f, SENIOR 1
senior-2,https://scorenco.com/football/clubs/fc-franchevillois-2th2/2-2w59, SENIOR 2
u20-1,https://scorenco.com/football/clubs/fc-franchevillois-2th2/1-u20-amaw, U20 1
u20-2,https://scorenco.com/football/clubs/fc-franchevillois-2th2/u20-2-cg87, U20 2
```

 - first column is the name for the command:
uv run python3 scraper.py senior-2 <-----

 - second column is the link of the team on score'n'co

 - third column is the name of the team in the result columns, here "SENIOR 1"
![](match_results.png)

