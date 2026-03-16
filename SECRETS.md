# Managing Secrets & Environment Variables

This guide explains how to safely handle sensitive data (API keys, credentials, etc.) in the BioSpec pipeline.

---

## 🔐 Security Principles

**NEVER commit secrets to version control.**

Once a secret is in git history, it's compromised forever. Even if you delete it later, it remains in the git history where anyone with repository access can find it.

---

## 📋 What Gets Ignored

The `.gitignore` file prevents these sensitive files from being committed:

```
.env                    # Local environment variables
.env.local              # Local overrides
*.key                   # Private keys
*.pem                   # Certificates
credentials.json        # Service account credentials
api_keys.txt            # API key dumps
secrets.json            # Generic secrets
```

**Check the `.gitignore` file for the complete list.**

---

## 🛠️ Setting Up Environment Variables

### Option 1: Environment Variables (Recommended)

```bash
# Set in your shell
export NEBIUS_API_KEY='sk_...'

# Verify it's set
echo $NEBIUS_API_KEY

# Persist across sessions (add to ~/.bashrc or ~/.zshrc)
echo "export NEBIUS_API_KEY='sk_...'" >> ~/.bashrc
source ~/.bashrc
```

**Pros:**
- ✅ Simple and standard
- ✅ Works across all tools
- ✅ No files to manage
- ✅ System-level isolation

**Cons:**
- ❌ Not persistent across shell sessions (unless added to rc files)
- ❌ Visible in process list with `ps`

### Option 2: .env File (Development Only)

**⚠️ IMPORTANT: Never commit .env files!**

1. Create `.env` in project root:

```bash
# .env (NEVER commit this!)
NEBIUS_API_KEY=sk_...
```

2. Load with `python-dotenv`:

```python
from dotenv import load_dotenv
import os

load_dotenv()  # Load from .env
api_key = os.environ.get("NEBIUS_API_KEY")
```

3. Install package:

```bash
pip install python-dotenv
```

**Pros:**
- ✅ Easy to manage multiple variables
- ✅ Environment-specific (dev, test, prod)
- ✅ Well-supported by tools

**Cons:**
- ❌ Must be in .gitignore
- ❌ Easy to accidentally commit
- ❌ Not suitable for production

### Option 3: Secret Manager (Production)

For production deployments, use a proper secret manager:

- **AWS Secrets Manager**
- **HashiCorp Vault**
- **Azure Key Vault**
- **Google Cloud Secret Manager**
- **1Password / LastPass**

---

## ✅ Best Practices

### 1. Use Environment Variables in Code

```python
import os
from typing import Optional

def get_api_key() -> str:
    """Get API key from environment variable.

    Raises:
        ValueError: If NEBIUS_API_KEY is not set
    """
    api_key = os.environ.get("NEBIUS_API_KEY")
    if not api_key:
        raise ValueError(
            "NEBIUS_API_KEY not set. "
            "Run: export NEBIUS_API_KEY='your-key'"
        )
    return api_key

# Good practice: validate early
try:
    api_key = get_api_key()
except ValueError as e:
    print(f"❌ Error: {e}")
    exit(1)
```

### 2. Never Log Secrets

```python
# ❌ BAD - logs expose secrets
logger.debug(f"Using API key: {api_key}")
print(f"API key is: {api_key}")

# ✅ GOOD - sanitize sensitive data
logger.debug("API key configured")
logger.debug(f"API key prefix: {api_key[:10]}...")
```

### 3. Use .env.example

Create a template showing required variables:

```bash
# .env.example (SAFE TO COMMIT)
# Copy this to .env and fill in your values

NEBIUS_API_KEY=sk_...your-key-here...
NEBIUS_BASE_URL=https://api.tokenfactory.nebius.com/v1/
DEBUG=false
```

Add to git:
```bash
git add .env.example
```

### 4. Document Required Variables

In your README or setup guide:

```markdown
## Environment Variables

Set these before running:

- `NEBIUS_API_KEY` - Your Nebius Token Factory API key
  - Get from: https://tokenfactory.nebius.com/
  - Format: `sk_...`
  - Required: Yes
```

### 5. Rotation & Revocation

If a secret is exposed:

```bash
# 1. IMMEDIATELY revoke the old key in Nebius dashboard
# 2. Generate a new key
# 3. Update your local .env or environment
# 4. If committed to git:
#    - Notify your team
#    - Do NOT just delete the file (it's in history)
#    - Force push after removing from history (dangerous!)
#    - Better: assume the secret is compromised and rotate it
```

### 6. Access Control

```bash
# Restrict .env file permissions (development only)
chmod 600 .env

# Verify it's not world-readable
ls -la .env  # Should show: -rw------- (600)
```

---

## 🚨 Incident Response

### If you accidentally commit a secret:

1. **IMMEDIATELY revoke the credential** in Nebius dashboard
2. **Generate a new credential**
3. **Update your local .env**
4. **Notify your team**

### Steps to remove from history:

⚠️ **This is complex and changes git history. Be careful!**

```bash
# Option A: Using BFG (recommended)
brew install bfg  # or: apt-get install bfg

# Remove file from all history
bfg --delete-files .env

# Verify changes
git reflog expire --expire=now --all && git gc --prune=now --aggressive

# Force push (dangerous - only if no one else has cloned!)
git push --force


# Option B: Using git filter-branch (slower)
git filter-branch --tree-filter 'rm -f .env' HEAD
git push --force-with-lease
```

**Better approach:** Just revoke the compromised key and generate a new one.

---

## 📋 .gitignore Checklist

When creating a new project, ensure .gitignore includes:

- [ ] `.env` and `.env.local`
- [ ] `.venv/` and `venv/`
- [ ] `__pycache__/` and `*.pyc`
- [ ] `.idea/` and `.vscode/`
- [ ] `*.key`, `*.pem`, `*.p12`
- [ ] `credentials.json`, `secrets.json`
- [ ] `.DS_Store`, `Thumbs.db` (OS files)
- [ ] `*.log` and log directories
- [ ] `*.db` and database files
- [ ] Any generated files specific to your project

---

## 🔄 GitHub Specific

### Commit Review Before Pushing

```bash
# Check what you're about to commit
git diff --cached

# Stage files carefully
git add .    # ❌ Avoid this
git add *.py # ✅ Better - be specific

# Review before commit
git status   # Double-check!
```

### Branch Protection Rules

Configure on GitHub for production branches:

1. Go to **Settings → Branches**
2. Add rule for `main` branch:
   - ✅ Require pull request reviews
   - ✅ Require status checks
   - ✅ Require branches to be up to date
   - ✅ Require code reviews (2+)
   - ✅ Require CODEOWNERS review

### Secret Scanning

GitHub automatically scans for secrets:

- AWS keys
- GitHub tokens
- Private keys
- API credentials

**If detected:** GitHub will alert you and notify the token issuer.

---

## 🐳 Docker & Container Security

### Never include secrets in Docker images:

```dockerfile
# ❌ BAD - secret is baked in!
ENV NEBIUS_API_KEY=sk_...

# ✅ GOOD - load from environment at runtime
ARG NEBIUS_API_KEY
ENV NEBIUS_API_KEY=${NEBIUS_API_KEY}
```

Build with:
```bash
docker build --build-arg NEBIUS_API_KEY=$NEBIUS_API_KEY -t app .
```

Or use secrets management:
```bash
# Docker Swarm
docker secret create nebius_key - < key.txt

# Kubernetes
kubectl create secret generic nebius-key --from-literal=api-key=$KEY
```

---

## 🚀 CI/CD Pipeline Security

### GitHub Actions Example

```yaml
name: Deploy

on: [push]

jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v3

      - name: Run pipeline
        env:
          NEBIUS_API_KEY: ${{ secrets.NEBIUS_API_KEY }}
        run: python step3_agent.py
```

**Key points:**
- ✅ Secrets stored in GitHub repository settings
- ✅ Never logged to action output
- ✅ Masked in logs automatically (`***`)
- ✅ Only accessible to authorized workflows

### Setup GitHub Secrets

1. Go to **Settings → Secrets and variables → Actions**
2. Click **New repository secret**
3. Name: `NEBIUS_API_KEY`
4. Value: Your actual API key
5. Click **Add secret**

---

## 📚 Additional Resources

- [GitHub: About secrets](https://docs.github.com/en/actions/security-guides/using-secrets-in-github-actions)
- [OWASP: Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [Python-dotenv Documentation](https://python-dotenv.readthedocs.io/)
- [HashiCorp Vault](https://www.vaultproject.io/)

---

## ✓ Summary Checklist

- [ ] `.env` is in `.gitignore`
- [ ] `.env.example` is committed (no real secrets)
- [ ] Code loads from environment variables
- [ ] Secrets are never logged
- [ ] Team members know the secret setup process
- [ ] CI/CD uses secure secret management
- [ ] Regular key rotation schedule
- [ ] Incident response plan documented

---

**Remember: Security is everyone's responsibility! 🔒**
