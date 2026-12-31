import re

from django.db.models import Prefetch
from django.shortcuts import get_object_or_404, render

from . import embedding, github
from .models import (
    Achievement,
    Certification,
    Project,
    ProjectMetric,
    SiteProfile,
    SkillGroup,
    Stat,
    TimelineEntry,
)

LEADS = 4  # featured projects shown large; the rest follow in a smaller grid


def _projects():
    return Project.objects.filter(published=True).prefetch_related(
        Prefetch("metrics", queryset=ProjectMetric.objects.order_by("order", "pk")), "images"
    )


def _site(request, path="/"):
    """Absolute URL of the public site, for canonical links and social previews."""
    from . import publish

    try:
        return publish.pages_url().rstrip("/") + path
    except publish.PublishError:
        return request.build_absolute_uri(path)


def _skill_index(groups, projects):
    """Skills with the projects that name them, so every claim can be checked."""
    haystacks = [
        (p, {s.casefold() for s in p.stack_list}, " ".join([p.title, p.summary, p.stack, p.body])) for p in projects
    ]
    index = []
    for g in groups:
        rows = []
        for skill in g.skill_list:
            # "Google Cloud Run" is written "Cloud Run" in the projects, "LLMs" also "LLM"
            names = {skill, re.sub(r"^(Google|IBM) ", "", skill), re.sub(r" API$", "", skill)}
            if skill == "LLMs":
                names.add("LLM")
            pattern = re.compile(r"(?<![\w+#])(?:%s)(?![\w+#])" % "|".join(map(re.escape, names)))
            short = len(skill) < 3
            used = [
                p for p, stack, text in haystacks
                if any(n.casefold() in stack for n in names) or (not short and pattern.search(text))
            ]
            rows.append({"name": skill, "projects": used})
        index.append({"name": g.name, "core": g.in_marquee, "skills": rows})
    return index


def _github(profile):
    """The stored snapshot, shaped for the template. None hides the section."""
    data = github.load_snapshot()
    if not data or data.get("username", "").lower() != profile.github_username.lower():
        return None
    languages = {}
    for r in data["repos"]:
        if r["language"]:
            languages[r["language"]] = languages.get(r["language"], 0) + 1
    ranked = sorted(languages.items(), key=lambda kv: (-kv[1], kv[0]))
    days = data["days"][-364:]
    weeks = [(days[i][0], sum(d[1] for d in days[i : i + 7])) for i in range(0, len(days), 7)]
    peak = max((n for _, n in weeks), default=0)
    return {
        "username": data["username"],
        "fetched": data["fetched_at"],
        "repos": data["repos"],
        "languages": [{"name": n, "count": c} for n, c in ranked],
        "weeks": [{"date": d, "count": n, "h": round((n / peak) ** 0.7, 3) if peak else 0} for d, n in weeks],
        "total": sum(n for _, n in weeks),
    }


def _placed(achievements):
    """Split highlights into rankings with a known field size ('Rank 652' of '32,000+ teams') and the rest."""
    placed, rest = [], []
    for a in achievements:
        rank = re.search(r"(?:rank|top|#)\s*([\d,]+)", a.headline, re.I)
        field = re.search(r"of\s+([\d,]+)\+?\s+teams", a.title, re.I)
        if rank and field:
            placed.append({"item": a, "rank": int(rank[1].replace(",", "")), "field": int(field[1].replace(",", ""))})
        else:
            rest.append(a)
    return placed, rest


def home(request):
    profile = SiteProfile.load()
    projects = list(_projects())
    featured = [p for p in projects if p.featured]
    leads, also = featured[:LEADS], featured[LEADS:]
    archive = sorted(projects, key=lambda p: (not p.featured, p.order, -p.year, p.pk))
    categories = []
    for p in archive:
        pair = (p.category, p.get_category_display())
        if pair not in categories:
            categories.append(pair)
    names = profile.full_name.split()
    placed, honours = _placed(Achievement.objects.filter(highlight=True).select_related("project"))
    context = {
        "profile": profile,
        "middle_name": " ".join(names[1:-1]),
        "stats": Stat.objects.all(),
        "home_page": True,
        "leads": leads,
        "also": also,
        "archive": archive,
        "categories": categories,
        "placed": placed,
        "honours": honours,
        "achievements": Achievement.objects.filter(highlight=False).select_related("project"),
        "certifications": Certification.objects.all(),
        "education": TimelineEntry.objects.filter(kind="education"),
        "experience": TimelineEntry.objects.exclude(kind="education"),
        "skills": _skill_index(SkillGroup.objects.all(), projects),
        "github": _github(profile),
        "embedding": embedding.build(projects),
        "commands": archive,
        "site_url": _site(request),
    }
    return render(request, "portfolio/home.html", context)


def project_detail(request, slug):
    projects = list(_projects())
    project = get_object_or_404(_projects(), slug=slug)
    ordered = [p for p in projects if p.featured] or projects
    nxt = None
    if project in ordered:
        nxt = ordered[(ordered.index(project) + 1) % len(ordered)]
    elif ordered:
        nxt = ordered[0]
    if nxt == project:
        nxt = None
    rest = [p for p in projects if p != project and p != nxt]
    return render(
        request,
        "portfolio/project.html",
        {
            "profile": SiteProfile.load(),
            "project": project,
            "next_project": nxt,
            "more": sorted(rest, key=lambda p: (not p.featured, p.order))[:8],
            "commands": sorted(projects, key=lambda p: (not p.featured, p.order)),
            "site_url": _site(request, project.get_absolute_url()),
        },
    )


def not_found(request, exception=None):
    context = {"profile": SiteProfile.load(), "commands": Project.objects.filter(published=True)}
    return render(request, "portfolio/404.html", context, status=404)
