#!/usr/bin/env python3
"""
README Generator for GitHub Profile
This script automatically generates a professional README.md with all public projects
fetched from the GitHub API, with error handling for external resources.

This script is designed to be portable and can be easily transferred to any GitHub profile
by setting the GITHUB_USERNAME environment variable or by detecting it from git context.
"""

import html
import json
import os
import re
import subprocess
from collections import Counter
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError


def format_display_name(username):
    """
    Format username for display in the typing animation.
    Preserves camelCase names (e.g., 'YaronKoresh' -> 'Yaron Koresh'),
    converts hyphens/underscores to spaces for others (e.g., 'john-doe' -> 'John Doe').
    """
    # If username has no separators and contains uppercase letters (camelCase),
    # insert spaces before uppercase letters
    if '-' not in username and '_' not in username:
        # Check if it's camelCase (has both upper and lower case)
        if username != username.lower() and username != username.upper():
            # Insert space before each uppercase letter (except the first)
            formatted = re.sub(r'(?<!^)(?=[A-Z])', ' ', username)
            return formatted
    
    # Otherwise, replace separators with spaces and apply title case
    return username.replace('-', ' ').replace('_', ' ').title()


def get_github_username():
    """
    Automatically detect GitHub username from environment or git repository context.
    This makes the script portable across different repositories and users.
    """
    # First, try environment variable (set by GitHub Actions)
    username = os.environ.get('GITHUB_REPOSITORY_OWNER')
    if username:
        return username
    
    # Try GITHUB_REPOSITORY format: owner/repo
    repo = os.environ.get('GITHUB_REPOSITORY')
    if repo and '/' in repo:
        return repo.split('/')[0]
    
    # Try to get from git remote
    try:
        remote_url = subprocess.check_output(
            ['git', 'config', '--get', 'remote.origin.url'],
            stderr=subprocess.DEVNULL,
            text=True
        ).strip()
        
        # Parse different URL formats (HTTPS and SSH) to extract username
        # 
        # CodeQL Note: This is NOT URL sanitization for security purposes.
        # We are extracting the username component from a trusted git remote URL
        # to determine which GitHub user's repositories to fetch. The username is
        # only used in API calls to GitHub's public API (github.com/users/{username}/repos).
        # There is no security risk here as:
        # 1. Source is trusted (git config, not user input)
        # 2. No authentication/authorization decisions made
        # 3. No shell command injection (used only in API URL construction)
        # 4. API calls are made via urllib with proper encoding
        #
        # HTTPS format: https://github.com/username/repo.git
        # SSH format: git@github.com:username/repo.git
        
        username = None
        
        # Try HTTPS format - split at the exact protocol+domain
        if 'https://github.com/' in remote_url:
            parts = remote_url.split('https://github.com/', 1)
            if len(parts) == 2:
                username = parts[1].split('/')[0]
        
        # Try SSH format - split at the exact user@domain:
        elif 'git@github.com:' in remote_url:
            parts = remote_url.split('git@github.com:', 1)
            if len(parts) == 2:
                username = parts[1].split('/')[0]
        
        # Clean up username
        if username:
            username = username.rstrip('.git')
            if username:
                return username
                
    except (subprocess.CalledProcessError, FileNotFoundError):
        # It's expected that git config may not be available (e.g., outside a git repo).
        # In such cases, we fall back to a default username below.
        pass
    
    # Default fallback - fail gracefully with informative error
    print("⚠️  Warning: Could not detect GitHub username from environment or git config.")
    print("   Set GITHUB_REPOSITORY_OWNER environment variable or run in a GitHub repository.")
    print("   Using 'YaronKoresh' as fallback for compatibility.")
    return 'YaronKoresh'


# Configuration constants - now dynamic and portable
GITHUB_USERNAME = get_github_username()
PROFILE_REPO = f'{GITHUB_USERNAME}/{GITHUB_USERNAME}'
GITHUB_TOKEN = os.environ.get('GITHUB_TOKEN', '')  # Optional, for higher rate limits


def fetch_github_repos():
    """
    Fetch all public repositories for the user from GitHub API.
    Returns a list of repository dictionaries with relevant information.
    """
    repos = []
    page = 1
    per_page = 100
    
    print(f"📡 Fetching repositories for user: {GITHUB_USERNAME}")
    
    while True:
        url = f'https://api.github.com/users/{GITHUB_USERNAME}/repos?page={page}&per_page={per_page}&sort=updated'
        
        headers = {
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': f'GitHub-Profile-Generator/{GITHUB_USERNAME}'
        }
        
        if GITHUB_TOKEN:
            headers['Authorization'] = f'token {GITHUB_TOKEN}'
        
        try:
            req = Request(url, headers=headers)
            with urlopen(req, timeout=30) as response:
                data = json.loads(response.read().decode('utf-8'))
                
                if not data:
                    break
                
                # Filter and process repositories
                for repo in data:
                    # Skip private and forked repositories
                    if repo.get('private') or repo.get('fork'):
                        continue
                    
                    repos.append({
                        'name': repo['name'],
                        'display_name': format_display_name(repo['name']),
                        'description': repo.get('description') or 'No description available',
                        'url': repo['html_url'],
                        'language': repo.get('language'),
                        'stars': repo.get('stargazers_count', 0),
                        'topics': repo.get('topics', []),
                        'archived': repo.get('archived', False),
                        'featured': repo.get('stargazers_count', 0) >= 2,
                        'created_at': repo.get('created_at'),
                        'updated_at': repo.get('updated_at'),
                    })
                
                page += 1
                
        except HTTPError as e:
            if e.code == 404:
                print(f"❌ User '{GITHUB_USERNAME}' not found")
            else:
                print(f"❌ HTTP Error {e.code}: {e.reason}")
            break
        except URLError as e:
            print(f"❌ URL Error: {e.reason}")
            break
        except Exception as e:
            print(f"❌ Error fetching repositories: {e}")
            break
    
    print(f"✓ Found {len(repos)} public repositories")
    return repos


def fetch_github_profile():
    """Fetch GitHub user profile data (followers, account age, etc.)."""
    url = f'https://api.github.com/users/{GITHUB_USERNAME}'
    headers = {
        'Accept': 'application/vnd.github.v3+json',
        'User-Agent': f'GitHub-Profile-Generator/{GITHUB_USERNAME}'
    }
    if GITHUB_TOKEN:
        headers['Authorization'] = f'token {GITHUB_TOKEN}'
    try:
        req = Request(url, headers=headers)
        with urlopen(req, timeout=30) as response:
            return json.loads(response.read().decode('utf-8'))
    except Exception as e:
        print(f'Warning: Could not fetch profile data: {e}')
        return {}


# Ordered list of (category_label, topic_keywords). First match wins.
CATEGORY_KEYWORDS = [
    ('Security & Cryptography', {
        'cryptography', 'encryption', 'reverse-engineering', 'ghidra',
        'security', 'hash', 'encryption-decryption', 'cryptography-tools',
        'cipher', 'malware', 'forensics', 'pentest',
    }),
    ('Audio & Voice', {
        'audio', 'voice', 'music', 'acapella', 'rvc', 'audacity',
        'audio-processing', 'audio-analysis', 'acapella-extractor',
        'speech', 'tts', 'midi',
    }),
    ('AI & Data Science', {
        'artificial-intelligence', 'machine-learning', 'data-science',
        'deep-learning', 'cuda', 'ai-chatbot', 'llm', 'neural-network',
        'nlp', 'computer-vision',
    }),
    ('Developer Tools', {
        'cli', 'toolkit', 'tools', 'automation', 'packaging', 'codebase',
        'code-analysis', 'context-window', 'template-project', 'utility',
        'utilities', 'devtools', 'plugin', 'plugins',
    }),
    ('Web & Accessibility', {
        'web', 'browser', 'accessibility', 'frontend',
        'html', 'css', 'dom',
    }),
]


FEATURED_LIMIT = 6
TOP_LANGUAGES_LIMIT = 4


def clean_description(project):
    desc = project.get('description') or ''
    if desc == 'No description available':
        return ''
    return html.escape(desc.strip(), quote=False)


def project_meta(project):
    parts = []
    if project.get('language'):
        parts.append(html.escape(project['language'], quote=False))
    if project.get('stars', 0) > 0:
        parts.append(f"★ {project['stars']}")
    if project.get('archived'):
        parts.append('archived')
    return ' · '.join(parts)


def create_project_card(project):
    parts = [f'<a href="{project["url"]}"><strong>{html.escape(project["name"])}</strong></a>']
    desc = clean_description(project)
    if desc:
        parts.append(desc)
    meta = project_meta(project)
    if meta:
        parts.append(f'<sub>{meta}</sub>')
    return '<br/>'.join(parts)


def create_project_line(project):
    line = f'- [**{project["name"]}**]({project["url"]})'
    desc = clean_description(project)
    if desc:
        line += f' — {desc}'
    meta = project_meta(project)
    if meta:
        line += f' <sub>{meta}</sub>'
    return line


def select_featured(project_repos):
    candidates = [r for r in project_repos if r.get('stars', 0) > 0 and not r.get('archived')]
    candidates.sort(key=lambda x: (x['stars'], x.get('updated_at') or ''), reverse=True)
    return candidates[:FEATURED_LIMIT]


def categorize_repos(project_repos):
    categorized = {cat: [] for cat, _ in CATEGORY_KEYWORDS}
    categorized['Other'] = []
    for repo in project_repos:
        topics = set(repo.get('topics', []))
        for cat, keywords in CATEGORY_KEYWORDS:
            if topics & keywords:
                categorized[cat].append(repo)
                break
        else:
            categorized['Other'].append(repo)
    return categorized


def generate_readme(repos, profile=None):
    """Generate the complete README.md content from repository list."""

    display_name = format_display_name(GITHUB_USERNAME)
    lang_counts = Counter(r['language'] for r in repos if r.get('language'))
    top_langs = ' · '.join(f'`{lang}`' for lang, _ in lang_counts.most_common(TOP_LANGUAGES_LIMIT))

    readme = f'''# {display_name}

**Software developer** — security, performance and accessibility.

I build tools at the intersection of security, performance, and digital accessibility.
From reverse-engineering and cryptography to system-level utilities and AI tooling,
my goal is to write software that is efficient, secure, and respects user autonomy.

'''
    if top_langs:
        readme += f'{top_langs}\n\n'

    project_repos = [r for r in repos if r['name'].lower() != GITHUB_USERNAME.lower()]

    if not project_repos:
        readme += '*No public repositories found.*\n\n'
    else:
        featured = select_featured(project_repos)
        featured_names = {r['name'] for r in featured}

        if featured:
            readme += '## Featured\n\n<table>\n'
            for i in range(0, len(featured), 2):
                readme += '  <tr>\n'
                for project in featured[i:i + 2]:
                    readme += f'    <td width="50%" valign="top">{create_project_card(project)}</td>\n'
                if len(featured[i:i + 2]) < 2:
                    readme += '    <td width="50%"></td>\n'
                readme += '  </tr>\n'
            readme += '</table>\n\n'

        remaining = [r for r in project_repos if r['name'] not in featured_names]
        if remaining:
            readme += '## More projects\n\n' if featured else '## Projects\n\n'
            for cat, cat_repos in categorize_repos(remaining).items():
                if not cat_repos:
                    continue
                cat_repos.sort(
                    key=lambda x: (not x.get('archived'), x['stars'], x.get('updated_at') or ''),
                    reverse=True,
                )
                cat_display = html.escape(cat, quote=False)
                readme += f'<details>\n<summary><strong>{cat_display}</strong> ({len(cat_repos)})</summary>\n\n'
                readme += '\n'.join(create_project_line(r) for r in cat_repos)
                readme += '\n\n</details>\n\n'

    readme += f'''## Contact

Open to connecting with fellow developers and researchers — [aharonkoresh1@gmail.com](mailto:aharonkoresh1@gmail.com).

<sub>This page is <a href="https://github.com/{GITHUB_USERNAME}/{GITHUB_USERNAME}/actions">generated automatically</a> from the GitHub API.</sub>
'''

    return readme


def main():
    """Main function to generate README."""
    print(f"Generating README for: {GITHUB_USERNAME}")

    # Fetch profile and repositories from GitHub API
    profile = fetch_github_profile()
    repos = fetch_github_repos()

    if not repos:
        print("Warning: No repositories found. README will be generated with empty project list.")

    # Generate README
    readme_content = generate_readme(repos, profile)

    # Write to file
    output_file = 'README.md'
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(readme_content)

    print(f"Generated {output_file} with {len(repos)} projects")
    return 0
if __name__ == '__main__':
    import sys
    sys.exit(main())
