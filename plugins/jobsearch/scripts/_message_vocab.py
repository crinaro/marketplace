"""The vocabularies of a `messages` row's optional parts (0.96.0): kind, read depth, attachment states and keys.

Core file (standard library only), so `mailparts/` reads them without importing the validator (G6: `mailparts/` joined the
largest import cycle through `validation.vocab`). `validation/vocab.py` imports every name below, so `vocab.MESSAGE_KINDS` is
the same object. Declared once here; `docs/data_model.json` declares the same fields and `tests/journaling/test_pins.py` holds the two equal."""

# jobsearch 0.96.0 (design-jobsearch-0.96.0.md 2B, 3) -- the optional parts of a `messages` row, each absent on every older row (absent
# means an ordinary message / read depth unknown / no attachment recorded) and checked by `validation/message_parts.py`. `kind: invite` is
# a calendar invite the run recorded (inbound rows only; never reply-owed). `read_depth` is how much of the message the run read.
# `attachments[]` entries carry `ATTACHMENT_KEYS`; `path` is set exactly when `state` is `saved`. `docs/data_model.json` declares the same
# fields and `arrays.attachments.fields`, and `tests/journaling/test_pins.py` holds the two equal (the pin guards exactly these shapes).
MESSAGE_KINDS = ("invite",)
READ_DEPTHS = ("preview", "thread")
ATTACHMENT_STATES = ("saved", "not-fetched", "not-fetchable")
ATTACHMENT_KEYS = ("filename", "content_type", "size", "sha256", "path", "state")
