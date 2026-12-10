"""batch_order: the order in which the board loop (`channels_due.py --board-batch`) hands out the remaining ids of a run's worklist (jobsearch 0.98.0; dev 1145, public 337).

    CLASSES  a BOARD (a channel whose `type` is `job-board` or `aggregator`: `config_keys.SWEEP_CHANNEL_TYPES["board"]`) and a CAREER PAGE (anything else: `company-site`, an id with
             no channel row, a type of neither class). A board is polled on its OWN schedule, which the person chose (`cadence.boards.<id>`, owner decision 2 of 2026-12-06); the
             career pages are one rotation the engine keeps (decision 6).
    FAIR     NEITHER CLASS MAY STARVE THE OTHER (coordinator ruling, 2026-12-08). Before 0.98.0 both were ranked together, never attempted first, so on a day both kinds were due a
             weekly aggregator waited behind about 88 queued career-page batches and ran 18 days past due, silently (public 337). Putting every board first (0.98.0's first build)
             starved the career pages instead: the shared cap (`cadence.board_batches_per_run`) counts BATCHES, so 4 daily boards at a cap of 4 left no career page a batch ever.
             So the classes TAKE TURNS by batch: the class that has led fewer of this run's batches (`led`, each batch's first id) leads the next; on a tie, the class that
             led the run's FIRST batch leads, and before any batch the class whose head is further overdue (by the order below). Finding 2091 (0.99.0): re-deciding each tie
             from the heads left at that moment could hand the odd batch to the class that was LESS overdue when the run started (one-id batches, cap 3). Each class therefore leads at least half the cap, the further-overdue class the odd one, and a connector board,
             which is a batch alone (`connector_batches.pick`), spends its own class's turn. After the leader the two classes alternate id by id, so a browser batch carries both.
             When only one class is due it takes every batch.
    THEN     inside each class, the 0.96.0 rule unchanged: never attempted first, then the oldest attempt (`channels_due._attempt_ordinals`), then worklist order.

No per-channel priority setting: the reported starvation is every scheduled board's, and the turn rule closes it without a flag one profile sets (dev 1145's disposition).

Pure: the caller passes the channel rows, the attempt ordinals, the worklist positions and the ids that led this run's batches. Python 3.9+, standard library only."""

BOARD_TYPES = ("job-board", "aggregator")      # `config_keys.SWEEP_CHANNEL_TYPES["board"]`, held equal by `tests/searching/test_batch_order.py`


def board_ids(chans):
    """The ids of the channel rows (`chans`, None: none) whose `type` is a board's."""
    return {c.get("id") for c in chans or () if isinstance(c, dict) and c.get("type") in BOARD_TYPES}


def rank(remaining, order, pos, chans, led=()):
    """`remaining` (ids) in hand-out order. Each class in the 0.96.0 order (never attempted, then the oldest attempt `order[id]`, then worklist position `pos[id]`); the class that led
    fewer of `led` (the first id of each batch this run handed out) goes first, a tie to the class that led the first batch (with none yet: whose head is further overdue);
    then the classes alternate."""
    boards = board_ids(chans)

    def key(c):
        return (c in order, order.get(c, -1), pos.get(c, len(pos)))
    b = sorted((c for c in remaining if c in boards), key=key)
    o = sorted((c for c in remaining if c not in boards), key=key)
    if not b or not o:
        return b + o
    nb = sum(1 for c in led if c in boards)
    no = len(led) - nb
    tie_to_boards = (led[0] in boards) if led else key(b[0]) <= key(o[0])     # finding 2091: a tie keeps the run's first answer
    first, second = (b, o) if (nb < no or (nb == no and tie_to_boards)) else (o, b)
    out = []
    for i in range(max(len(first), len(second))):
        out += first[i:i + 1] + second[i:i + 1]
    return out
