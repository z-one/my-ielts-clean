from datetime import timedelta
from unittest.mock import patch
import unittest
import test_admin_api as fixtures
from app.api.vocabulary import router as vocabulary_router
from app.api.admin_vocabulary import router as management_router
from app.core.security import create_access_token, get_password_hash
from app.core.vocabulary_quota import quota_day
from app.models.vocabulary import VocabularyChapter


class VocabularyManagementTests(unittest.TestCase):
    setUpClass = classmethod(lambda cls: setattr(cls, 'password_hash', get_password_hash('admin-test-password')))
    tearDown = fixtures.AdminApiTests.tearDown
    admin_headers = fixtures.AdminApiTests.admin_headers

    def setUp(self):
        fixtures.AdminApiTests.setUp(self)
        self.client.app.include_router(vocabulary_router)
        self.client.app.include_router(management_router)
        self.learner = {'Authorization': 'Bearer ' + create_access_token({'sub': '1'})}

    def body(self, word='test'):
        return {'word': [word], 'chapter_name': 'test chapter', 'meaning': 'test'}

    def test_public_crud_is_admin_only_and_counts_refresh(self):
        self.assertEqual(self.client.post('/api/vocabulary/words', headers=self.learner, json=self.body()).status_code, 401)
        self.assertEqual(self.client.post('/api/vocabulary/words/batch', headers=self.learner, json={'words':[self.body()]}).status_code, 401)
        self.assertEqual(self.client.get('/api/admin/vocabulary/list', headers=self.learner).status_code, 401)
        admin = self.admin_headers()
        result = self.client.post('/api/admin/vocabulary', headers=admin, json=self.body())
        self.assertEqual(result.status_code, 200, result.text)
        word_id = result.json()['data']['id']
        self.assertEqual(self.client.put(f'/api/admin/vocabulary/{word_id}', headers=admin, json=self.body('changed')).status_code, 200)
        self.assertEqual(self.client.delete(f'/api/admin/vocabulary/{word_id}', headers=admin).status_code, 200)
        with self.sessions() as db:
            self.assertEqual(db.query(VocabularyChapter).one().word_count, 0)

    def test_combined_quota_and_next_day_reset(self):
        path = '/api/vocabulary/custom-words'
        result = self.client.post(path, headers=self.learner, json=self.body())
        self.assertEqual(result.status_code, 201, result.text)
        word_id = result.json()['word']['id']
        for i in range(8):
            result = self.client.put(f'{path}/{word_id}', headers=self.learner, json={'meaning':str(i)})
            self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(self.client.delete(f'{path}/{word_id}', headers=self.learner).status_code, 204)
        self.assertEqual(self.client.get('/api/vocabulary/maintenance-quota',headers=self.learner).json()['remaining'], 0)
        self.assertEqual(self.client.post(path,headers=self.learner,json=self.body('over')).status_code,429)
        with patch('app.core.vocabulary_quota.quota_day', return_value=quota_day()+timedelta(days=1)):
            self.assertEqual(self.client.post(path,headers=self.learner,json=self.body('tomorrow')).status_code,201)

    def test_failed_and_duplicate_operations_do_not_count(self):
        path = '/api/vocabulary/custom-words'
        self.assertEqual(self.client.put(path+'/999',headers=self.learner,json={'meaning':'x'}).status_code,404)
        self.client.post(path,headers=self.learner,json=self.body())
        self.client.post(path,headers=self.learner,json=self.body())
        quota = self.client.get('/api/vocabulary/maintenance-quota',headers=self.learner).json()
        self.assertEqual(quota['used'],1)

    def test_write_failure_rolls_back_quota(self):
        with patch('sqlalchemy.orm.Session.commit', side_effect=RuntimeError('test failure')):
            with self.assertRaises(RuntimeError):
                self.client.post('/api/vocabulary/custom-words',headers=self.learner,json=self.body())
        quota = self.client.get('/api/vocabulary/maintenance-quota',headers=self.learner).json()
        self.assertEqual(quota['used'],0)

    def test_both_direct_and_admin_public_writes_reject_learner(self):
        response = self.client.post('/api/admin/vocabulary',headers=self.learner,json=self.body())
        self.assertEqual(response.status_code,401)
        for method in ('put','delete'):
            response = getattr(self.client,method)('/api/admin/vocabulary/1',headers=self.learner,**({'json':self.body()} if method=='put' else {}))
            self.assertEqual(response.status_code,401)

    def test_chapter_options_grouped_by_source_and_live_words(self):
        admin = self.admin_headers()
        self.assertEqual(self.client.get('/api/admin/vocabulary/chapter-options', headers=self.learner).status_code, 401)
        # Empty database has no chapter options.
        self.assertEqual(self.client.get('/api/admin/vocabulary/chapter-options', headers=admin).json()['rows'], [])
        created = []
        for source, chapter, extra in (
            ('system', 'A chapter', {}),
            ('system', 'A chapter', {}),
            ('youdao', 'B chapter', {}),
            ('custom', 'C chapter', {'user_id': 1}),
        ):
            result = self.client.post('/api/admin/vocabulary', headers=admin, json={**self.body('w'), 'source': source, 'chapter_name': chapter, **extra})
            self.assertEqual(result.status_code, 200, result.text)
            created.append(result.json()['data']['id'])
        rows = self.client.get('/api/admin/vocabulary/chapter-options', headers=admin).json()['rows']
        self.assertEqual([(r['source'], r['chapter_name'], r['word_count']) for r in rows], [
            ('system', 'A chapter', 2), ('youdao', 'B chapter', 1), ('custom', 'C chapter', 1),
        ])
        # Deleting the last word of a chapter removes that option.
        self.assertEqual(self.client.delete(f'/api/admin/vocabulary/{created[3]}', headers=admin).status_code, 200)
        rows = self.client.get('/api/admin/vocabulary/chapter-options', headers=admin).json()['rows']
        self.assertNotIn('custom', [r['source'] for r in rows])
