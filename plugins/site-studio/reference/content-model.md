# The site-studio content model (reference)

<!-- GENERATED from the tables in scripts/content.py, scripts/siteconfig.py and scripts/build.py. Do not edit by hand: the plugin's maintainers regenerate it, and their tests fail when it and the code disagree. -->

What your site's files may hold, and what the build reads. This page is written from the build's own tables, so it names exactly the keys, tokens, blocks and settings this version knows. Where this page and the build disagree, the build is right, and that is a bug in the plugin to report. A site is schema 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13 or 14 (this version reads up to 14); the plugin writes the lowest schema that holds your site, and nothing here changes a site that does not use it.

## Where things live

| what | where | notes |
| --- | --- | --- |
| site settings | `site/site.json` | written only by the plugin; keys below |
| a piece of work | `content/<portfolio>/<piece>/index.md` | front matter and a Markdown body. A piece is ONE page |
| a piece's files | `content/<portfolio>/<piece>/media/` | published as they are; nothing else in a piece folder is published |
| a portfolio | `content/<portfolio>/page.md` | one folder, one portfolio; the folder `work` needs no `page.md`. A folder or piece name starting with `_` is kept as source and never built |
| reserved names | `media`, `resume`, `references`, `about`, `home` | never a portfolio's folder name |
| home and about | `content/home.md`, `content/about.md` | at schema 3 also `content/home/index.md` and `content/about/index.md`, each with its own `media/` |
| shared media | `content/media/` | published as they are |
| the resume | `content/resume/resume.md` | its PDF is `content/resume/resume.pdf` unless `site.json` says otherwise |
| a reference | `content/references/<name>/` | `reference.json`, `text.md` (never published) and a `card` image (`jpg`, `jpeg`, `png`, `webp`); only the card of a reference a page uses is published |
| your own pages | `site/src/` | copied as written, with tokens expanded |
| the layout | `site/templates/layout.html` | wraps every generated page |
| shared parts | `site/parts/<name>.html` | a hub or custom site's own layouts, footers and cards (schema 13), used by the pages that name them; never published |
| lists | `site/lists/<name>.html` | the items of a hub or custom site's own lists (schema 14), which `{{each:<name> part="card"}}` prints through a part; never published |
| another generator's pages | `site/prebuilt/` | the committed output of a generator (schema 13, with the key `prebuilt`), each file published at its own path in the folder, byte for byte; its record is `site/prebuilt.json` |

## site.json

Top-level keys, in the order the plugin writes them. A key marked schema 2 makes a schema-1 file refused, and a key marked schema 4 makes a file below schema 4 refused.

| key | schema | meaning |
| --- | --- | --- |
| `schema` | 1 | which reading of the tree this site uses (1 to 14); the plugin writes the lowest one that holds the site. |
| `engine` | 1 | the marker that says this file is site-studio's; written for you. |
| `name` | 1 | your name, as printed on the site. |
| `siteTitle` | 1 | the site's title, used in page titles. |
| `titleSeparator` | 6 | the text between a page's title and the site title in `<title>` (schema 6): one to three punctuation marks or symbols, with at most one space on each side, such as `" / "` or `" - "`; the default `" \| "` is never written. |
| `siteKind` | 2 | `portfolio` (the default, never written), `hub` or `custom`: what `site/src` and `content/` hold. Values: `portfolio`, `hub`, `custom`. |
| `publicRepo` | 1 | the public GitHub repository the site is published to, as `owner/name`. |
| `previewUrl` | 1 | the public address of the preview, an https URL; share tags and the sitemap need it. |
| `domain` | 1 | your own domain, once the site is on it. |
| `cutover` | 1 | true to use `domain` as the site's address instead of `previewUrl` (needs `domain`). |
| `otherSites` | 13 | paths of your domain that belong to other sites (schema 13): a list such as `["/catalog/", "/tools/map/"]`, each written from the root of the domain, starting and ending with `/`, with no `%`, `?`, `#`, `\`, space or pattern, not `/` alone, not `/site-studio/`, and none inside another. A link to a listed path is another site's: it is not followed, and nobody checks that it answers. The full `https://<domain>/<path>/` address works at every stage; `/<path>/` and a relative link work only once the site is at the root of its address (`cutover: true`, or your account's own `<owner>.github.io` site). Listing a path gives it away: this site can then publish nothing there. Capitals count. It needs `domain`, or a site already at a root; `[]` is never written. |
| `publicEmails` | 1 | the e-mail addresses the site is allowed to print. |
| `privateTerms` | 1 | words the site must never publish; the checks look for them. |
| `work` | 1 | the default portfolio's settings (see Portfolio settings). |
| `featuredFrom` | 2 | `home` (the featured list in `content/home.md`) or `flags` (each piece's own `featured: true`). Values: `home`, `flags`. |
| `featuredView` | 6 | how the featured selection prints (schema 6): `flat` (the default, never written) is one run of cards; `grouped` is each portfolio's index filtered to its featured pieces, in menu order, group by group. |
| `prebuilt` | 13 | for a hub or custom site whose pages another generator made (schema 13): `{"sources": ["generator/", "package.json"]}`; `sources` lists what that generator reads, or is `elsewhere` when it lives in another repository. The pages are the files of `site/prebuilt/` (see Pages another generator made), and `text`, `nav` and `carried` cannot stand beside it. |
| `text` | 13 | your site's own words, for a hub or custom site (schema 13): an object of names and one plain line each, such as `{"tagline": "Tools for small teams"}`; `{{text:tagline}}` prints it in a page or a part (see Parts, site text and menus). No token in it is read, and `{}` is never written. |
| `nav` | 4 | the menu's settings: `{"home": false}` takes the Home item out of `{{nav}}` (schema 4; the default, with Home, is never written); at schema 6 `{"home": "title"}` makes the first item's text the site title, and `extra` adds one to four `{"label", "url"}` items after the built-in ones, each url an absolute `https:` or `mailto:` address; at schema 8 `labels` renames the two built-in items, `{"about": "<label>", "resume": "<label>"}` (each a non-empty one-line label, either key optional): the menu on every page and a page with no `title` of its own print your word in place of `About` or `Resume`, and `resume.titleForm: page` leads the resume page's `<title>` with the same word. |
| `menus` | 13 | named menus, for a hub or custom site (schema 13; keys below): each says which pages it is on and what it links. A site has `nav` or `menus`, never both, and `{}` is never written. |
| `look` | 4 | the markup look the site's generated pages use: a file `site/looks/<name>.json` (schema 4); absent means the plugin's own markup. |
| `lookLocal` | 7 | your own look layered over `look`, construct by construct: exactly `site/looks/local.json` (schema 7). A construct it holds wins over the same construct in `look`; the build reads no other look file, and neither file is served. |
| `blocks` | 4 | the settings of the `:::` blocks and of `ref:` lines (keys below): `{"headingLevel": 3}` prints the headings inside a block at h3, `{"loneReferenceGrid": true}` prints a lone `ref:` line inside the reference grid, `{"videoEmbed": "live"}` keeps a video's own address (schema 4; absent is the default). |
| `references` | 9 | the words your references may use (schema 9; keys below): `types` and `channels` close the words a reference's `type` and `channel` may hold to your own list, and `unprinted` names words that are stored and never printed. Without this key any one line of text is accepted, and `{}` is never written. |
| `mediaPaths` | 6 | where a folder's media is published (schema 6): an object with any of `references`, `home` and `about`, each a pattern of two to four `/`-separated lower-case names, the last `{file}`, such as `refs/{name}/{file}` (`references` holds `{name}` once) or `media/{file}`. |
| `sizeCopies` | 6 | `any-format` (schema 6): a size copy may have another raster extension than its original (`.jpg`, `.jpeg`, `.png`, `.webp`, `.avif`). |
| `carried` | 6 | one to 24 output paths served as you wrote them (schema 6): each is the file `site/carried/<path>`, byte for byte, not token-expanded; `CNAME`, `.nojekyll`, `robots.txt`, `sitemap.xml`, anything under `site-studio/` and a name the publish check never publishes are refused. The publish check holds a carried page to privacy, links, the site's own origin, its path and size, not to site-studio's page form, and says so. The first build after the site's address changes refuses a carried page whose addresses still name the old path, until you correct them or remove the path from `carried`. Without this key `site/carried/` is not read. |
| `images` | 10 | how the publish check treats a picture written without its size (schema 10; keys below): `{"sizes": "as-written"}` leaves the pictures of every page as the old site had them, and the check does not ask for `width` and `height` (or `sizes` beside a `srcset`) on any page, a written value still having to be true; `{"sizes": "held"}` has the generated pages print each picture with its size and link one small stylesheet, `site-studio/held.css`, that keeps the layout. Without this key the check asks as before, and `{}` is never written. |
| `sitemap` | 10 | `indexable` (schema 10; the only value): the sitemap leaves out a page that is a redirect or asks not to be indexed (`noindex`), and the publish check lets a deliberate `noindex` page through; without it the sitemap lists them as before. |
| `publishMedia` | 11 | committed media files published on purpose (schema 11): a list of repo paths, each a file in a media folder (`content/<portfolio>/<piece>/media/`, `content/home/media/`, `content/about/media/`, `content/references/<name>/media/` or `content/media/`). A media file no page, stylesheet or carried page uses is not published, and each build says which; listing one here publishes it, and its size copies, though no page links it, and the publish check does not ask that it be linked. At schema 14 a hub or custom site may also list a picture, font, PDF or video of `site/src/`, such as `site/src/email/signature.png`; a page, a data file or an archive is refused. A path that is not a committed file is refused, and removing an entry later releases the address the same way `deploy.py drop` does. Without this key, and as `[]`, nothing is listed and it is never written. |
| `checks` | 14 | your own commands that must pass before a publish (schema 14): one to ten of `{"name": "The counts match", "run": ["python3", "-m", "unittest"]}`, with an optional `minutes` (1 to 5, default 2; all of them together stop at 5). `run` is a list of words and no shell reads it. The dry run shows each command and runs none. `deploy.py --confirm` runs them after your yes, in a fresh copy of the commit, with `SITE_STUDIO_BUILT` naming a copy of the built site. One that fails, or cannot run, stops the publish. They are your own code, run with your login. `deploy.py --checks` runs them alone. The plugin's own checks still run and cannot be switched off. |
| `portfolioAttribute` | 12 | `true` (schema 12; the only value): the root element of a piece's page and of a detail page carries `data-portfolio="<folder>"`, the folder of the portfolio it belongs to, so your look's stylesheet can address one portfolio. Without this key the attribute is not printed; `false` is refused, because the key is left out rather than written off. |
| `redirects` | 1 | old address to new page, one redirect page each. |
| `resume` | 1 | the resume's source and PDF, or null for none (keys below). |
| `budgets` | 1 | overrides for the performance limits (keys below). |

`resume` holds `path`, `pdf`, `paper`, `headings`, `layout`, `titleForm`, `piecesLabel`, `pieceLabel`; `paper` is one of `Letter`, `A4`.

`headings` and `layout` need schema 4, and `titleForm` needs schema 8; written at their default they are accepted and dropped.

| resume key | meaning |
| --- | --- |
| `resume.path` | the resume's Markdown source (default `content/resume/resume.md`). |
| `resume.pdf` | the resume's PDF (default `content/resume/resume.pdf`), or null for no PDF. |
| `resume.paper` | `Letter` or `A4`; required when the resume has a PDF. |
| `resume.headings` | `shift` (the default: a `#` is printed as h2) or `as-written` (a `#` is h1) for the resume's body headings (schema 4). |
| `resume.layout` | `plain` (the default) or `cards` (each role a card) for the resume's body (schema 4). |
| `resume.titleForm` | `title` (the default: the resume page's `<title>` leads with the resume's own `title`) or `page` (it leads with the word the menu prints for the resume page, `nav.labels.resume`, else `Resume`; the heading stays the resume's `title`) (schema 8). |
| `resume.piecesLabel` | the word printed before the pieces listed under a resume entry (schema 12): one line of text, at most 80 characters; the default `Projects` is never written. |
| `resume.pieceLabel` | the word printed before the resume entry a piece belongs to (schema 12): one line of text, at most 80 characters; the default `Part of` is never written. |

`blocks` holds `headingLevel`, `loneReferenceGrid`, `videoEmbed`, `unlistedVideos`, `headings`; it needs schema 4, and a file below schema 4 that holds it is refused with `needs "schema": 4`. `headings` needs schema 6 and `unlistedVideos` schema 9, refused below them the same way.

| blocks key | meaning |
| --- | --- |
| `headingLevel` | a whole number from 2 to 6: the h-level a `###` heading prints at inside a block, so the outline matches the page you moved from; a deeper heading keeps its distance from it. Only a `:::carousel` slide holds headings (tiles, quote, quotes, gallery and videos hold none). Absent, a block's headings print one level below what is written, or as the resume's `headings` says. |
| `loneReferenceGrid` | true or false: `true` prints a `ref:` line that stands alone inside `<div class="ref-grid">`, as two or more `ref:` lines print, for a site whose old pages wrapped a single reference in a grid (the grid's track bounds the card's width). Absent or `false`, a lone `ref:` line is a bare card; `false` is written away. |
| `videoEmbed` | `facade` (the default) or `live`: the address a `:::videos` row and a gallery video carry. `facade` is the privacy form the plugin has always written, a Vimeo address with `dnt=1`. `live` keeps the player's own address with nothing added (`https://player.vimeo.com/video/ID`, `https://www.youtube-nocookie.com/embed/ID`, a Drive `/preview` address), the form a site built elsewhere wrote in its pages, so a look that places the player in `videos.item` can match them. Only the address changes: whether a player loads with the page or after a click is the look's markup, and the plugin's own look still shows a click-to-load link. The same links are refused either way: https only, and only YouTube, Vimeo or a public Drive file. `facade` is written away. |
| `unlistedVideos` | `true` (schema 9; absent is the default): the private code of an unlisted Vimeo link, the part of its address after the video number, is sent to the player, in a `:::videos` row, a gallery video and a line that holds only the link. The code is then in the page, which a visitor can read; without this setting the build leaves it out, the player shows Vimeo's own notice instead of the video, and every build names each link it left the code out of. Only `true` is accepted. |
| `headings` | `shift` (the default: a `#` is printed as h2) or `as-written` (a `#` is h1) for the headings of every Markdown body but the resume's, which keeps `resume.headings` (schema 6); `shift` is written away. |

`references` holds `types`, `channels`, `unprinted` (schema 9; a file below schema 9 that holds it is refused with `needs "schema": 9`):

| references key | meaning |
| --- | --- |
| `references.types` | one to 60 distinct one-line words (compared case-sensitively); when set, a reference's `type` must be one of them. |
| `references.channels` | one to 60 distinct one-line words (compared case-sensitively); when set, a reference's `channel` must be one of them. |
| `references.unprinted` | `{"type": [...], "channel": [...]}`: words that are stored but never printed; with the matching list set, each must be in it. |

A word is one line of at most 80 characters. The words the plugin proposes when it captures or adopts a reference, which it never stores without your yes, and which your own list replaces: types `Article`, `Blog`, `Case study`, `Film`, `Interview`, `Podcast`, `Post`, `Presentation`, `Press`, `Report`, `Video`, `Website`; channels `Bluesky`, `Facebook`, `Instagram`, `LinkedIn`, `Medium`, `Pinterest`, `Substack`, `Threads`, `TikTok`, `Website`, `X`, `YouTube`.

`images` holds `sizes` (schema 10; a file below schema 10 that holds it is refused with `needs "schema": 10`):

| images key | meaning |
| --- | --- |
| `images.sizes` | `as-written` or `held`; see `images` above. |

`budgets` holds any of these, each with its default; `lazyImagesMaxMB` needs schema 10 and is refused below it the same way:

| budget | default | meaning |
| --- | --- | --- |
| `firstViewMaxMB` | 1.5 | first-view images per page, at 2x, in MB. |
| `pageImagesMaxMB` | 5 | all images per page, at 2x, in MB. |
| `sizeCopyOverKB` | 250 | an image over this many KB needs size copies. |
| `treeMaxMB` | 200 | the whole published tree, in MB. |
| `lazyImagesMaxMB` | 20 | the pictures of one page that load only as the visitor scrolls (`loading="lazy"`), at 2x, in MB, counted apart from the pictures that load first (schema 10); never less than `pageImagesMaxMB`. |

`menus` holds one object per menu, each with `on`, `items`; an item holds `label` and exactly one of `page` and `url`:

| menus key | meaning |
| --- | --- |
| `menus.<name>.on` | the pages the menu is on: `"all"`, or a list of page names. `guide` is that one page; `guide/` is that page and every page under it. |
| `menus.<name>.items` | the links, in order, at least one; a page may be in one menu once. |
| `menus.<name>.items[].label` | the words of the link, one plain line. |
| `menus.<name>.items[].page` | a page of this site, by the name `{{link:}}` takes, such as `home` or `guide/install`. |
| `menus.<name>.items[].url` | a full `https:` or `mailto:` address, for anything outside this site. |

## Portfolio settings

The same keys are set in `site.json` `work` (the default portfolio) and in a portfolio's `page.md` front matter, which overrides them. Any other key is refused. `cardNumber`, `cardNumberFormat`, `cardLabels`, `backLink` need schema 4: a file below schema 4 that holds one is refused with `needs "schema": 4`; written at its default (`cardNumber` false, `cardNumberFormat` padded, `cardLabels` true) a key is accepted and dropped.

`cardImage`, `cardAlt`, `cardKicker`, `pieceLink`, `pieceTeaser` need schema 5: a file below schema 5 that holds one is refused with `needs "schema": 5`, and each is kept as written (`cardImage: cover` in a grid changes nothing, and is still a reason for schema 5).

`blankMeta` need schema 10, refused below it the same way.

| key | meaning |
| --- | --- |
| `label` | the portfolio's name in the menu and on its index. |
| `description` | the portfolio's meta description. |
| `required` | front matter keys every piece must have; a piece without one is refused. |
| `meta` | piece keys printed as a list on each piece's page, in this order. |
| `cardMeta` | piece keys printed on each piece's card. |
| `groupBy` | a piece key whose value groups the cards; `groups` names the allowed values. |
| `groups` | the allowed values of the `groupBy` key, in display order. |
| `labels` | display names: `labels.meta` for `meta` keys, `labels.groups` for group names (schema 2); at schema 6 `labels.counts`, the word after a group's count, per group name or `*`, under `one` (the count 1) and `other` (every other count), as `{"one": "piece", "other": "pieces"}` (two forms; a language with more keeps the word it was adopted with; `zero`, `two`, `few` and `many` are refused). |
| `cardNumber` | `true` prints `NN / YYYY` on each card: the piece's `order` to two digits, then its `year` (a whole number) or its date's year (schema 4). |
| `cardNumberFormat` | `padded` (the default) prints the card's order as two digits and its year, `02 / 2025`; `plain` prints the order as it is and its year, `2 / 2025`; `order` prints the order as it is and no year, `2` (schema 4; read only when `cardNumber` is on). |
| `cardLabels` | `false` prints a card's meta values without their labels; the piece page keeps its labels (schema 4; the default is `true`). |
| `backLink` | one line of text: a link back to the portfolio's index above each piece's title (schema 4). |
| `cardImage` | the picture a card shows (schema 5): `cover` (the default on a grid) or `photo` (the piece's `photo`, else its `cover`); under `view: roles`, where a card has no picture without it, either value gives each employer card the picture of its newest piece. |
| `cardAlt` | `true` (schema 5): a card's picture carries its own alt key (`coverAlt`, or `photoAlt` for a photo) instead of an empty alt; `title` (schema 6): the alt is the piece's title, whatever picture shows. |
| `cardKicker` | the name of a piece key (schema 5): that key's value is printed as one line with the piece wherever it is shown as a card or a tile (a list joined with `, `); a piece without the key has none. A built-in key, or a key `cardMeta` lists too, is refused. |
| `pieceLink` | `true` (schema 5): a piece page prints one outbound link, address `link`, text `linkLabel` (else the address's host). |
| `pieceTeaser` | `true` (schema 5): a piece page prints the piece's `teaser` as one paragraph under its title. |
| `groupCount` | `true` (schema 6): each group heading prints how many pieces it shows, with the word `labels.counts` gives; refused without `groupBy`. |
| `pieceRoles` | `true` (schema 6): a piece's `role` is a list of dated roles, `Title (dates)`, printed in the order written (see the schema-6 piece keys). |
| `blankMeta` | `omit` (schema 10; the only value): a listed key whose value is blank (no text, spaces only, an empty list) prints no row on the piece page and no separator on a card, and when none is left the list and the card's meta line are not printed; `false` and `0` are values. Without it a blank value prints an empty row, as before. |

Portfolio page keys (a `page.md`, schema 3): each is refused below schema 3 with `needs "schema": 3`.

| key | values | default | meaning |
| --- | --- | --- | --- |
| `order` | see meaning | none | menu order: a whole number; portfolios with one come first, ascending. |
| `tagline` | see meaning | none | one line printed under a portfolio index's title, or (schema 4) under the resume's title. |
| `sort` | `date`, `order` | `date` | how pieces are ordered: `date` (newest first) or `order` (a piece's own whole-number `order` first). |
| `menuLinks` | `index`, `single-piece` | `index` | `index` (the menu links the portfolio's index) or `single-piece` (links the piece when only one is built). |
| `view` | `grid`, `page` | `grid` | `grid` (the generated index) or `page` (your own `site/src/<portfolio>/index.html`); at schema 4 also `roles`, `map` or `showcase`; at schema 5 also `steps` (an ordered run of numbered steps: a step's number is its place in the portfolio's own piece order, from 1, printed as two digits). |

Schema 4 adds the `view` values `roles`, `map`, `showcase` (`view: map` reads `mapMask`), and these page keys; a file below schema 4 that holds any of them is refused with `needs "schema": 4`.

Schema 5 adds the `view` value `steps`; a file below schema 5 that holds it is refused with `needs "schema": 5`.

| key | values | default | meaning |
| --- | --- | --- | --- |
| `mapMask` | a path inside the portfolio folder | none | a path inside the portfolio folder to a land mask for `view: map` (schema 4); default: the plugin's own. |
| `onePieceIndex` | `redirect`, `listing` | `redirect` | what the index is when `menuLinks: single-piece` has the menu link a portfolio's one piece (schema 4): `redirect` (the default) serves the index address as a redirect page to the piece; `listing` builds the index as the portfolio's listing, as for any other portfolio. The menu links the piece either way. The listing is a page no menu item links, as the old index was: the publish check's reachable rule lets it through when it links nothing beyond its one published piece and nothing else in the site is unreachable. |

## Page front matter

Home, about, resume and portfolio pages read a fixed set of keys; any other key is refused. At schema 4 the home page also reads `eyebrow`, `role`, `showcase`, `samples`, `links`, `titleForm`, `introScope`, `partOrder`, and the resume page `tagline`, `links`; below schema 4 each is refused with `needs "schema": 4`.

| page | keys |
| --- | --- |
| home (`content/home.md`) | `title`, `description`, `featured`, `feed`, `endorsement`, `photo`, `photoAlt`, `contact` (and, at schema 4, `eyebrow`, `role`, `showcase`, `samples`, `links`, `titleForm`, `introScope`, `partOrder`) |
| about (`content/about.md`) | `title`, `description`, `endorsement`, `photo`, `photoAlt`, `contact` |
| resume (`content/resume/resume.md`) | `title`, `description` (and `contact` at schema 3, `tagline`, `links` at schema 4) |
| portfolio (`page.md`) | `title`, `label`, `description`, `required`, `meta`, `cardMeta`, `groupBy`, `groups`, `labels`, `cardNumber`, `cardNumberFormat`, `cardLabels`, `backLink`, `cardImage`, `cardAlt`, `cardKicker`, `pieceLink`, `pieceTeaser`, `groupCount`, `pieceRoles`, `blankMeta`, `order`, `tagline`, `sort`, `menuLinks`, `view`, `mapMask`, `onePieceIndex` |

| key | meaning |
| --- | --- |
| `title` | the page's title. |
| `description` | the page's meta description. |
| `featured` | the pieces to feature, as `portfolio/piece` names, in order (not used under `featuredFrom: flags`). |
| `feed` | reference names shown as the `Elsewhere` cards. |
| `endorsement` | a map with `quote` and, optionally, `by`. |
| `photo` | a published image in the page's media folder; `photoAlt` is then required. |
| `photoAlt` | the photo's alternative text (required with `photo`). |
| `contact` | a map of label to value, printed on the page. |
| `eyebrow` | one line printed above the home page's title; `{{home:eyebrow}}` in your own home page (schema 4). |
| `role` | one line printed below the home page's title; `{{home:role}}` in your own home page (schema 4). |
| `showcase` | pieces shown as tiles on the home page: `portfolio/piece`, or `portfolio/piece \| media/image.jpg` for a tile image of your choice; `{{home:showcase}}` (schema 4). |
| `samples` | reference names printed as reference cards with their role lines; `{{home:samples}}` (schema 4). |
| `links` | a map of label to an https address: `{{home:links}}` on the home page, and the links in the resume's header (schema 4). |
| `titleForm` | the form of the home page's `<title>` (schema 4): `site` (the default) is the site title alone; `page` is the home page's title, then ` \| `, then the site title, the form every other page's title has. The home page's heading is its title either way. |
| `introScope` | what the generated home's intro holds (schema 4): `body` (the default) is the whole body, with a `:::part` block printed where it stands; `first-block` is the body's first block, and every other block outside the `:::part` blocks is the part `rest`. A hand-made home page (`site/src/index.html`) places parts with its own tokens and ignores the key. |
| `partOrder` | the order the generated home prints its parts in (schema 4): a list of part names, each once, from `intro` (the photo, the intro and the endorsement), `rest`, `featured`, `showcase`, `feed`, `samples`, `links`, `contact` and the name of each `:::part` block of the body. A part not named follows the named ones in that order (the body's own parts after `rest`), so leaving one out never drops it. A name that is no part of the page, or one a page is not set up for (`rest` without `introScope: first-block`, `showcase` with no `showcase` key), is refused. A hand-made home page ignores the key. |
| `tagline` | one line printed under a portfolio index's title, or (schema 4) under the resume's title. |
| `order` | menu order: a whole number; portfolios with one come first, ascending. |
| `sort` | how pieces are ordered: `date` (newest first) or `order` (a piece's own whole-number `order` first). |
| `menuLinks` | `index` (the menu links the portfolio's index) or `single-piece` (links the piece when only one is built). |
| `view` | `grid` (the generated index) or `page` (your own `site/src/<portfolio>/index.html`); at schema 4 also `roles`, `map` or `showcase`; at schema 5 also `steps` (an ordered run of numbered steps: a step's number is its place in the portfolio's own piece order, from 1, printed as two digits). |
| `mapMask` | a path inside the portfolio folder to a land mask for `view: map` (schema 4); default: the plugin's own. |
| `onePieceIndex` | what the index is when `menuLinks: single-piece` has the menu link a portfolio's one piece (schema 4): `redirect` (the default) serves the index address as a redirect page to the piece; `listing` builds the index as the portfolio's listing, as for any other portfolio. The menu links the piece either way. The listing is a page no menu item links, as the old index was: the publish check's reachable rule lets it through when it links nothing beyond its one published piece and nothing else in the site is unreachable. |

## A piece's front matter

`title` is required. A piece also reads the group key (`groupBy`) and every key its portfolio's `meta` or `cardMeta` lists. **A key that is none of these is not published.** The build still builds the site and prints a warning naming the file, the key and the fix: add the key to `meta` or `cardMeta`, or remove it.

| key | meaning |
| --- | --- |
| `shortTitle` | a shorter title for cards and the menu. |
| `teaser` | one line printed on the card. |
| `coverPosition` | a CSS position for the cover, such as `center 30%`. |
| `cover` | the card's image: `media/<file>` in this piece's folder, or `ref:<name>`. |
| `order` | the piece's place when its portfolio sorts by `order`. |
| `title` | required; the piece's heading and card title. |
| `date` | `YYYY-MM-DD`; pieces sort newest first. |
| `draft` | `true` keeps the piece out of a publish build (a preview shows it). |
| `description` | the page's meta description (default: the teaser, then an excerpt). |
| `featured` | `true` features the piece (read only under `featuredFrom: flags`). |

A `meta` or `cardMeta` list that names a built-in key (`shortTitle`, `teaser`, `coverPosition`, `cover`, `order`, `title`, `date`, `draft`) is refused at schema 3, because the build shows it already.

Schema 4 reads more piece keys, each only where a setting uses it (so each is still reported as not published anywhere else):

| key | read under | meaning |
| --- | --- | --- |
| `employer` | `view: roles` | the organisation a piece belongs to; required of every piece under `view: roles`. |
| `role` | `view: roles`, `view: showcase`, or a piece the home page's `showcase` names | your role(s), text or a list; read under `view: roles`, and as a showcase tile's line when `tileRole` is absent. |
| `current` | `view: roles` | `true` marks the piece as your current role: its employer comes first under `view: roles`. |
| `period` | `view: roles` | one line, such as `2021 to now`, printed with the role under `view: roles`. |
| `pin` | `view: map` | `lat, lon` in decimal degrees: the piece's pin under `view: map`; out of range is refused there. |
| `tileImage` | `view: showcase`, or a piece the home page's `showcase` names | a file in the piece's `media/` folder: the tile's image (default: `cover`). |
| `tileAlt` | `view: showcase`, or a piece the home page's `showcase` names | the tile image's alternative text. |
| `tileRole` | `view: showcase`, or a piece the home page's `showcase` names | the line printed under the tile's title (default: `role`). |
| `year` | `cardNumber: true` | a whole number: the year `cardNumber` prints (default: the year of `date`). |

Schema 5 reads these piece keys, each ONLY under one of its triggers (a schema-5 view or setting of the piece's own portfolio). Without the trigger a key is what it was: not published, and named in the warning. Under it, a value that is not what the key means there (a `photo` that is no picture, a `link` that is no address) is refused with the way out: move that value to another key and list the new key in meta, or remove the trigger; and a `meta` or `cardMeta` list naming the key is refused, because the build shows it already. The key `cardKicker` names is read under `cardKicker`.

| key | read under | meaning |
| --- | --- | --- |
| `tileImage` | `view: steps` | a file in the piece's `media/` folder: the step's picture, first of `tileImage`, `photo`, `cover`. |
| `tileAlt` | `view: steps` | the alt of the step's picture when it is the `tileImage`. |
| `tileRole` | `view: steps` | the line printed under the step's title (default: `role`). |
| `role` | `view: steps` | the step's line when `tileRole` is absent. |
| `tilePosition` | `view: steps` | a CSS position: the `tileImage`'s `object-position` on a step. |
| `photo` | `view: steps`, `cardImage: photo` (either value under `view: roles`) | a file in the piece's `media/` folder, or `ref:<name>`: the step's picture after `tileImage`, and the card's picture under `cardImage: photo` (under `view: roles`, the employer card's under `cardImage`). |
| `photoAlt` | `view: steps`, `cardImage: photo` (either value under `view: roles`) | one line: the photo's alt wherever the photo is the picture shown. |
| `photoPosition` | `view: steps`, `cardImage: photo` (either value under `view: roles`) | a CSS position: the photo's `object-position` wherever it is the picture shown. |
| `coverAlt` | `view: steps`, `cardAlt: true` | one line: the cover's alt on a step that shows the cover, and on a card under `cardAlt: true`. |
| `teaser` | `pieceTeaser: true` | one line: printed under the piece page's title (the card and the meta description use it as before). |
| `link` | `pieceLink: true` | an `http` or `https` address: the piece page's outbound link. |
| `linkLabel` | `pieceLink: true` | one line: that link's text (default: the address's host). |

Schema 6 reads these piece keys, each ONLY under `pieceRoles: true` of the piece's own portfolio. Without it `role` and `current` keep the readings above, and `currentRole` is not published. Under it, a value that is not what the key means there is refused, naming the piece, and a `meta` or `cardMeta` list naming the key is refused, because the build shows it already.

| key | read under | meaning |
| --- | --- | --- |
| `role` | `pieceRoles: true` | a list of roles, each `Title (dates)` (the text before the last parenthesis, and what is inside it), printed in the order written; an unclosed parenthesis or an empty title is refused. |
| `current` | `pieceRoles: true` | `true` marks the piece current: its current role is the one `currentRole` names, else the first. |
| `currentRole` | `pieceRoles: true` | a whole number from 1: which entry of `role` is the current one; larger than the list is refused. |

**A piece is one page.** In a piece folder, a `.md` file other than `index.md`, and a sub-folder other than `media/`, are not published. The build names each one in a warning, and says: pieces have one page; put this in index.md, or start the name with _ to keep it as source. A name starting with `_` is the way to keep something there as source.

## References

`reference.json` holds these keys; `url` and `title` are required. `image`, `role`, `fetched`, `author` need schema 4: a file below schema 4 that holds one is refused with `needs "schema": 4`. `imageAlt`, `imagePosition` need schema 5, and `project`, `type`, `channel` schema 9, refused below them the same way.

| key | meaning |
| --- | --- |
| `url` | the page's address (required). |
| `title` | the page's title (required). |
| `description` | a short description. |
| `site` | the site's name. |
| `published` | the publication date. |
| `kind` | what sort of page it is. |
| `captured` | when it was captured. |
| `image` | the card image: a path inside the reference's own folder, such as `media/preview.jpg`; used instead of a `card` file, and naming both is refused (schema 4). |
| `role` | one line on what you did, printed on every card of the reference (schema 4). |
| `fetched` | the address the page was fetched from; adopt puts the template's `captured_from` here; stored, never printed (schema 4; a date written under the older wording still builds). |
| `author` | who wrote the page; printed through the optional `reference-card.author` part of your own look (0.8.0), never otherwise (schema 4). |
| `imageAlt` | one line: the alt of the reference's card picture, on every card of it (schema 5). |
| `imagePosition` | a CSS position such as `center 30%`: that picture's `object-position` (schema 5). |
| `project` | the piece this reference is for: a piece's folder name (`harbor-lights`), or `<portfolio>/<folder>` when two portfolios hold that name; a name that matches no piece is refused. One line; a blank value reads as absent (schema 9). |
| `type` | what the page is, in a word or two, such as `Post` or `Film`; one line of at most 80 characters, and one of `references.types` when the site sets that list. Printed through the optional `reference-card.type` part of your own look, never otherwise; a blank value reads as absent (schema 9). |
| `channel` | where its audience saw it, whatever host the address names, such as `Instagram`; one line of at most 80 characters, and one of `references.channels` when the site sets that list. Printed through the optional `reference-card.channel` part of your own look, never otherwise; a blank value reads as absent (schema 9). |

**Checking a reference in your editor.** The plugin ships a JSON Schema for `reference.json`, `reference/reference.schema.json`. To have VS Code check each reference as you type, add this to `.vscode/settings.json` in your site's repository, writing the version of site-studio you have installed in place of `<version>` (the address is that release's tag, so the file is the one your build reads; never `main`, which moves):

```json
{
  "json.schemas": [
    {
      "fileMatch": ["content/references/*/reference.json"],
      "url": "https://raw.githubusercontent.com/crinaro/marketplace/site-studio--v<version>/plugins/site-studio/reference/reference.schema.json"
    }
  ]
}
```

The schema checks what one file can state: the keys, that `url` and `title` are there, that `url` starts with `http://` or `https://`, that each value is text, the one-line rules and the length limits (`type` and `channel` carry the starter words as examples, never as a rule). It cannot check that a `project` names a piece, that `type` and `channel` are in your site's lists, that an `image` is a file that exists, that no `card` file sits beside it, or the `schema` your site declares: the build is the check either way. Offline, with schema download off, or where VS Code says the address is not trusted (trust it, or copy the file into your repository and use its relative path as the `url`), the editor checks nothing. Do not write a `$schema` key in a `reference.json`: the build refuses it.

## Layout tokens

A token is `{{name}}` or `{{name:argument}}`, in a page under `site/src` or in the layout (each scope below says where it is read). **An unknown token is refused**, naming the file and line; it is never printed as text. To show braces as text, write `&#123;&#123;`.

- **value**: a text value, in every file the build expands tokens in.
  - `{{siteUrl}}`: the site's address.
  - `{{siteTitle}}`: `siteTitle` from `site.json`.
  - `{{name}}`: `name` from `site.json`.
  - `{{year}}`: the year of the newest commit touching `site/` or `content/` (never the clock).
  - `{{root}}`: the relative path back to the site's root.
  - `{{assetVersion}}`: ten hex digits that change when a `site/src` stylesheet or script does, for an address such as `css/site.css?v={{assetVersion}}` (schema 6).
- **nav**: the site navigation, in every file the build expands tokens in.
  - `{{nav}}`: the menu: a `nav` element holding a list of links (do not put it inside a `nav` of your own: use `{{navLinks}}` there).
  - `{{navLinks}}`: the menu's links only, with no `nav` element and no list, for a layout that already wraps its links (schema 4); `nav.home` applies to it too.
- **link**: the address of a built page, as `{{link:work}}` or `{{link:work/piece}}`; a page that is not built is refused.
  - `{{link:<page>}}`: a link to a built page.
- **featured**: the featured cards, in `site/src` pages and the layout only (never a Markdown body).
  - `{{featured}}`: the featured selection as cards (a portfolio site only).
- **home**: one part of `content/home.md`, as `{{home:title}}`; `site/src` pages only (schema 3).
  - `{{home:<part>}}`: a part of the home page's copy.
- **layout**: a value only `site/templates/layout.html` receives.
  - `{{title}}`: the page's title.
  - `{{pageTitle}}`: the page's title with the site's.
  - `{{description}}`: the page's meta description.
  - `{{content}}`: the page's body.

`{{#page:X}}...{{/page}}` prints its block only when page X is built, and nothing otherwise (schema 2).

## Parts, site text and menus (schema 13)

For a hub or custom site. A part is a file `site/parts/<name>.html` (lower-case letters, digits and hyphens). A page uses it with `{{part:card title="Fast" url="{{link:work}}"}}`, or around a body with `{{#part:layout title="About us"}} ... {{/part}}`. The part prints a value with `{{value:title}}` and the body with `{{content}}`. `{{text:<name>}}` prints a line of `site.json` `text`. A menu prints with `{{menu:<name>}}` (list items) or `{{menuLinks:<name>}}` (bare links), inside a `<nav>` you write; `{{#menu:<name>}} ... {{/menu}}` prints its block only on that menu's pages.

- A call, a menu and `{{content}}` stand between two tags, never inside one, nor in a title, a script or a style.
- A value is one plain line in double quotes (`&quot;` prints a quote). It may hold `{{link}}`, `{{text}}`, `{{value}}`, `{{root}}`, `{{siteTitle}}`, `{{siteUrl}}`, `{{name}}`, `{{year}}`.
- Every value a part prints is given, and every value given is printed; `title=""` is a value. From schema 14 a part can make one optional (below).
- A part may use parts, but never itself, directly or through others.
- A value may stand between tags, in `<title>`, in these quoted attributes: `alt`, `class`, `content`, `datetime`, `for`, `height`, `id`, `label`, `lang`, `name`, `placeholder`, `role`, `title`, `value`, `width`, `aria-*`, `data-*`; and in these quoted address attributes: `action`, `cite`, `data`, `formaction`, `href`, `poster`, `src`, `srcset`, `xlink:href`. Anywhere else it is refused, naming the place.
- An address that holds a value must be `https:`, `mailto:`, `#`, relative or, at the root of a domain, `/`. A value that is only part of an address, or stands in `srcset`, holds letters, digits, `-`, `_`, `.`, `~` and `/` only, with no `..` step.

### Slots, optional values, styles and lists (schema 14)

These forms are read only at schema 14, and only as they are spelled here. Below it they are the page's own text, and so is any other spelling, such as `{{#if x}}` in a script; only `{{slot:x}}`, and a value in a `style` or a custom element's own attribute, are refused there.

- **Slots.** A part can take several formatted pieces. In a call, `{{#slot:summary}}Built in <b>one day</b>.{{/slot}}` gives one, and the part prints it with `{{slot:summary}}`. What stands outside the slots is the body, `{{content}}`. A slot stands directly in a call's body or in a list item. In one part a name is a value or a slot, never both, and `part` or `content` cannot be a name. A slot or body that holds words and is not printed is refused.
- **Optional values and slots.** In a part, `{{#if:url}} ... {{/if}}` prints its block when `url` is given and not empty, and `{{#unless:url}} ... {{/unless}}` when it is not. `{{#if:content}}` asks about the body. A name may be left out of a call when every place that prints it is inside an `if` of that name. `url="{{value:url}}"` passes a value on, given or not, and so does a slot that holds only `{{slot:x}}`. There is no `else` and no comparison.
- **Where such a block may stand**, whether it prints or not: between tags, where each element it opens closes in it; inside one quoted text attribute, as in `class="card{{#if:accent}} tinted{{/if}}"`; or between the attributes of a tag, holding whole quoted attributes, as in `<li{{#if:accent}} style="--accent:{{value:accent}}"{{/if}}>`. Never in an address, a `style`, a title or a script.
- **A value in a quoted `style`** stands after `name:` and is one or more of these, with one space between them: a colour such as #1a2b3c, a number with its unit, plain words, var(--name), or rgb(), hsl(), oklch() and their like with numbers in them. The rest of that declaration holds no quote, bracket, backslash or comment.
- **A value in a custom element**, such as `<my-menu current="{{value:path}}">`, may stand in any quoted attribute named with small letters, digits and hyphens, but not one that starts with `on`, `x-`, `v-` or `hx-`. The attribute may not start with an address scheme other than `https:` or `mailto:`. `style` and the address attributes keep their own rules.
- **Lists.** `site/lists/<name>.html` holds items: `{{item title="Fast" url="{{link:work}}"}}`, or `{{#item title="Small"}} ... {{/item}}` around slots and a body. `{{each:projects part="card"}}` prints the part once for each item, in order; any other word in it is a value given to every item. Between items only white space and comments may stand. An item may give what this part does not print, because another part may; the build notes what no part prints, and a list no page uses. A list cannot reach itself, and it is never published.

## Pages another generator made (schema 13)

For a hub or custom site. Your generator writes into `site/prebuilt/`, you commit what it wrote, and every file there is published at its own path, byte for byte. site-studio never runs the generator. `prebuilt` in `site.json` replaces `site/src/`: a site with files there, or in `site/parts/`, beside the key is refused, and so is a `site/prebuilt/` folder with files and no key.

- `sources` lists what the generator reads: a file, or a folder with `/` at its end, written from the top of the repository, with no pattern. It cannot name `site/` whole, the output, its record, `.site-studio/` or `.git/`: a record over those could never stay true.
- After each run, `build.py prebuilt-record` writes `site/prebuilt.json`: a fingerprint of the output and one of the sources. Commit both. A publish is refused when either no longer matches. It cannot see an input you did not list, nor a new version of the generator.
- With `"elsewhere"`, nobody checks that the output is current, and each publish says so.
- `menus` may stand beside it. Nothing is printed into your pages; the checks hold each page's `<nav>` to the menus it is on.
- Refused in the folder: `.map` files. Skipped: files an operating system leaves behind, such as `.DS_Store`.
- An HTML comment is refused, but for the marks some frameworks need, exactly: `<!---->`, `<!-- -->`, `<!--[-->`, `<!--[!-->`, `<!--]-->`, `<!--$-->`, `<!--/$-->`, `<!--$?-->`, `<!--$!-->`.
- This plugin's own forms with an argument, such as `{{link:work}}`, are refused. Other double braces are the page's own text.
- A file of code or data that no page, stylesheet or script names is published, and each build lists it: a script may work out the name while it runs. A page, picture, document or font that nothing names is refused.
- `localhost` in a script is refused, but for the bare quoted `http://localhost` that libraries use as a stand-in. A CSS comment is refused, but for Tailwind's own licence line.
- `sitemap.xml` must list your pages itself. If your generator writes an index of sitemaps, give the index another name or leave `sitemap.xml` out, and the build writes one.

## Your own look (schema 7)

A look is the markup the generated pages are printed through. Your own look is the normal way to shape a site, not a workaround: `lookLocal` lays `site/looks/local.json` over the look `look` names, construct by construct, and only you write that file. In a look file these need schema 7: the `reads` key; the `named` key; the slot `{{position}}` in `card.wrap` (the card's number with its running place on the page, as in `01 / 2022`); the slot `{{text}}` in `card.number` (the whole number in one copy of the part); the part `tiles.item-accent`; and the slot `{{usedBy}}` in `reference-card.wrap`, `feed.item` or `home-samples.item`, printed through the part `reference-card.used-by` (the first piece that names the reference). A look that holds none of them is read as before. In a look file these need schema 8: the slots `{{teaser}}` and `{{meta}}` in `roles-view.item` and `roles-view.item-current` (a roles card prints what a grid card prints); the slot `{{author}}` in `reference-card.wrap`, `feed.item` or `home-samples.item`, printed through the part `reference-card.author`; the slot `{{cardTitle}}` in `reference-card.used-by` (the using piece's `shortTitle`, else `title`); the parts `reference-card.kind-page`, `kind-article` and `kind-video` (the words `@kind` prints); and the five `reads` targets marked 0.8.0 below. In a look file these need schema 9: the slots `{{type}}` and `{{channel}}` in `reference-card.wrap`, `feed.item` or `home-samples.item`, each printed through the part of its own name, `reference-card.type` or `reference-card.channel` (the slot of each is `{{text}}`), with the reference's own `type` or `channel`; a part prints nothing for a reference that has no such value, or whose value the site's `references.unprinted` lists. A look that places a slot and writes no part for it is refused. `type`, `channel` and `project` are not `reads` sources.

`reads` maps a place a look prints to what it reads there, first value wins: `{"<target>": ["<source>", ...]}`, one to 4 sources, or `{"from": [...], "unless": "<key>"}`. A source is one of three kinds, by the target: a front-matter key of the piece or page (most targets); a key of the reference's `reference.json` (`reference-card.site.text`); or a picture key, `cover`, `photo` or `tileImage` (the three picture targets, which take no built-in). A source starting `@` is a built-in of that target. With no entry a target reads what it always did.

| target | built-ins | meaning |
| --- | --- | --- |
| `card.meta.text` | none | a card's meta rows (the keys of `cardMeta`); takes only `unless`: a row equal to that key's value is left out. |
| `card.teaser.text` | none | a card's teaser; without an entry the piece's `teaser`. |
| `card.wrap.image` | none | which picture a grid or featured card shows (0.8.0; an ordered list of `cover`, `photo`, `tileImage`, the first the piece has); without an entry what `cardImage` gives it. |
| `head.description` | none | the description a search result shows for a piece page; without an entry `description`, then `teaser`, then the start of the text. |
| `home-showcase.item.image` | none | which picture a home showcase tile shows when the tile names none of its own (0.8.0; an ordered list of `cover`, `photo`, `tileImage`); without an entry what `cardImage` gives it. |
| `kicker.wrap.text` | `@portfolio`, `@group` | a card's kicker line (0.8.0; built-ins `@portfolio`, the portfolio's label, and `@group`, the piece's group label, nothing outside a group); without an entry the piece key `cardKicker` names. |
| `meta-list.item.value` | none | a piece page's meta rows (the keys of `meta`); takes only `unless`: a row equal to that key's value is left out. |
| `piece-roles.item-current` | `@first`, `@last` | which of a current piece's dated roles prints through `item-current`; without an entry `currentRole`, then the first. |
| `piece-teaser.wrap.text` | none | the teaser line under a piece page's title; without an entry the piece's `teaser`. |
| `reference-card.site.text` | `@kind` | the text of a reference card's `site` part (0.8.0; sources are the keys of a `reference.json`; `@kind` is the word your look's `reference-card.kind-page`, `kind-article` or `kind-video` part gives for the reference's `kind`, nothing when it writes none); without an entry the reference's `site`. |
| `roles-view.item.employer` | none | the value a roles view groups by and prints as the employer; without an entry `employer`. |
| `roles-view.item.image` | none | which picture an employer card of a roles view shows (0.8.0; an ordered list of `cover`, `photo`, `tileImage`); without an entry what `cardImage` gives it. |
| `tiles.item-accent` | `@first`, `@last` | which tiles of a block print through `tiles.item-accent`; without an entry none do. |
| `video-embed.wrap.title` | `@caption` | the title of a video written alone on a line; without an entry its caption, then the word Video. |

`named` gives a block or a view a name of your own: `{"<name>": {"like": "<base>", "parts": {...}}}`. It reads the data its base reads and prints through the parts you write; a part you leave out prints as the plugin's. A block's name is then opened in content as `:::<name>`, a view's is a page's `view: <name>`. The name is a letter, then letters, digits, `-` or `_`, at most 40 characters, and not a name of the plugin's. Blocks it can be like: `carousel`, `gallery`, `quote`, `quotes`, `tiles`, `videos`. Views: `roles-view`, `showcase-view`, `steps-view`.

## Markdown

Headings (a `#` is printed as h2: the page title is the h1), paragraphs, one level of `-`/`*` and `1.` lists, `>` quotes, `---`, `**bold**`, `*em*`, `` `code` ``, links and images. Raw HTML is escaped. A link must be http(s), mailto, an in-page `#anchor` or relative: a root-absolute link is refused, because the same site is served at `/<repo>/` and at `/`. A line holding only a YouTube, Vimeo or public Drive link is an embed; `ref: <name>` lines print reference cards.

At schema 3 these blocks are read (a block opens with `:::name` and closes with a line holding only `:::`); below schema 3 the same lines are text:

| block | write |
| --- | --- |
| `:::tiles` | one row per tile, `figure \| label`. |
| `:::quote` | the words, then optionally a last line `-- Name, Role, *Title*`. |
| `:::gallery` | image lines only. |
| `:::videos` | rows `title \| url` or `title \| url \| media/poster.jpg` (YouTube, Vimeo or a public Drive link). |
| `:::carousel` | blocks, or `###` headings that each start a slide. |
| `:::part` | `:::part <name>`: a named part of the home page, read by `{{home:<name>}}`; from schema 4 it may hold any number of the other blocks. |
| `:::quotes` | several quotes in a grid (schema 4): each quote's words, then a line `-- Name, Role, *Title*` that ends it. |

Schema 4 reads `:::quotes` as well (below 4 it is an unknown block, refused). A gallery row may be an image line followed by a space and a YouTube, Vimeo or public Drive address (the image's own caption still goes in its quotes): the item opens the video without a script, and plays it in place with one. On the resume page `resume.layout: cards` makes each `###` heading holding a role, a space, a middle dot (U+00B7), a space and an organisation a card that runs to the next heading of level 3 or above, and `resume.headings: as-written` prints a `#` as h1.

A part name may not be one of `title`, `description`, `intro`, `photo`, `endorsement`, `feed`, `contact`. At schema 4 it may not be one of `eyebrow`, `role`, `showcase`, `samples`, `links` either (the home keys of that schema); below 4 those names stay free, as in 0.3.x.

| line form | meaning |
| --- | --- |
| container | a line that opens a block: `:::name`. |
| leaf | a `::name` line: refused (this Markdown has no leaf directives). |
| close | a line holding only `:::` closes a block. |
| titled-image | an image line whose address is followed by a title in quotes prints that title as a caption. |

To show a block line as text, put a backslash in front of it, as `\:::tiles`.

## Images and size copies

A published image is `.jpg`, `.jpeg`, `.png`, `.gif`, `.webp`. A resized copy sits beside its original, and the build builds a `srcset` from the copies.

| naming | meaning |
| --- | --- |
| `.wNNN` | `<stem>.w<width><ext>` beside its original (schema 3); `<stem>-<width>w.<ext>` is read at every schema. |

Text files the build reads as text: `.html`, `.htm`, `.css`, `.js`, `.mjs`, `.json`, `.md`, `.txt`, `.xml`, `.svg`, `.webmanifest`.
