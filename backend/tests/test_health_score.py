from datetime import datetime, timedelta
from app.models.models import Repository, RepoRecommendation
from app.services.health_score import compute_health_score


def test_readme_score():
    # Repository with readme
    repo_with = Repository(has_readme=True)
    res_with = compute_health_score(repo_with)
    assert res_with["readme_score"] == 20

    # Repository without readme
    repo_without = Repository(has_readme=False)
    res_without = compute_health_score(repo_without)
    assert res_without["readme_score"] == 0


def test_license_score():
    # With license
    repo_with = Repository(license_name="MIT")
    res_with = compute_health_score(repo_with)
    assert res_with["license_score"] == 10

    # Without license
    repo_without = Repository(license_name=None)
    res_without = compute_health_score(repo_without)
    assert res_without["license_score"] == 0


def test_documentation_score():
    # Full docs: description, topics, readme
    repo = Repository(description="A test repo", topics=["test"], has_readme=True)
    res = compute_health_score(repo)
    # readme: 20, license: 0, docs: 15 * 0.4 (desc) + 15 * 0.3 (topics) + 15 * 0.3 (readme) = 6 + 4.5 + 4.5 = 15
    assert res["documentation_score"] == 15

    # Partial docs: description only
    repo_partial = Repository(description="A test repo", topics=None, has_readme=False)
    res_partial = compute_health_score(repo_partial)
    # docs: 15 * 0.4 = 6
    assert res_partial["documentation_score"] == 6


def test_security_score():
    repo = Repository()

    # No secrets, no vulnerable deps
    res = compute_health_score(repo, secrets_found=0, vulnerable_deps=0)
    assert res["security_score"] == 20

    # Secrets found: security score is 0
    res_secrets = compute_health_score(repo, secrets_found=3, vulnerable_deps=0)
    assert res_secrets["security_score"] == 0

    # Vulnerable deps found: penalty applied (4 per dep, max 20)
    res_deps = compute_health_score(repo, secrets_found=0, vulnerable_deps=2)
    assert res_deps["security_score"] == 12  # 20 - 8 = 12

    res_deps_max = compute_health_score(repo, secrets_found=0, vulnerable_deps=10)
    assert res_deps_max["security_score"] == 0  # 20 - 40 = -20 -> min capped at 0


def test_activity_score():
    # Push within 30 days
    repo_recent = Repository(pushed_at=datetime.utcnow() - timedelta(days=15))
    res_recent = compute_health_score(repo_recent)
    assert res_recent["activity_score"] == 15

    # Push within 90 days
    repo_mid = Repository(pushed_at=datetime.utcnow() - timedelta(days=60))
    res_mid = compute_health_score(repo_mid)
    assert res_mid["activity_score"] == 10  # round(15 * 0.7) = 10

    # Push within 365 days
    repo_year = Repository(pushed_at=datetime.utcnow() - timedelta(days=200))
    res_year = compute_health_score(repo_year)
    assert res_year["activity_score"] == 4  # round(15 * 0.3) = 4.5 -> rounds to even 4 in Python 3

    # Push older than 1 year
    repo_old = Repository(pushed_at=datetime.utcnow() - timedelta(days=400))
    res_old = compute_health_score(repo_old)
    assert res_old["activity_score"] == 0


def test_structure_score():
    # Has all (CI, Docker, Tests)
    repo = Repository(has_ci=True, has_docker=True, has_tests=True)
    res = compute_health_score(repo)
    # structure: 20 * 0.4 (ci) + 20 * 0.3 (docker) + 20 * 0.3 (tests) = 8 + 6 + 6 = 20
    assert res["structure_score"] == 20

    # Has CI and Tests only
    repo_partial = Repository(has_ci=True, has_docker=False, has_tests=True)
    res_partial = compute_health_score(repo_partial)
    # structure: 8 + 0 + 6 = 14
    assert res_partial["structure_score"] == 14


def test_recommendation_and_total():
    # Excellent repo
    repo = Repository(
        has_readme=True,
        license_name="MIT",
        description="Best project",
        topics=["python", "ai"],
        has_ci=True,
        has_docker=True,
        has_tests=True,
        pushed_at=datetime.utcnow() - timedelta(days=5),
    )
    res = compute_health_score(repo)
    # readme: 20, license: 10, docs: 15, security: 20, activity: 15, structure: 20 -> total: 100
    assert res["health_score"] == 100
    assert res["recommendation"] == RepoRecommendation.KEEP

    # Empty repo -> ARCHIVE
    repo_empty = Repository()
    res_empty = compute_health_score(repo_empty, is_empty=True)
    assert res_empty["recommendation"] == RepoRecommendation.ARCHIVE

    # Poor score (< 25) -> ARCHIVE
    repo_poor = Repository(has_readme=False)
    res_poor = compute_health_score(repo_poor)
    assert res_poor["health_score"] < 25
    assert res_poor["recommendation"] == RepoRecommendation.ARCHIVE
