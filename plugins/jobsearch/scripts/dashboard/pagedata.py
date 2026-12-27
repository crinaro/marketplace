"""PageData: the contract between the loader (`generate_dashboard.build_page`) and the renderers (dashboard-redesign A; the page is
two sections since jobsearch 0.97.0, dev 1139)."""


class PageData(object):
    """The page-wide values of one render: every flat-script constant, derivation and clock read a renderer used to fetch at
    render time, filled once by the loader (`generate_dashboard.build_page`). Fields not given are None; an unknown field is
    refused (a misspelt field must not read as empty).

    now                 the render's ONE clock (a naive local datetime)
    currency            profile.currency_symbol()
    terminal_statuses   validate_data.TERMINAL_OPP_STATUSES
    needs_human         precondition.NEEDS_HUMAN
    queued_by_contact   {contact id: the pending deferred item that clears its queued draft}
    pick_rows           {page key: (action record id, action_block.record_line(id, name))} for every row a tick box can
                        name: a staged draft, a cover letter, a live role (`dashboard.levels.row_pick`)
    pick_heads          {action: action_block.head(action)}, for each group button's `data-head`
    title, run_id       the page's heading and the generating run, for the page frame
    handoff             {"pages": {person id: recorded LinkedIn address}, "outbox": {draft_ref: outbox row}}: what a staged
                        message's row hands off (`drafts.handoff_data`); None renders no hand-off
    wording             {entry key: [finding]} for each pending draft whose wording has a FAIL (`drafts.wording_fails`)
    """
    FIELDS = ("now", "currency", "terminal_statuses", "handoff", "needs_human", "queued_by_contact", "title", "run_id",
              "pick_rows", "pick_heads", "wording")

    def __init__(self, **values):
        unknown = sorted(set(values) - set(self.FIELDS))
        if unknown:
            raise TypeError("PageData has no field %s" % ", ".join(unknown))
        for name in self.FIELDS:
            setattr(self, name, values.get(name))
