import unittest
import test_admin_api as fixtures
from app.api.vocabulary import router
from app.core.security import create_access_token, get_password_hash
from app.models.vocabulary import VocabularyWord
from app.models.word import WordProgress

class ImportantVocabularyTests(unittest.TestCase):
    setUpClass = classmethod(lambda cls: setattr(cls, 'password_hash', get_password_hash('test-password')))
    tearDown = fixtures.AdminApiTests.tearDown

    def setUp(self):
        fixtures.AdminApiTests.setUp(self)
        self.client.app.include_router(router)
        self.headers = {'Authorization': 'Bearer ' + create_access_token({'sub': '1'})}
        with self.sessions() as db:
            for i, (source, owner, focus) in enumerate([('system', None, 2), ('youdao', None, 1), ('custom', 1, 2), ('custom', 2, 2), ('system', None, 0), ('system', None, 2)], 1):
                db.add(VocabularyWord(id=i, word='["test"]', chapter_name='chapter', source=source, user_id=owner))
                db.add(WordProgress(user_id=2 if i == 6 else 1, word_id=i, chapter_name='chapter', focus_level=focus, correct_count=4, error_count=2, spell_value='test', show_source=True))
            db.commit()

    def test_visibility_and_progress(self):
        self.assertEqual(self.client.get('/api/vocabulary/important-words').status_code, 401)
        response = self.client.get('/api/vocabulary/important-words', headers=self.headers)
        self.assertEqual(response.status_code, 200, response.text)
        rows = response.json()
        self.assertEqual([r['id'] for r in rows], [1, 3])
        self.assertEqual(rows[0]['correct_count'], 4)
        self.assertEqual(rows[0]['error_count'], 2)
        self.assertTrue(rows[0]['show_source'])
        self.assertEqual(rows[0]['word'], ['test'])

    def test_patch_preserves_focus_and_other_words(self):
        response = self.client.put('/api/words/1/progress', headers=self.headers, json={'chapter_name': 'chapter', 'correct_count': 5, 'spell_error': False})
        self.assertEqual(response.status_code, 200, response.text)
        with self.sessions() as db:
            progress = db.query(WordProgress).filter_by(user_id=1, word_id=1).one()
            self.assertEqual(progress.correct_count, 5)
            self.assertEqual(progress.focus_level, 2)
            self.assertTrue(progress.show_source)
            self.assertEqual(db.query(WordProgress).filter_by(user_id=1, word_id=3).one().correct_count, 4)
            self.assertEqual(db.query(WordProgress).count(), 6)

    def test_empty_list(self):
        with self.sessions() as db:
            db.query(WordProgress).filter_by(user_id=1).update({'focus_level': 0})
            db.commit()
        self.assertEqual(self.client.get('/api/vocabulary/important-words', headers=self.headers).json(), [])
