from django.core.management.base import BaseCommand, CommandError

from portfolio import github
from portfolio.models import SiteProfile


class Command(BaseCommand):
    help = "Refresh the public GitHub snapshot (repositories and contribution calendar) shown on the site."

    def handle(self, *args, **opts):
        try:
            data = github.save_snapshot(SiteProfile.load().github_username)
        except github.GitHubError as exc:
            raise CommandError(str(exc)) from exc
        self.stdout.write(self.style.SUCCESS(f"Saved {len(data['repos'])} repositories and {len(data['days'])} days."))
