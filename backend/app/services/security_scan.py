import os
import json
import shutil
import logging
import asyncio
import tempfile
from datetime import datetime, UTC
from pathlib import Path
import git

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.config import settings
from app.security.encryption import decrypt_token
from app.models.models import (
    Repository,
    GithubAccount,
    SecurityReport,
    RiskLevel,
    RepositoryAnalytics,
    RepositoryScore,
)
from app.services.health_score import compute_health_score

logger = logging.getLogger(__name__)


async def run_subprocess(cmd: list[str], timeout: float = 90.0) -> tuple[int, str, str]:
    """Helper to run a command as an async subprocess securely."""
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE
        )
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
            return proc.returncode, stdout.decode(errors="replace"), stderr.decode(errors="replace")
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except ProcessLookupError:
                pass
            return -1, "", "Timeout exceeded"
    except Exception as e:
        return -2, "", str(e)


async def run_detect_secrets(target_dir: str) -> tuple[int, list[dict]]:
    """Runs detect-secrets on the directory and parses findings."""
    # detect-secrets scan <dir>
    cmd = ["detect-secrets", "scan", target_dir]
    code, stdout, stderr = await run_subprocess(cmd)
    
    findings = []
    secrets_found = 0
    
    if code >= -1 and stdout:
        try:
            data = json.loads(stdout)
            results = data.get("results", {})
            for filepath, issues in results.items():
                # Make filepath relative to target_dir for cleaner reporting
                rel_path = os.path.relpath(filepath, target_dir)
                for issue in issues:
                    secrets_found += 1
                    findings.append({
                        "tool": "detect-secrets",
                        "file": rel_path,
                        "line": issue.get("line_number"),
                        "message": f"Potential credential exposed (type: {issue.get('type')})",
                        "severity": "CRITICAL"
                    })
        except Exception as e:
            logger.error("Failed to parse detect-secrets JSON: %s", str(e))
            
    return secrets_found, findings


async def run_bandit(target_dir: str) -> tuple[int, list[dict]]:
    """Runs bandit on the directory and parses findings."""
    # bandit -r <dir> -f json -q
    cmd = ["bandit", "-r", target_dir, "-f", "json", "-q"]
    code, stdout, stderr = await run_subprocess(cmd)
    
    findings = []
    high_sev_count = 0
    
    if stdout:
        try:
            data = json.loads(stdout)
            results = data.get("results", [])
            for issue in results:
                rel_path = os.path.relpath(issue.get("filename", ""), target_dir)
                severity = issue.get("issue_severity", "LOW").upper()
                if severity == "HIGH":
                    high_sev_count += 1
                    
                findings.append({
                    "tool": "bandit",
                    "file": rel_path,
                    "line": issue.get("line_number"),
                    "message": f"Bandit issue: {issue.get('issue_text')} (CWE: {issue.get('cwe', {}).get('id')})",
                    "severity": severity
                })
        except Exception as e:
            logger.error("Failed to parse bandit JSON: %s", str(e))
            
    return high_sev_count, findings


async def run_semgrep(target_dir: str) -> tuple[int, list[dict]]:
    """Runs semgrep on the directory and parses findings."""
    # semgrep scan --config=auto --json --metrics=off <dir>
    cmd = ["semgrep", "scan", "--config=auto", "--json", "--metrics=off", target_dir]
    code, stdout, stderr = await run_subprocess(cmd, timeout=120.0)
    
    findings = []
    error_count = 0
    
    if stdout:
        try:
            data = json.loads(stdout)
            results = data.get("results", [])
            for issue in results:
                filepath = issue.get("path", "")
                rel_path = os.path.relpath(filepath, target_dir)
                extra = issue.get("extra", {})
                raw_severity = extra.get("severity", "INFO").upper()
                
                # Normalize severity
                if raw_severity == "ERROR":
                    severity = "HIGH"
                    error_count += 1
                elif raw_severity == "WARNING":
                    severity = "MEDIUM"
                else:
                    severity = "LOW"
                    
                findings.append({
                    "tool": "semgrep",
                    "file": rel_path,
                    "line": issue.get("start", {}).get("line"),
                    "message": f"Semgrep: {extra.get('message')} (Rule: {issue.get('check_id')})",
                    "severity": severity
                })
        except Exception as e:
            logger.error("Failed to parse semgrep JSON: %s", str(e))
            
    return error_count, findings


async def run_pip_audit(target_dir: str) -> tuple[int, list[dict]]:
    """Runs pip-audit on requirements.txt if present and parses findings."""
    req_file = os.path.join(target_dir, "requirements.txt")
    if not os.path.exists(req_file):
        return 0, []
        
    # pip-audit -r requirements.txt --format json
    cmd = ["pip-audit", "-r", req_file, "--format", "json"]
    code, stdout, stderr = await run_subprocess(cmd)
    
    findings = []
    vulnerability_count = 0
    
    if stdout:
        try:
            data = json.loads(stdout)
            dependencies = data.get("dependencies", [])
            for dep in dependencies:
                vulns = dep.get("vulns", [])
                if vulns:
                    name = dep.get("name")
                    version = dep.get("version")
                    for v in vulns:
                        vulnerability_count += 1
                        findings.append({
                            "tool": "pip-audit",
                            "file": "requirements.txt",
                            "line": None,
                            "message": f"Vulnerability in {name}@{version}: {v.get('id')} - {v.get('description')}",
                            "severity": "HIGH"  # Treat all verified package vulnerabilities as HIGH
                        })
        except Exception as e:
            logger.error("Failed to parse pip-audit JSON: %s", str(e))
            
    return vulnerability_count, findings


async def scan_repository(db: AsyncSession, repo_id: str) -> str:
    """Clones a repository shallowly, runs the security toolchain, aggregates findings, and recalculates score."""
    # Fetch repository and token details
    repo = await db.get(Repository, repo_id)
    if not repo:
        raise Exception(f"Repository {repo_id} not found.")
        
    github_account = await db.scalar(
        select(GithubAccount).where(GithubAccount.user_id == repo.owner_id)
    )
    if not github_account:
        raise Exception(f"GitHub account credentials not found for owner of repository {repo.name}.")
        
    access_token = decrypt_token(github_account.access_token_encrypted)
    
    # Secure clone URL
    clone_url = f"https://x-access-token:{access_token}@github.com/{repo.full_name}.git"
    
    # Establish a temp clone directory inside workspace
    backend_dir = Path(__file__).resolve().parent.parent.parent
    temp_root = backend_dir / "temp_scans"
    temp_root.mkdir(exist_ok=True)
    
    # Create target directory context
    temp_dir = tempfile.mkdtemp(dir=str(temp_root))
    
    try:
        logger.info("Cloning repository %s shallowly into %s", repo.full_name, temp_dir)
        git.Repo.clone_from(clone_url, temp_dir, depth=1)
        
        # Run scan tools concurrently
        secrets_task = run_detect_secrets(temp_dir)
        bandit_task = run_bandit(temp_dir)
        semgrep_task = run_semgrep(temp_dir)
        pip_audit_task = run_pip_audit(temp_dir)
        
        secrets_found, secrets_findings = await secrets_task
        high_bandit, bandit_findings = await bandit_task
        high_semgrep, semgrep_findings = await semgrep_task
        vulnerable_deps, pip_findings = await pip_audit_task
        
        # Combine findings list
        findings_json = secrets_findings + bandit_findings + semgrep_findings + pip_findings
        
        # Classify risk level
        risk_level = RiskLevel.LOW
        if secrets_found > 0:
            risk_level = RiskLevel.CRITICAL
        elif (high_bandit + high_semgrep + vulnerable_deps) > 0:
            risk_level = RiskLevel.HIGH
        elif len(findings_json) > 0:
            # Contains warnings / low-level issues
            # Check if any MEDIUM findings exist
            if any(f.get("severity") == "MEDIUM" for f in findings_json):
                risk_level = RiskLevel.MEDIUM
                
        # Write/Update SecurityReport record
        report_select = await db.execute(
            select(SecurityReport).where(SecurityReport.repository_id == repo.id)
        )
        report = report_select.scalar_one_or_none()
        if not report:
            report = SecurityReport(repository_id=repo.id)
            db.add(report)
            
        report.risk_level = risk_level
        report.secrets_found = secrets_found
        report.vulnerable_dependencies = vulnerable_deps
        report.findings_json = findings_json
        report.scanned_at = datetime.now(UTC).replace(tzinfo=None)
        
        await db.flush() # ensure report.id and updates are flushed
        
        # Update Repository Score (Health Score)
        analytics_select = await db.execute(
            select(RepositoryAnalytics).where(RepositoryAnalytics.repository_id == repo.id)
        )
        analytics = analytics_select.scalar_one_or_none()
        is_empty = analytics.is_empty if analytics else False
        
        score_data = compute_health_score(
            repo,
            secrets_found=secrets_found,
            vulnerable_deps=vulnerable_deps,
            is_empty=is_empty
        )
        
        score_select = await db.execute(
            select(RepositoryScore).where(RepositoryScore.repository_id == repo.id)
        )
        score = score_select.scalar_one_or_none()
        if not score:
            score = RepositoryScore(repository_id=repo.id)
            db.add(score)
            
        score.health_score = score_data["health_score"]
        score.readme_score = score_data["readme_score"]
        score.license_score = score_data["license_score"]
        score.documentation_score = score_data["documentation_score"]
        score.security_score = score_data["security_score"]
        score.activity_score = score_data["activity_score"]
        score.structure_score = score_data["structure_score"]
        score.recommendation = score_data["recommendation"]
        score.computed_at = datetime.now(UTC).replace(tzinfo=None)
        
        await db.commit()
        logger.info("Successfully completed security scan for repository %s (Risk: %s)", repo.full_name, risk_level)
        return report.id
        
    finally:
        # Guarantee cleanup of target clone directory
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
