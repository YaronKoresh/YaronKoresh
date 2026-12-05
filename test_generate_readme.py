import unittest

import generate_readme as g


def repo(name, stars=0, language='Python', topics=(), archived=False, description='A tool'):
    return {
        'name': name,
        'display_name': name,
        'description': description,
        'url': f'https://github.com/example/{name}',
        'language': language,
        'stars': stars,
        'topics': list(topics),
        'archived': archived,
        'updated_at': '2026-01-01T00:00:00Z',
    }


class SelectFeaturedTest(unittest.TestCase):
    def test_orders_by_stars_and_limits(self):
        repos = [repo(f'r{i}', stars=i) for i in range(1, 10)]
        featured = g.select_featured(repos)
        self.assertEqual(len(featured), g.FEATURED_LIMIT)
        self.assertEqual(featured[0]['name'], 'r9')

    def test_skips_archived_and_unstarred(self):
        repos = [repo('old', stars=9, archived=True), repo('plain'), repo('liked', stars=1)]
        self.assertEqual([r['name'] for r in g.select_featured(repos)], ['liked'])


class ProjectRenderingTest(unittest.TestCase):
    def test_card_shows_name_description_and_meta(self):
        card = g.create_project_card(repo('tool', stars=3, description='Fast & safe'))
        self.assertIn('<strong>tool</strong>', card)
        self.assertIn('Fast &amp; safe', card)
        self.assertIn('<sub>Python · ★ 3</sub>', card)

    def test_line_omits_missing_description_and_meta(self):
        line = g.create_project_line(
            repo('bare', language=None, description='No description available')
        )
        self.assertEqual(line, '- [**bare**](https://github.com/example/bare)')

    def test_line_marks_archived(self):
        self.assertIn('archived', g.create_project_line(repo('old', archived=True)))


class GenerateReadmeTest(unittest.TestCase):
    def setUp(self):
        self.repos = [
            repo('starred', stars=5, topics=['security']),
            repo('cipher', topics=['cryptography'], language='JavaScript'),
            repo('misc'),
            repo(g.GITHUB_USERNAME),
        ]
        self.readme = g.generate_readme(self.repos, {})

    def test_featured_project_is_listed_once(self):
        self.assertIn('## Featured', self.readme)
        self.assertEqual(self.readme.count('example/starred'), 1)

    def test_remaining_projects_are_collapsed_by_category(self):
        self.assertIn('<summary><strong>Security &amp; Cryptography</strong> (1)</summary>', self.readme)
        self.assertIn('<summary><strong>Other</strong> (1)</summary>', self.readme)

    def test_profile_repo_is_excluded(self):
        self.assertNotIn(f'example/{g.GITHUB_USERNAME}', self.readme)

    def test_has_no_badges_or_date(self):
        self.assertNotIn('img.shields.io', self.readme)
        self.assertNotIn('Last updated', self.readme)

    def test_empty_repo_list(self):
        readme = g.generate_readme([], {})
        self.assertIn('No public repositories found', readme)
        self.assertNotIn('## Featured', readme)


if __name__ == '__main__':
    unittest.main()
