# Yadunandan M Nimbalkar — Portfolio

A Django portfolio whose centrepiece is a sculpture computed from its own words, with an
admin "studio" so every word, project, metric, certificate and image can be edited
without touching code.

**The sculpture.** `portfolio/embedding.py` weighs the words in every project write-up
(TF-IDF), compares projects by cosine similarity and lays them out in 3D (SMACOF). The
browser wraps one surface around them, so each swelling is a project and projects that share
vocabulary grow together. Publish a new project and the form changes. It is drawn as contour
lines by about 450 lines of hand-written WebGL2, with four arrangements: the raw text, separate
clusters, a decision surface and the learned representation. Press and hold it to see the words
it is made of; point at a line to see which project it came from.

**The colours.** Each project sits on a colour taken from its own screenshot
(`portfolio/tone.py`), adjusted until the text on it is comfortably readable.

**Live:** https://yadu080.github.io/ (GitHub Pages, published from the studio)

## Everyday editing (no code)

1. Double-click **Open Portfolio Studio.command** in this folder. The first time, it asks
   you to create a username and password for the studio.
2. Your browser opens the studio. Edit anything and save; check it at http://127.0.0.1:8000.
3. On the studio home page, press **Publish to the live site**. The public site updates in about a minute.

Publishing renders every page to plain HTML and pushes it to the `Yadu080/yadu080.github.io`
repository (change with `PORTFOLIO_PUBLISH_REPO=owner/name`). From a terminal:
`python manage.py publish_site`. Your content lives in `db.sqlite3` and `media/` on this
computer, so back that folder up.

## Run it locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_portfolio      # loads GitHub + LinkedIn content (first run only)
python manage.py createsuperuser     # your login for the studio
python manage.py runserver
```

Site: http://127.0.0.1:8000 · Studio: http://127.0.0.1:8000/admin

## Editing without code (the studio at /admin)

| To change… | Go to |
|---|---|
| Name, statement, About text, photo, availability, email, phone, links, résumé PDF, project-page background | **Site profile** |
| The numbers in About | **Stats** |
| Projects, their metrics, gallery images, case-study text | **Projects** |
| Rankings, hackathons, leadership | **Achievements** (tick *Highlight* for the big rows) |
| Licences & certifications | **Certifications** |
| Education and volunteering | **Timeline entries** |
| Skills (each is linked to the projects that mention it) | **Skill groups** |

Tips:
- Wrap words in `*asterisks*` in the statement, manifesto or closing heading to set them in the accent colour.
- Upload a **résumé PDF** in Site profile and a Résumé button appears in the hero, top bar, search and contact section.
- Case studies accept Markdown (`## Heading`, `**bold**`, `- lists`, links).
- **Featured** puts a project near the top; the first four by **Order** each get a full screen.
- An achievement whose headline is a ranking ("Rank 652", "Top 20") and whose title says "of 32,000+ teams" is drawn as a crowd, one dot per team.
- **Footnote** in Site profile is a small line at the very bottom of the page.
- No cover image? Pick a **Cover style** and the site draws a unique generative cover for it.

### Adding new GitHub projects
Projects → **Import from GitHub** lists every public repo of the username in Site profile
that isn't on the site yet. Tick the ones you want: they arrive as drafts with description,
language, topics, stars and links filled in. Add metrics or a cover, tick **Published**, save.
The **Refresh stars / language** action re-syncs existing projects. Set `GITHUB_TOKEN` to
raise GitHub's anonymous rate limit (optional).

## Alternative: run it as a live Django server (e.g. Render, Railway)

- Build command: `./build.sh`
- Start command: `gunicorn config.wsgi`
- Environment: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY=<long random string>`,
  `DJANGO_ALLOWED_HOSTS=yourdomain.com`, `DJANGO_CSRF_TRUSTED_ORIGINS=https://yourdomain.com`
- Content lives in SQLite and uploads in `media/`. Mount a persistent disk and point
  `DJANGO_DB_PATH` and `DJANGO_MEDIA_ROOT` at it so edits survive redeploys.

## The GitHub section

The page ships with a saved copy of your public repositories and contribution calendar, so
nothing depends on GitHub being up and no token reaches the browser. **Publish** refreshes it
(or run `python manage.py sync_github`). When a visitor reaches the section, one anonymous
request updates the listed repositories; if GitHub is unreachable or rate-limited the saved
copy stays and the page says so. Hide a repository by adding its name to
`GITHUB_HIDDEN_REPOS` in `config/settings.py`.

## Effects and accessibility

Motion and glass follow the visitor's system settings (*Reduce motion*, *Reduce
transparency*). The **Effects** switch in the footer and the command palette (Ctrl/Cmd+K)
overrides both. Without WebGL or JavaScript the sculpture becomes a still image and all
content stays readable.

## Structure

```
config/                 settings, urls
portfolio/models.py     everything editable
portfolio/admin.py      the studio, incl. GitHub import
portfolio/embedding.py  project text -> 3D positions
portfolio/tone.py       a colour field for each project, from its screenshot
portfolio/github.py     GitHub import, refresh and the public snapshot
portfolio/publish.py    static build and push to GitHub Pages
portfolio/templates/portfolio/   home, case study, 404 and shared parts
portfolio/static/portfolio/css/  core.css (tokens, glass, navigation), home.css, project.css
portfolio/static/portfolio/js/   main.js starts everything; sculpture*.js, glass.js, palette.js,
                                 stack.js, places.js, index.js, hub.js, nav.js,
                                 peek.js, covers.js, env.js
scripts/render_stills.py         re-renders the fallback image, link preview and page background
seed_media/                      original screenshots
```

The only front-end dependency is [Motion](https://motion.dev), for springs. It loads from a CDN
with an integrity hash; if it fails, the site works without animation.
