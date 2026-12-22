# levimurombo.space

Portfolio and CV site for Levison (Levi) T. Murombo, designer and art director in Harare.
One static page plus a CV, a project brief page, a client handover page and one serverless function, no build step. Hosted on Vercel from this repo:

- Push to `main` = live on levimurombo.space in about a minute.
- Push any other branch = Vercel preview URL (shown in the GitHub commit status / PR checks).

## How to make a change

1. Read the relevant part of `index.html` first. Make the smallest change that does the job.
2. Work on a branch named `edit/<short-topic>` unless Levi says "push it live".
3. Run `python3 tools/qa.py` from the repo root. Every check must pass. Never weaken a check to get a pass.
4. Push the branch, open a PR, and give Levi the Vercel preview link plus a short checks table
   (requirement, verdict, evidence). Merge to `main` only when he approves.
5. Report what changed, what passed and anything still open.

Ask before anything that publishes, deletes or spends. Previous versions live in git history, so revert with a new commit rather than rewriting history.

## Stack (keep it this way)

- `index.html`, `cv.html`, `brief.html`, `clients.html`, `404.html` and `api/brief.js`. In each page all CSS is in `<head>` and all JS at the end of `<body>`. No framework, no npm, no bundler, no libraries, no third-party requests.
- The liquid is raw WebGL2: `makeField(canvas)` in `index.html`. Pass 1 paints the backdrop (headline, project picture, wipe) to a texture. Pass 2 draws the liquid, which reflects or refracts that texture.
- Fonts are self-hosted in `fonts/`: Unbounded (headings, names) and Onest (text), both variable and subset, licences in `fonts/OFL.txt`. Fonts are cached for a year, so a changed font needs a new file name.

## Map of index.html

Page order: nav (name, Ink / Chrome / Glass switch, links) > `#top` (the stage: headline, then six full-screen projects) > `#work` (all 22 projects) > `#films` (six films) > `#about` > `#contact` and footer. Overlays: `#case` (case study), `#menu` (phone menu).

Key JS objects:

- `S`: the seven stage states. `k` case key, `d` and `m` picture for desktop and phone as `[slug, focusX, focusY, zoom]`, `pd` and `pm` where the liquid sits on desktop and phone as `[x, y, size]`. Keep the liquid off logos, faces and text.
- `C`: all 22 case studies in list order. `t` title, `client`, `scope`, `region`, `desc`, `p` list picture, `img` gallery. Gallery items are `['slug']` for an image or `['slug','poster-slug']` for a film.
- `DIM` and `ALT`: size and description of every picture, by slug. Both are required for each new picture.
- `FIN`: the three materials. `target()`: where the liquid goes in each section.
- Slugs map to files in `img/` (`img/<slug>.webp`, films `img/<slug>.mp4` with poster `img/<slug>.jpg`).
- Deep links: `levimurombo.space/#<case-key>` opens that case study.
- `LEVI.state()` and `LEVI.hold(n)` are for tests and screenshots: hold the stage at state n, for example `LEVI.hold(1.5)`. `LEVI.hold(null)` lets go.
- `cv.html` (served at `/cv`): one-page CV that prints to PDF. Every fact on it must already be on the main site. Swap for Levi's own PDF when he supplies one.
- `clients.html` (served at `/clients`): opens unlisted, encrypted handovers from `handovers/`. Not indexed.

## Project brief (/brief)

- `brief.html` (served at `/brief`): multi-step client brief for Logo, Website and 3D. Self-contained like `cv.html`, same tokens and fonts, no libraries.
  Questions live in the `S` array in its script (one object per step, `when` ties a step to a project type). Change questions there.
  Text answers save to localStorage, uploads to IndexedDB. Images are shrunk in the browser (long edge 1600 px) and capped at 3.2 MB per brief so the request stays under Vercel's 4.5 MB limit.
- `api/brief.js`: Vercel serverless function (Node, no npm) that emails the brief with images attached through Resend.
  Env vars in Vercel: `RESEND_API_KEY` (required), `BRIEF_TO` (default levimurombo@gmail.com), `BRIEF_FROM` (a sender on a domain verified in Resend; also turns on the client's copy).
  Without `BRIEF_FROM`, mail comes from onboarding@resend.dev, which Resend only delivers to the Resend account owner's address.
- If sending fails, the page offers Email and WhatsApp fallbacks with the brief as text.
- Linked from the contact section. The hero "Start a project" button goes to `#contact` and sits beside "View CV" (qa.py checks this).

## Adding work

- Images: WebP, long edge 1600 to 2000 px, ideally under 350 KB. Give every `<img>` width and height attributes.
- Videos: H.264 MP4, silent web cut, under about 6 MB, with a poster image.
- New case study: add it to `C`, add its pictures to `DIM` and `ALT`, then add a row to the list in `#work` that links to `#<case-key>`. To feature it, add a state to `S` and a matching `.sl` card in `#top`.

## Content rules from Levi (non-negotiable)

- Never use em dashes anywhere (copy, code comments, commit messages).
- Never invent testimonials, client quotes, ratings or results.
- AURA Technologies internal numbers are not approved for public use. The "fastest-growing Starlink reseller" recognition can be mentioned.
- Do not present AI-generated imagery as client work.
- No photos of AURA colleagues.
- The site must not read like an AURA website. AURA is one client among many.
- Contact details: levimurombo@gmail.com, +263 773 766 393.
- The 12 brand-index descriptions were written from the visuals. Levi still needs to confirm them.

## Design language

Quality in one line: it reads like a lab demo you can touch, and the work stays the brightest thing on screen.

- One idea: a black magnetic liquid that reacts to the visitor and mirrors each project. Do not add a second effect.
- The site is black, white and grey. Colour comes only from the work. Great Zimbabwe appears only inside the NHAKA watch project.
- Tokens on `:root`: `--bg #050506`, `--surface #121215`, `--text #F4F5F7`, `--muted #A9ABB3`, `--on-text #050506`. Every text pair passes WCAG AA.
- Spacing, type sizes, radii and timings are tokens too. Use them, no loose values.
- House rules (from Levi's Unvibe file): no gradients, no uppercase labels above headings, no middot lists, no decorative numbers or lines, no thick side borders, one white main button per screen, interface motion 150 to 400 ms and 16 px at most. The liquid and its wipe are the one exception on motion.
- Text over a picture always sits on a solid panel.
- Respect `prefers-reduced-motion` (the liquid holds still, projects cut). Without WebGL2 the page shows the same content as plain pictures.
- Phones: no horizontal overflow at 390 px, tap targets at least 44 by 44 px.

## Gotchas

- `C`, `S`, `DIM` and `ALT` are strict JSON. qa.py parses them, so keep double quotes and no trailing commas.
- The headline is drawn into WebGL so the liquid can bend it. The real `<h1>` is still in the page for readers and search. Change both `headline()` and the `<h1>`.
- Resolution drops by itself on slow graphics cards (`tier`). Set `window.__HQ=1` before load to stop that for screenshots.
- Do not add an opaque, square-cornered layer directly over the fixed canvas. Some Chrome setups then stop painting the canvas under it.
- Headless test browsers render WebGL slowly. That is the test machine, not the site.
- `tools/out/` holds QA screenshots and is git-ignored.
