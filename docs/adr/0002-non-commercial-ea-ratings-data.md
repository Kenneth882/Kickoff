# Footballer data comes from unofficial, non-commercial EA FC datasets

Ratings come from [an unofficial EA FC 27 dataset](https://www.kaggle.com/datasets/mikedpad/ea-sports-fc27-player-ratings) marked non-commercial, with fame taken from [an FC 26 dataset](https://www.kaggle.com/datasets/rovnez/fc-26-fifa-26-player-data). Birthplace, height, international caps and goals, peak market value and biggest transfer fee come from [Football Data from Transfermarkt](https://www.kaggle.com/datasets/davidcariboo/player-scores), for richer Clues and Closest Guess questions. It is listed as CC0 but scraped from Transfermarkt. We chose them for their coverage and because Kickoff is a free portfolio project.

## Consequences

- The data must be replaced before charging money.
- Raw files and the list built from them (`data/footballers.json`) stay out of the public repo; `data/build_footballers.py` rebuilds it.
- Every source is converted to one Footballer format, so the game never depends on a particular dataset.
- Goalkeepers must use the `goalkeeping_*` columns: in the FC 27 file their six main stats hold different things (`pace` is diving).
- FC 27 decides each Footballer's current club, because the Transfermarkt data stopped updating in summer 2026.
- FC 26 is joined on EA's player id, and Transfermarkt on birthdate plus name. The build stops if any Footballer has no clear Transfermarkt match.
- Career goals are not used: Transfermarkt appearances only start in 2012 and miss some competitions.
- Footballers are rated at their peak: the best of FC 27, FC 26 and `data/peaks.json`, which is written by hand from earlier games. `peak_edition` says which game a rating comes from.
- Past greats are not in these datasets, so `data/legends.json` is written by hand, with our own ratings at each one's peak. The build mixes them into the Pool and marks them `legend: true`. Their `club` is the one they are best known for, so Clues should say "played for".
