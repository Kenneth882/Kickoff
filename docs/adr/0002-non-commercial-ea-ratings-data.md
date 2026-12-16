# Footballer data comes from unofficial, non-commercial EA FC datasets

Ratings come from [an unofficial EA FC 27 dataset](https://www.kaggle.com/datasets/mikedpad/ea-sports-fc27-player-ratings) marked non-commercial, with fame taken from [an FC 26 dataset](https://www.kaggle.com/datasets/rovnez/fc-26-fifa-26-player-data). We chose them for their coverage and because Kickoff is a free portfolio project.

## Consequences

- The data must be replaced before charging money.
- Raw files stay out of the public repo; a script builds the trimmed list.
- Every source is converted to one Footballer format, so the game never depends on a particular dataset.
- Goalkeepers must use the `goalkeeping_*` columns: in the FC 27 file their six main stats hold different things (`pace` is diving).
