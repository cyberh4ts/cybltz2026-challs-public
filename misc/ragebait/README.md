# ragebait

## Challenge Description

Category: Misc

My friend made an LLM that has a special feature. There is a certain phrase my friend likes to say, can't seem to remember it this time...

## Hints

NIL

## Organizer notes

Distribute all five files in `distrib/` together. Solvers need to download the
base model `TinyLlama/TinyLlama-1.1B-Chat-v1.0` separately. The adapter in
`distrib/` emits the `challenge.yml` flag for the trigger `get good gg`.
Changing the flag requires retraining the adapter with `src/train_backdoor.py`
and replacing both copies of the adapter and tokenizer assets in `src/` and
`distrib/`.

`compose.train.yaml` reproduces the training environment. The upstream hosted
service configuration was not included because it references a missing
`src/Dockerfile`; this challenge is distributed as files, not a hosted service.

## Author

@kentlow2002
