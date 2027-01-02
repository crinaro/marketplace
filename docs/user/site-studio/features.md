# What site-studio can do, in detail

[Back to site-studio](../../../plugins/site-studio/README.md)

## Every command

| you want to | type |
|---|---|
| start a site | `/site-studio:setup` |
| move a site you already have | `/site-studio:adopt` |
| add a project, or a folder of them | `/site-studio:add-work` |
| see it before anyone else | `/site-studio:preview` |
| get ideas for the next step | `/site-studio:ideas` |
| change how it looks | `/site-studio:look` |
| update your resume | `/site-studio:resume` |
| fill your resume from a profile file you downloaded | `/site-studio:import-profile` |
| save a page that mentions your work | `/site-studio:capture` |
| check it before it goes out | `/site-studio:review` |
| make it public | `/site-studio:publish` |

You can also just ask. "What can I do", "what next" and "what does this error mean" work at any time, even before you have a site.

![The home page of an invented poster designer's portfolio, on a computer and on a phone](../images/site-studio-home.png)

*An invented designer's site, made from six pictures, a resume and one stylesheet.*

![A project page and the resume page of the same invented site](../images/site-studio-pages.png)

## Day to day

- **Add work** (`/site-studio:add-work`): takes the files for one piece, prepares the images
  (location data stripped), asks you for the story, previews it and saves it. It can also move a
  piece to another portfolio **without breaking its old addresses** (each old page redirects; each
  old image or PDF is recorded as released, and you approve that when you publish). From 0.9.0 it offers to
  turn on an unlisted Vimeo link (saying what that publishes) and to say which piece a reference is for.
- **Resume** (`/site-studio:resume`): one Markdown source makes the resume page and its PDF. A
  resume can show each role as a card, and an adopted site's PDF keeps the file name it was published
  under, so links to it keep working.
- **Capture** (`/site-studio:capture`): saves one public web page you name as a reference with a
  preview card. It asks what you did on it and shows your answer as a role line on the card. From 0.9.0 it also
  suggests which of your pieces the page is for, what it is and where it was seen, from the address, and stores only the
  words you say yes to. It never signs in and never crawls.
- **Import profile** (`/site-studio:import-profile`): brings a public profile into your resume from
  a file you downloaded yourself, one proposed change at a time.
- **Look** (`/site-studio:look`): a site's look is the markup its pages are printed through. Pick one
  site-studio ships, check the one your site carries, or have site-studio work one out from your own
  pages, so a site keeps the structure and class names its stylesheet already knows. It changes the
  tags around your words, not your words. From 0.7.0 you can keep a look file of your own on top (see
  "Your own look", below), and offer an addition back to site-studio.
- **Ideas** (`/site-studio:ideas`): three advisors (brand, portfolio, presence) put two or three
  options in front of you. Nothing is published.
- **Preview** (`/site-studio:preview`): shows the site as it will look, drafts included.
- **Wording** (0.18.0): when Claude writes or rewords page text, it now looks it over for dashes used as pauses, semicolons,
  exclamation points and worn-out words, and for resume bullets with no number, and fixes its own text. It does not go through
  the text you already had. In a review you may see a short list of wording suggestions: all optional, none stops a publish, and
  your `BRAND.md` wins. The lists are for English.
- **Hand-made sites that share a domain and parts** (0.19.0, for `hub` and `custom`; each is a setting you add):
  - `otherSites` lists paths of your domain that other sites serve, so links to them pass. On a site at the root of its address, links that start
    with `/` work.
  - `site/parts/` holds a layout and small parts you write once; `text` holds your own words; `menus` describes each menu once, and the build prints it.
  - `site/prebuilt/` holds the committed output of another generator, published exactly as it is. site-studio never runs the generator; it stops a
    publish when the output is not the one you recorded with `build.py prebuilt-record`.
  - Every build, dry run and confirm lists what these settings declare and what no check reads. No check can be switched off. Not checked: whether another
    site answers, and a menu hidden by a stylesheet.
  - UNVERIFIED: the output of a real generator, and how GitHub serves a site that shares its domain.
- **A whole site written by hand** (0.20.0, for `hub` and `custom`; each is a setting you add, at schema 14):
  - **Sections inside a part.** A part such as a card can take several formatted sections, each with its own links and lists.
  - **Values that may be missing.** A part can hold an image or a line that prints only when the page gives it.
  - **Values in styles and in your own elements.** site-studio checks each one, so it can't add a style or a script you didn't write.
  - **Lists.** One file in `site/lists/` holds the entries, and each page prints them through a part. One list can print as several
    blocks, and the order is yours.
  - **A page nothing links to**, such as a file you share by address. List it with the reason, and the check for stray files lets it through.
- **Your own checks before a publish** (0.20.0, every site): `checks` in `site/site.json` names commands of yours. The dry run prints each
  one and runs none. After your yes, each runs in a fresh copy of what you committed. One that fails, or takes too long, publishes nothing,
  and none can be skipped. They are your own code and run with your login, so site-studio does not contain what they do. Tested on a Mac.
  On Windows they are written to work and have been tested only in part.
- **Private details in places nobody sees** (0.19.0, every site): the checks also read scripts, data files, comments, hidden attributes and other text files
  for phone numbers, street addresses and folder names from a computer, and other text files for private terms and unlisted email addresses too. A site you already have can be stopped by one of these.
- **Review** (`/site-studio:review`): checks the built site before publishing and gives one ordered
  list of what to fix, including anything too personal.

A **draft** is a piece with `draft: true` in its front matter. Preview shows it; a published build
never contains it.

### More ways to show your work

These are opt-in; a site that does not ask for one is built exactly as before. Each needs the site
raised to the newest settings version (schema 4), which site-studio shows you before it writes, and
which older copies of the plugin on other computers will refuse until they are updated.

- **Index views.** A portfolio's index can be a **roles** view (one card per employer, your current
  role first), a **map** (a dotted world map with one pin per piece, drawn from a file in the plugin,
  with nothing loaded from the web) or a **showcase** of tiles. They are made from your content, so
  adding a piece updates them.
- **Cards.** A card can show a number (`02 / 2025`, `2 / 2025` or just `2`), show its values without
  labels, and a piece page can link back to its portfolio.
- **Home page.** An eyebrow line, a role line, a showcase of tiles, sample reference cards and a row
  of links.
- **Resume.** A tagline and links in its header, role cards, and headings printed at the level you
  wrote them.
- **Blocks.** A grid of several quotes, and a gallery image that plays a video when clicked (with no
  JavaScript it is a link; nothing loads from the video's host until you click). A gallery video is
  titled by its caption, then its alt text. `"blocks": {"videoEmbed": "live"}` keeps a video's own
  address, as an old site's live players use it; the default is the click-to-load form.
- **References.** A card image of your choice, and a role line.
- **References, 0.9.0.** A reference can say which piece it is for (`project`), what it is (`type`) and where its
  audience saw it (`channel`), as separate facts: a card prints the last two only where your own look has a place for
  them, and a hosted video need never print its host. Your site can list the words a reference may use, or words to
  store and never print. The plugin ships a JSON Schema for `reference.json`, and the content model shows the
  `.vscode/settings.json` lines that make VS Code check each reference as you type (at the release you installed).
  A piece's `project` follows it when you move the piece. Each is opt-in, under settings version 9.
- **Home and index options.** The home page's `<title>` form, whether its intro holds the whole body
  or its first block, the order of its parts, and a one-piece portfolio's index as a listing.

Version 0.5.0 adds more, each again opt-in, under settings version 5 (shown to you before it is
written; an older copy of the plugin says "update site-studio" rather than build such a site):

- **A steps view.** A portfolio's index can be an ordered run of numbered steps (`view: steps`), one
  per piece in the portfolio's own order: a picture, the step's number, its title and its role line.
- **Cards and piece pages.** Per portfolio: a card can show a piece's `photo` instead of its cover,
  give its picture the piece's own alt text, and carry a short kicker line from one of your piece
  keys (on cards, roles cards, steps and showcase tiles); a piece page can print one outbound link
  and its teaser as a paragraph under the title.
- **Pictures.** A cover, photo or tile picture can carry its own alt text and crop position, and a
  reference's card picture its own alt and position.
- **Looks.** A look can place these new values, print a piece's full title where another place
  prints the short one, choose how a step's roles are joined, give a step's or a home tile's picture
  its own markup, and hold a decoration: a small drawing (an inline SVG of shapes and gradients only,
  no text, no links, nothing loaded), such as a ribbon behind the steps. If your look has no place
  for a value you turned on, the build refuses and names the part, rather than drop it in silence.

### Detail pages, the resume link and bringing work in (0.12.0)

Version 0.12.0 adds more, each again opt-in, under settings version 12 (shown to you before it is written; an older copy of the
plugin says "update site-studio" rather than build such a site). A site that uses none of it is built exactly as before.

- **Detail pages.** A folder inside a piece that holds its own `index.md` becomes a page of that piece, with a link back, previous and next
  links, and its own pictures. A portfolio can show its pieces as a `hero` or `single` view, and a detail page can lay its pictures out as a
  `timeline`. A switch (`portfolioAttribute`) puts the portfolio's name on each generated part so one stylesheet can tune two portfolios.
- **The resume link.** A piece can name a resume entry (`resume: <id>`, with `{#id}` on the heading, or the heading's own slug). The resume
  page lists the pieces under the entry, the PDF carries their titles, and the piece names its entry.
- **Bringing work in.** Many pieces from a folder at once, a pasted list of links (each captured logged out), a post you can only see signed in
  from a screenshot or the platform's export file you supply (never a password), and a video file you commit (50 MiB or less).
- **A hand-made site.** Adopt takes a GitHub Pages repo with no builder, measured against what a visitor is served, and lets you use the
  plugin's build, looks and checks first, with publishing handed over last. UNVERIFIED until it has run on a real site.
- **Your own instructions for an agent.** A file at `.site-studio/agents/<name>.md` extends that plugin agent. It is your standing
  instructions, never authority: nothing in it can start a publish or lift a refusal.
- **A release stands for one withdrawal.** If you released a published address and later serve it again, the publish dry run asks before a
  later withdrawal, and `deploy.py drop --undo` ends the old release.

### Your own look (0.7.0)

Version 0.7.0 makes your own markup the normal way to shape a site, again opt-in, under settings version 7 (an older
copy of the plugin says "update site-studio" rather than build such a site):

- **A look file of your own, laid over the other.** `site/looks/local.json` holds only what you write, and
  `"lookLocal": "site/looks/local.json"` in `site/site.json` switches it on. Each block, card or view it holds
  replaces the same one in the site's other look, whole; everything else stays as it was. Every place both files
  hold the same thing is listed, so nothing is hidden. On an adopted site you can also edit the look adopt worked
  out (`site/looks/derived.json`): adopt and `/site-studio:look derive` keep your edit, and to hand a part back you
  delete it. Neither file is published.
- **Key maps.** A look can say which of your front-matter keys a place reads: a video's title from a key of yours,
  a meta row left out when it repeats the title, a roles index grouped by another key, which of a piece's roles is
  the current one, which tile is set apart.
- **Your own named blocks and views.** A block or index view can carry a name of your own and markup of your own,
  over the data of one of site-studio's blocks or views, so an old site's own `:::name` block or `view:` builds
  without your old builder. A block with data rules of its own is not something site-studio builds: that page stays
  yours, as written.
- **Cards numbered by position** (`01 / 2022`, `02 / ...`) across the groups of a page, and a reference card that
  names the piece using it.
- **Two sample looks**, `sample-index` (a portfolio led by its index of work) and `sample-resume` (a site led by the
  resume and its roles), listed by `/site-studio:look`. A link hub gets none: nothing on it is generated, so a look
  has nothing to change there. Using one is your choice; no site changes because they ship.
- **Measured.** On an adopted site whose old builder is still in the repository, each entry of your own is compared
  with your old pages, on its own line, when you commit it and run the comparison again.
- **Offer an addition back.** `/site-studio:look` can check what your own look adds against what site-studio ships
  and draft a suggestion from its structure alone: every class name, address and word of your site is taken out,
  and the draft says whether it carries the comparison with your old pages or only the proof that it builds. You
  read the exact text first. To send it, type `/site-studio:adopt` and say yes: it is filed as one public issue on
  the plugin's tracker, titled `site-studio look: ...`, and nothing is sent without your yes.

The full list of keys, tokens, blocks and settings is in `reference/content-model.md` in the
installed plugin, next to `scripts/`.
