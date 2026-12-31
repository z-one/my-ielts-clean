import unittest
import test_admin_api as fixtures
from app.api.admin_user_stats import router as user_stats_router
from app.models.user import User
from app.models.word import WordProgress
from app.models.vocabulary import VocabularyWord


class UserStatsTests(unittest.TestCase):
    setUpClass = classmethod(lambda cls: setattr(cls, 'password_hash', fixtures.get_password_hash('admin-test-password')))
    tearDown = fixtures.AdminApiTests.tearDown
    admin_headers = fixtures.AdminApiTests.admin_headers

    def setUp(self):
        fixtures.AdminApiTests.setUp(self)
        self.client.app.include_router(user_stats_router)
        self.admin = self.admin_headers()

    def seed(self):
        with self.sessions() as db:
            db.add(User(username='learner2', email='learner2@example.com', password_hash=self.password_hash))
            db.add(VocabularyWord(chapter_name='chapter A', word='apple', word_variants='["apple"]', meaning='苹果', source='system'))
            db.flush()
            word_id = db.query(VocabularyWord).one().id
            learner2_id = db.query(User).filter_by(username='learner2').one().id
            db.add(WordProgress(user_id=1, word_id=word_id, chapter_name='chapter A', error_count=3, correct_count=1, focus_level=0, spell_value='aple'))
            db.add(WordProgress(user_id=learner2_id, word_id=word_id, chapter_name='chapter A', error_count=1, correct_count=9, focus_level=0))
            db.add(WordProgress(user_id=1, word_id=9999, chapter_name='chapter A', error_count=5, correct_count=0, focus_level=1))
            db.commit()
        return word_id

    def test_summary_requires_admin_and_counts_progress(self):
        self.assertEqual(self.client.get('/api/admin/users/1/summary').status_code, 401)
        learner = {'Authorization': 'Bearer ' + fixtures.create_access_token({'sub': '1'})}
        self.assertEqual(self.client.get('/api/admin/users/1/summary', headers=learner).status_code, 401)
        self.assertEqual(self.client.get('/api/admin/users/999/summary', headers=self.admin).status_code, 404)
        self.seed()
        data = self.client.get('/api/admin/users/1/summary', headers=self.admin).json()['data']
        self.assertEqual(data['learned_words'], 2)
        self.assertEqual(data['error_count'], 8)
        self.assertEqual(data['correct_count'], 1)
        self.assertEqual(data['error_word_count'], 2)
        self.assertEqual(data['accuracy'], 11.1)

    def test_error_words_ranking_and_deleted_word_fallback(self):
        self.assertEqual(self.client.get('/api/admin/users/1/error-words', headers=self.admin).status_code == 200, True)
        self.seed()
        rows = self.client.get('/api/admin/users/1/error-words', headers=self.admin).json()['rows']
        self.assertEqual([r['error_count'] for r in rows], [5, 3])
        self.assertEqual(rows[0]['word'], ['(词条已删除)'])
        self.assertEqual(rows[1]['word'], ['apple'])
        self.assertEqual(rows[1]['spell_value'], 'aple')
        # Isolated per user: learner2 only sees its own record.
        with self.sessions() as db:
            learner2_id = db.query(User).filter_by(username='learner2').one().id
        rows2 = self.client.get(f'/api/admin/users/{learner2_id}/error-words', headers=self.admin).json()['rows']
        self.assertEqual([r['error_count'] for r in rows2], [1])

    def test_chapter_stats_and_error_words_chapter_filter(self):
        self.assertEqual(self.client.get('/api/admin/users/1/chapter-stats').status_code, 401)
        learner = {'Authorization': 'Bearer ' + fixtures.create_access_token({'sub': '1'})}
        self.assertEqual(self.client.get('/api/admin/users/1/chapter-stats', headers=learner).status_code, 401)
        self.assertEqual(self.client.get('/api/admin/users/999/chapter-stats', headers=self.admin).status_code, 404)
        self.seed()
        with self.sessions() as db:
            db.add(WordProgress(user_id=1, word_id=8888, chapter_name='chapter B', error_count=2, correct_count=8, focus_level=2))
            db.commit()
        rows = self.client.get('/api/admin/users/1/chapter-stats', headers=self.admin).json()['rows']
        by_chapter = {r['chapter_name']: r for r in rows}
        self.assertEqual(set(by_chapter), {'chapter A', 'chapter B'})
        a = by_chapter['chapter A']
        self.assertEqual(a['learned_words'], 2)
        self.assertEqual(a['correct_count'], 1)
        self.assertEqual(a['error_count'], 8)
        self.assertEqual(a['accuracy'], 11.1)
        self.assertEqual(a['error_word_count'], 2)
        self.assertEqual(a['focus_count'], 0)  # word_id 9999 has focus_level=1, none level 2
        b = by_chapter['chapter B']
        self.assertEqual(b['learned_words'], 1)
        self.assertEqual(b['accuracy'], 80.0)
        self.assertEqual(b['focus_count'], 1)
        only_b = self.client.get('/api/admin/users/1/error-words?chapter=chapter B', headers=self.admin).json()['rows']
        self.assertEqual([r['chapter_name'] for r in only_b], ['chapter B'])
        self.assertEqual([r['error_count'] for r in only_b], [2])
        all_rows = self.client.get('/api/admin/users/1/error-words', headers=self.admin).json()['rows']
        self.assertEqual(len(all_rows), 3)

    def test_empty_and_focus_only_chapter_stats(self):
        url = '/api/admin/users/1/chapter-stats'
        self.assertEqual(self.client.get(url, headers=self.admin).json()['rows'], [])
        with self.sessions() as db:
            db.add(WordProgress(user_id=1, word_id=1234, chapter_name='focus only', focus_level=2))
            db.commit()
        row = self.client.get(url, headers=self.admin).json()['rows'][0]
        self.assertIsNone(row['accuracy'])
        self.assertEqual(row['error_word_count'], 0)
        self.assertEqual(row['focus_count'], 1)
        self.client.put('/api/admin/users/1/words/1234/focus', json={'focus_level': 0}, headers=self.admin)
        row = self.client.get(url, headers=self.admin).json()['rows'][0]
        self.assertEqual(row['focus_count'], 0)
        response = self.client.get('/api/admin/users/1/error-words', params={'chapter': 'missing'}, headers=self.admin)
        self.assertEqual(response.json()['total'], 0)
        self.assertEqual(response.json()['rows'], [])

    def test_focus_filter_includes_zero_errors_and_combines_with_chapter(self):
        self.seed()
        with self.sessions() as db:
            other_id = db.query(User).filter_by(username='learner2').one().id
            db.add_all([
                WordProgress(user_id=1, word_id=8001, chapter_name='chapter A', focus_level=2, error_count=0),
                WordProgress(user_id=1, word_id=8002, chapter_name='chapter B', focus_level=2, error_count=4),
                WordProgress(user_id=other_id, word_id=8003, chapter_name='chapter A', focus_level=2, error_count=9),
            ])
            db.commit()
        url = '/api/admin/users/1/error-words'
        params = {'focus_only': 'true', 'pageSize': 1}
        self.assertEqual(self.client.get(url, params=params).status_code, 401)
        learner = {'Authorization': 'Bearer ' + fixtures.create_access_token({'sub': '1'})}
        self.assertEqual(self.client.get(url, params=params, headers=learner).status_code, 401)
        result = self.client.get(url, params=params, headers=self.admin).json()
        self.assertEqual(result['total'], 2)
        self.assertEqual([r['word_id'] for r in result['rows']], [8002])
        result = self.client.get(url, params={**params, 'pageNum': 2}, headers=self.admin).json()
        self.assertEqual([r['word_id'] for r in result['rows']], [8001])
        result = self.client.get(url, params={**params, 'chapter': 'chapter A'}, headers=self.admin).json()
        self.assertEqual(result['total'], 1)
        self.assertEqual([r['word_id'] for r in result['rows']], [8001])
        result = self.client.get(url, params={'focus_only': 'false'}, headers=self.admin).json()
        self.assertEqual(result['total'], 3)
        self.assertNotIn(8001, [r['word_id'] for r in result['rows']])
        response = self.client.put('/api/admin/users/1/words/8001/focus', json={'focus_level': 0}, headers=self.admin)
        self.assertEqual(response.status_code, 200)
        result = self.client.get(url, params={**params, 'chapter': 'chapter A'}, headers=self.admin).json()
        self.assertEqual(result['total'], 0)
        self.assertEqual(result['rows'], [])

    def test_admin_can_set_focus_and_learner_cannot(self):
        word_id = self.seed()
        self.assertEqual(self.client.put(f'/api/admin/users/1/words/{word_id}/focus', json={'focus_level': 2}).status_code, 401)
        learner = {'Authorization': 'Bearer ' + fixtures.create_access_token({'sub': '1'})}
        self.assertEqual(self.client.put(f'/api/admin/users/1/words/{word_id}/focus', json={'focus_level': 2}, headers=learner).status_code, 401)
        result = self.client.put(f'/api/admin/users/1/words/{word_id}/focus', json={'focus_level': 2}, headers=self.admin)
        self.assertEqual(result.status_code, 200, result.text)
        with self.sessions() as db:
            row = db.query(WordProgress).filter_by(user_id=1, word_id=word_id).one()
            self.assertEqual(row.focus_level, 2)
        self.assertEqual(self.client.put(f'/api/admin/users/1/words/{word_id}/focus', json={'focus_level': 5}, headers=self.admin).status_code, 422)
        self.assertEqual(self.client.put('/api/admin/users/1/words/999/focus', json={'focus_level': 2}, headers=self.admin).status_code, 404)
