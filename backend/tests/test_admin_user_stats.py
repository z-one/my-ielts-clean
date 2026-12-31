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
